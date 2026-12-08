// FS/Lit on HDRP (ported from the Built-in FS/Lit): ground, trees, rocks, the pier and the fish: vertex colour x a
// world-space grain. Vertex alpha < 1 marks swaying foliage (1 - alpha = how far it moves in the wind).
#ifndef FS_LIT_HLSL
#define FS_LIT_HLSL

#include "FSCommon.hlsl"

void FSLitVert_float(float3 posOS, float3 posWS, float4 colour, float time, float wind, out float3 position)
{
    float sway = (1.0 - colour.a) * wind;
    float3 w = posWS;
    float3 off = float3(sin(time * 1.3 + w.x * 0.21 + w.z * 0.13), 0, sin(time * 1.1 + w.z * 0.19)) * sway * 0.12;
    off += float3(sin(time * 4.7 + w.y * 3.1 + w.x), 0, cos(time * 5.3 + w.y * 2.7)) * sway * 0.02;
    position = posOS + FSWorldToObjectDir(off);
}

void FSLitFrag_float(float3 posWS, float3 normalWS, float4 colour, float4 tint, float smoothness, float metallic,
    UnityTexture2D grainTex, float grainScale, float grainStrength,
    out float3 baseColour, out float metallicOut, out float smoothnessOut)
{
    float grain = FSGrain(grainTex, posWS, normalWS, grainScale, grainStrength);
    baseColour = colour.rgb * tint.rgb * grain;
    metallicOut = metallic;
    smoothnessOut = smoothness;
}

#endif
