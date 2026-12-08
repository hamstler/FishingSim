using System;
using System.Threading.Tasks;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// Mip levels for cut-out pictures (leaf atlases, needle sprays, grass cards) that keep their coverage (from the HDRP
    /// prototype, docs/GraphicsOverhaul stage 1): each smaller level's alpha is scaled so as many texels pass the alpha
    /// test at <c>cutoff</c> as in the full picture (plain box mips average the alpha away and far crowns thinned into
    /// bare branches), and the colour is pushed out of the leaves into the transparent surround (pull-push), so the small
    /// levels do not mix the background (black or white) into the leaves' edges. Pure: runs on worker threads.
    /// </summary>
    public static class CoverageMips
    {
        /// <summary>The whole chain, level 0 first (Unity's row order in, the same out).</summary>
        public static Color32[][] Chain(Color32[] top, int w, int h, float cutoff)
        {
            int count = TexCache.Levels(w, h);
            // premultiplied levels (r a, g a, b a, a), box-filtered down to 1x1
            var pre = new float[count][];
            var widths = new int[count];
            var heights = new int[count];
            var l0 = new float[w * h * 4];
            Parallel.For(0, h, y =>
            {
                for (int x = 0; x < w; x++)
                {
                    int i = y * w + x;
                    var p = top[i];
                    float a = p.a / 255f;
                    l0[i * 4] = p.r / 255f * a;
                    l0[i * 4 + 1] = p.g / 255f * a;
                    l0[i * 4 + 2] = p.b / 255f * a;
                    l0[i * 4 + 3] = a;
                }
            });
            pre[0] = l0;
            widths[0] = w;
            heights[0] = h;
            for (int l = 1; l < count; l++)
            {
                var s = pre[l - 1];
                int sw = widths[l - 1], sh = heights[l - 1];
                int dw = Math.Max(1, sw / 2), dh = Math.Max(1, sh / 2);
                var d = new float[dw * dh * 4];
                Parallel.For(0, dh, y =>
                {
                    int y0 = Math.Min(y * 2, sh - 1), y1 = Math.Min(y * 2 + 1, sh - 1);
                    for (int x = 0; x < dw; x++)
                    {
                        int x0 = Math.Min(x * 2, sw - 1), x1 = Math.Min(x * 2 + 1, sw - 1);
                        for (int c = 0; c < 4; c++)
                            d[(y * dw + x) * 4 + c] = 0.25f * (s[(y0 * sw + x0) * 4 + c] + s[(y0 * sw + x1) * 4 + c]
                                                              + s[(y1 * sw + x0) * 4 + c] + s[(y1 * sw + x1) * 4 + c]);
                    }
                });
                pre[l] = d;
                widths[l] = dw;
                heights[l] = dh;
            }

            float target = Share(l0, cutoff, 1f);
            var outLevels = new Color32[count][];
            // coarse to fine: a texel without leaf takes the colour the coarser level has above it
            for (int l = count - 1; l >= 0; l--)
            {
                var c = pre[l];
                int lw = widths[l], lh = heights[l];
                float scale = 1f;
                if (l > 0 && target > 0f)
                {
                    // the alpha scale that keeps the full picture's share of texels over the cutoff (bisection on a histogram)
                    var hist = Histogram(c);
                    float lo = 1f, hi = 8f;
                    for (int it = 0; it < 16; it++)
                    {
                        float mid = 0.5f * (lo + hi);
                        if (ShareOf(hist, cutoff / mid) < target) lo = mid; else hi = mid;
                    }
                    scale = hi;
                }
                var up = l + 1 < count ? outLevels[l + 1] : null;
                int uw = l + 1 < count ? widths[l + 1] : 1, uh = l + 1 < count ? heights[l + 1] : 1;
                var o = new Color32[lw * lh];
                Parallel.For(0, lh, y =>
                {
                    for (int x = 0; x < lw; x++)
                    {
                        int i = y * lw + x;
                        float a = c[i * 4 + 3];
                        byte alpha = (byte)(Math.Min(1f, a * scale) * 255f + 0.5f);
                        if (a > 0.004f || up == null)
                        {
                            float k = a > 1e-6f ? 1f / a : 0f;
                            o[i] = new Color32(B(c[i * 4] * k), B(c[i * 4 + 1] * k), B(c[i * 4 + 2] * k), alpha);
                        }
                        else
                        {
                            var u = up[Math.Min(y / 2, uh - 1) * uw + Math.Min(x / 2, uw - 1)];
                            o[i] = new Color32(u.r, u.g, u.b, alpha);
                        }
                    }
                });
                outLevels[l] = o;
                pre[l] = null!;   // let the level go as soon as it is written
            }
            return outLevels;
        }

        private static byte B(float v) => (byte)(Math.Clamp(v, 0f, 1f) * 255f + 0.5f);

        private const int Bins = 4096;

        private static float Share(float[] c, float cutoff, float scale)
        {
            int n = 0, all = c.Length / 4;
            for (int i = 0; i < all; i++)
                if (c[i * 4 + 3] * scale > cutoff)
                    n++;
            return (float)n / Math.Max(all, 1);
        }

        /// <summary>Cumulative counts of texels with alpha at or above each bin (the last entry: the texel count).</summary>
        private static int[] Histogram(float[] c)
        {
            var hist = new int[Bins + 1];
            int all = c.Length / 4;
            for (int i = 0; i < all; i++)
                hist[Math.Min((int)(c[i * 4 + 3] * Bins), Bins - 1)]++;
            for (int b = Bins - 2; b >= 0; b--)
                hist[b] += hist[b + 1];
            hist[Bins] = all;
            return hist;
        }

        /// <summary>The share of texels with alpha over <paramref name="threshold"/>.</summary>
        private static float ShareOf(int[] cumulative, float threshold)
        {
            int b = (int)(threshold * Bins) + 1;
            if (b >= Bins) return 0f;
            return cumulative[Math.Max(b, 0)] / (float)Math.Max(cumulative[Bins], 1);
        }
    }
}
