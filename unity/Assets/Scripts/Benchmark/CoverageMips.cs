using System;
using System.Collections.Generic;
using UnityEngine;

namespace FishingSim.Benchmark
{
    /// <summary>
    /// Cut-out pictures (leaf atlases, grass cards) with mip levels that keep their coverage: each smaller level's alpha is
    /// scaled so as many texels pass the cutoff as in the full picture (the plain box mips average the alpha away, and the
    /// crowns thinned into bare branches with distance), and the colour is pushed out from the leaves into the
    /// transparent surround (pull-push), so the small mips do not mix the black background into the leaves.
    /// </summary>
    public static class CoverageMips
    {
        public static Texture2D Make(Texture src, float cutoff, int maxSize, string name)
        {
            int w = src.width, h = src.height;
            while (w > maxSize || h > maxSize)
            {
                w = Math.Max(1, w / 2);
                h = Math.Max(1, h / 2);
            }
            var rt = RenderTexture.GetTemporary(w, h, 0, RenderTextureFormat.ARGB32, RenderTextureReadWrite.sRGB);
            Graphics.Blit(src, rt);
            var read = new Texture2D(w, h, TextureFormat.RGBA32, false, false);
            var prev = RenderTexture.active;
            RenderTexture.active = rt;
            read.ReadPixels(new Rect(0, 0, w, h), 0, 0);
            read.Apply(false);
            RenderTexture.active = prev;
            RenderTexture.ReleaseTemporary(rt);
            var px = read.GetPixels32();
            UnityEngine.Object.Destroy(read);
            return Build(px, w, h, cutoff, name);
        }

        private static Texture2D Build(Color32[] px, int w, int h, float cutoff, string name)
        {
            // premultiplied levels (r a, g a, b a, a), box-filtered down to 1x1
            var levels = new List<(float[] C, int W, int H)>();
            var l0 = new float[w * h * 4];
            for (int i = 0; i < px.Length; i++)
            {
                float a = px[i].a / 255f;
                l0[i * 4] = px[i].r / 255f * a;
                l0[i * 4 + 1] = px[i].g / 255f * a;
                l0[i * 4 + 2] = px[i].b / 255f * a;
                l0[i * 4 + 3] = a;
            }
            levels.Add((l0, w, h));
            while (levels[^1].W > 1 || levels[^1].H > 1)
            {
                var (s, sw, sh) = levels[^1];
                int dw = Math.Max(1, sw / 2), dh = Math.Max(1, sh / 2);
                var d = new float[dw * dh * 4];
                for (int y = 0; y < dh; y++)
                    for (int x = 0; x < dw; x++)
                    {
                        int x0 = Math.Min(x * 2, sw - 1), x1 = Math.Min(x * 2 + 1, sw - 1);
                        int y0 = Math.Min(y * 2, sh - 1), y1 = Math.Min(y * 2 + 1, sh - 1);
                        for (int c = 0; c < 4; c++)
                            d[(y * dw + x) * 4 + c] = 0.25f * (s[(y0 * sw + x0) * 4 + c] + s[(y0 * sw + x1) * 4 + c]
                                                              + s[(y1 * sw + x0) * 4 + c] + s[(y1 * sw + x1) * 4 + c]);
                    }
                levels.Add((d, dw, dh));
            }

            // pull-push: a texel without leaf takes the colour of the coarser level above it
            var colour = new float[levels.Count][];
            for (int l = levels.Count - 1; l >= 0; l--)
            {
                var (c, lw, lh) = levels[l];
                var col = new float[lw * lh * 3];
                for (int y = 0; y < lh; y++)
                    for (int x = 0; x < lw; x++)
                    {
                        int i = y * lw + x;
                        float a = c[i * 4 + 3];
                        if (a > 0.004f)
                        {
                            col[i * 3] = c[i * 4] / a;
                            col[i * 3 + 1] = c[i * 4 + 1] / a;
                            col[i * 3 + 2] = c[i * 4 + 2] / a;
                        }
                        else if (l + 1 < levels.Count)
                        {
                            var up = colour[l + 1];
                            int uw = levels[l + 1].W, uh = levels[l + 1].H;
                            int j = Math.Min(y / 2, uh - 1) * uw + Math.Min(x / 2, uw - 1);
                            col[i * 3] = up[j * 3];
                            col[i * 3 + 1] = up[j * 3 + 1];
                            col[i * 3 + 2] = up[j * 3 + 2];
                        }
                    }
                colour[l] = col;
            }

            // the full picture's coverage at the cutoff, kept on every level
            float Coverage(float[] c, float scale)
            {
                int n = 0, all = c.Length / 4;
                for (int i = 0; i < all; i++)
                    if (c[i * 4 + 3] * scale > cutoff)
                        n++;
                return (float)n / all;
            }
            float target = Coverage(l0, 1f);
            var tex = new Texture2D(w, h, TextureFormat.RGBA32, levels.Count, false) { name = name };
            for (int l = 0; l < levels.Count; l++)
            {
                var (c, lw, lh) = levels[l];
                float scale = 1f;
                if (l > 0 && target > 0f)
                {
                    float lo = 1f, hi = 8f;
                    for (int it = 0; it < 14; it++)
                    {
                        float mid = 0.5f * (lo + hi);
                        if (Coverage(c, mid) < target) lo = mid; else hi = mid;
                    }
                    scale = hi;
                }
                var outPx = new Color32[lw * lh];
                var col = colour[l];
                for (int i = 0; i < outPx.Length; i++)
                    outPx[i] = new Color32((byte)(Mathf.Clamp01(col[i * 3]) * 255f + 0.5f), (byte)(Mathf.Clamp01(col[i * 3 + 1]) * 255f + 0.5f),
                        (byte)(Mathf.Clamp01(col[i * 3 + 2]) * 255f + 0.5f), (byte)(Mathf.Clamp01(c[i * 4 + 3] * scale) * 255f + 0.5f));
                tex.SetPixels32(outPx, l);
            }
            tex.Apply(false, false);
            tex.Compress(true);
            tex.Apply(false, true);
            tex.wrapMode = TextureWrapMode.Clamp;
            tex.anisoLevel = 8;
            tex.mipMapBias = -0.4f;
            return tex;
        }
    }
}
