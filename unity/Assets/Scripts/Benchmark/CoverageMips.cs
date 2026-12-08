using System;
using System.Collections.Generic;
using FishingSim.Game;
using UnityEngine;

namespace FishingSim.Benchmark
{
    /// <summary>
    /// Cut-out pictures (leaf atlases, grass cards) with mip levels that keep their coverage: a texture of the GPU's
    /// picture through <see cref="FishingSim.Game.CoverageMips"/> (the game uses the same chain since stage 4b).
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
            // the game's chain (Game/CoverageMips), block compressed like the game's own pictures
            var tex = TexCache.Make(TexCache.Encode(px, w, h, false, true, null, cutoff), name, TextureWrapMode.Clamp, 8);
            tex.mipMapBias = -0.4f;
            return tex;
        }
    }
}
