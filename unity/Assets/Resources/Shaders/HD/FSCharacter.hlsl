// The factory angler on HDRP (Project Precision V0.4, Game/AnglerMotion): skin with subsurface scattering (HDRP's Skin
// diffusion profile), hair and brows with anisotropic strands, eyes with a wet cornea and the iris refracted under it,
// cloth with a woven micro-relief, a clear wet cornea over the eyeball. Written for tools/hdrp/shadergraphs.py (FS/Skin,
// FS/Hair, FS/Eye, FS/Cornea, FS/Cloth).
#ifndef FS_CHARACTER_HLSL
#define FS_CHARACTER_HLSL

#include "FSCommon.hlsl"

float fc_hash(float2 p)
{
    p = frac(p * float2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return frac(p.x * p.y);
}

// value noise and its gradient (for small relief without a texture)
float3 fc_noise(float2 p)
{
    float2 i = floor(p), f = frac(p);
    float2 u = f * f * (3.0 - 2.0 * f), du = 6.0 * f * (1.0 - f);
    float a = fc_hash(i), b = fc_hash(i + float2(1, 0)), c = fc_hash(i + float2(0, 1)), d = fc_hash(i + float2(1, 1));
    float v = a + (b - a) * u.x + (c - a) * u.y + (a - b - c + d) * u.x * u.y;
    float2 g = du * float2(b - a + (a - b - c + d) * u.y, c - a + (a - b - c + d) * u.x);
    return float3(v, g);
}

// tangent-space normal -> world, from the mesh's frame (the game recalculates the meshes' tangents on load)
float3 fc_toWorld(float3 nTS, float3 normalWS, float3 tangentWS, float3 bitangentWS)
{
    float3 n = normalize(normalWS);
    float3 t = tangentWS - n * dot(tangentWS, n);
    float tl = length(t);
    if (tl < 1e-4)
        return n;
    t /= tl;
    float3 b = bitangentWS - n * dot(bitangentWS, n) - t * dot(bitangentWS, t);
    float bl = length(b);
    b = bl > 1e-4 ? b / bl : cross(n, t);
    return normalize(t * nTS.x + b * nTS.y + n * nTS.z);
}

// ---- FS/Skin ----------------------------------------------------------------------------------------------------------
// The albedo as painted, over the model's own normal map (knuckles, creases, wrinkles) and, when the model has one
// (_UseMR 1), its glTF metallic-roughness picture: R the baked occlusion, G the roughness; pores and fine creases as a
// procedural micro-normal on top that fades out once a pore is under a pixel (no shimmer far away); a slightly oily
// sheen varying over the face; thickness for HDRP's transmission from the surface's curvature (ears, nose, fingers let
// the light through, the cheek does not).
void FSSkinFrag_float(float3 posRWS, float3 normalWS, float3 tangentWS, float3 bitangentWS, float4 uv0,
    UnityTexture2D mainTex, float4 tint, UnityTexture2D bumpMap, float bumpScale, UnityTexture2D mrMap, float useMR,
    float smooth, float pores, float poreScale, float thicknessIn,
    out float3 baseColour, out float3 normal, out float smoothness, out float occlusion, out float thickness, out float subsurfaceMask)
{
    float4 c = FSSample(mainTex, uv0.xy) * tint;
    baseColour = c.rgb;
    float3 tn = FSUnpackNormal(FSSample(bumpMap, uv0.xy));
    tn.xy *= bumpScale;
    float4 mr = FSSample(mrMap, uv0.xy);
    float2 p = uv0.xy * poreScale;
    float px = max(length(fwidth(p)), 1e-4);
    float near = saturate(1.5 - px * 1.5);
    float3 n1 = fc_noise(p);
    float3 n2 = fc_noise(p * 2.7 + 17.3);
    float2 g = (n1.yz + 0.5 * n2.yz) * pores * near;
    normal = fc_toWorld(normalize(float3(tn.xy - g * 0.35, max(tn.z, 0.2))), normalWS, tangentWS, bitangentWS);
    // the pits hold a little shade and the sheen breaks up over them; the model's baked occlusion in the creases
    occlusion = (1.0 - 0.12 * near * pores * saturate(0.55 - n1.x)) * lerp(1.0, mr.r, useMR);
    float oil = fc_noise(uv0.xy * 18.0).x;
    float base = lerp(smooth, saturate(1.0 - mr.g), useMR);
    smoothness = saturate(base + (oil - 0.5) * 0.12 - 0.06 * near * pores * (1.0 - n2.x));
    // curvature: how fast the normal turns per metre (thin parts curve tightly)
    float curv = length(fwidth(normalize(normalWS))) / max(length(fwidth(posRWS)), 1e-5);
    thickness = saturate(thicknessIn * (1.0 - saturate(curv * 0.012)));
    subsurfaceMask = 1.0;
}

// ---- FS/Hair (also brows and lashes) ------------------------------------------------------------------------------
// Cut-out strands; HDRP's anisotropic specular stretched along the strand (the card's U or V by _StrandAxis), a
// darker root (the alpha's soft edge), the albedo's own normal map where it has one.
void FSHairFrag_float(float3 normalWS, float3 tangentWS, float3 bitangentWS, float4 uv0,
    UnityTexture2D mainTex, float4 tint, UnityTexture2D bumpMap, float bumpScale, float smooth, float cutoff, float strandAxis, float aniso,
    out float3 baseColour, out float3 normal, out float smoothness, out float occlusion, out float alpha, out float clipAt,
    out float3 tangentOut, out float anisotropy)
{
    float4 c = FSSample(mainTex, uv0.xy) * tint;
    // thin strands keep their coverage in the smaller mips (their alpha averages out with the gaps there, below the
    // cut: the ponytail and the loose ends vanished beyond a metre or two and the head read as bald): the alpha raised
    // by a quarter per mip level below the picture's own size
    float2 texel = uv0.xy * mainTex.texelSize.zw;
    float2 tdx = ddx(texel), tdy = ddy(texel);
    float mip = max(0.0, 0.5 * log2(max(dot(tdx, tdx), dot(tdy, tdy))));
    alpha = saturate(c.a * (1.0 + mip * 0.25));
    clipAt = cutoff;
    float3 tn = FSUnpackNormal(FSSample(bumpMap, uv0.xy));
    tn.xy *= bumpScale;
    normal = fc_toWorld(normalize(float3(tn.xy, max(tn.z, 0.2))), normalWS, tangentWS, bitangentWS);
    // strand-to-strand variation keeps the highlight from being one sheet
    float v = fc_noise(uv0.xy * float2(220.0, 9.0)).x;
    baseColour = c.rgb * (0.85 + 0.3 * v);
    occlusion = lerp(0.55, 1.0, saturate(alpha * 1.4));
    smoothness = saturate(smooth + (v - 0.5) * 0.1);
    float3 strand = strandAxis > 0.5 ? bitangentWS : tangentWS;
    tangentOut = normalize(strand - normal * dot(strand, normal) + 1e-5);
    anisotropy = aniso;
}

// ---- FS/Eye -----------------------------------------------------------------------------------------------------------
// The eyeball's picture (_Iris.xy and .zw are the irises' centres in UV, the same twice when the eyes share one,
// _IrisRadius their radius; angler_import.py finds them on the picture): under the wet cornea (HDRP's clear coat) the
// iris lies _IrisDepth (m) deep, so it is seen through the cornea bent by refraction (n = 1.336): its picture shifts
// against the view, the way a real iris sits behind the cornea's dome (0 when the model has its own cornea over a
// recessed iris); a dark limbal ring at its rim (_Limbal); the sclera slightly duller than the cornea.
void FSEyeFrag_float(float3 posRWS, float3 normalWS, float3 tangentWS, float3 bitangentWS, float3 viewWS, float4 uv0,
    UnityTexture2D mainTex, float4 tint, float4 iris, float irisRadius, float irisDepth, float limbalIn, float smooth,
    out float3 baseColour, out float3 normal, out float smoothness, out float coatMask)
{
    float2 uv = uv0.xy;
    float d0 = distance(uv, iris.xy), d1 = distance(uv, iris.zw);
    float2 centre = d0 < d1 ? iris.xy : iris.zw;
    float d = min(d0, d1) / max(irisRadius, 1e-4);
    float inIris = 1.0 - smoothstep(0.92, 1.12, d);
    // the view ray in the surface's own frame, bent into the eye
    float3 n = normalize(normalWS);
    float3 t = normalize(tangentWS - n * dot(tangentWS, n) + 1e-6);
    float3 b = cross(n, t) * (dot(cross(n, t), bitangentWS) < 0 ? -1.0 : 1.0);
    float3 v = normalize(viewWS);
    float3 r = refract(-v, n, 1.0 / 1.336);
    float3 rt = float3(dot(r, t), dot(r, b), dot(r, n));
    // metres per UV unit on this surface
    float mPerUv = length(fwidth(posRWS)) / max(length(fwidth(uv)), 1e-6);
    float2 shift = rt.xy / max(-rt.z, 0.2) * irisDepth / max(mPerUv, 1e-4);
    float2 uvIris = uv + shift * inIris;
    float4 c = FSSample(mainTex, uvIris) * tint;
    float limbal = smoothstep(0.7, 1.0, d) * inIris;
    baseColour = c.rgb * (1.0 - limbalIn * limbal);
    normal = n;
    smoothness = lerp(smooth * 0.85, smooth, inIris);
    coatMask = 1.0;
}

// ---- FS/Cornea --------------------------------------------------------------------------------------------------------
// The model's own cornea (V0.3 from build v03h): a clear dome over the eyeball, drawn transparent with HDRP's preserved
// specular, so it adds only the wet highlights and the sky's reflection; nearly no colour of its own.
void FSCorneaFrag_float(float3 normalWS, float4 tint, float smooth, float alphaIn,
    out float3 baseColour, out float3 normal, out float smoothness, out float alpha)
{
    baseColour = tint.rgb;
    normal = normalize(normalWS);
    smoothness = smooth;
    alpha = alphaIn;
}

// ---- FS/Cloth ---------------------------------------------------------------------------------------------------------
// The garment's picture and normal map (folds, seams) with the cloth's weave as procedural micro-relief (_Weave 0 plain
// shirting, 1 twill, 2 canvas), _Threads repeats per UV unit, fading out once a thread is under a pixel; a faint lint
// sheen at grazing angles from the fibres.
float fc_weave(float2 p, float kind)
{
    float2 f = frac(p);
    float2 cellId = floor(p);
    if (kind < 0.5)
    {
        // plain: over-under, each thread a rounded bump, alternating warp/weft
        float warp = fmod(cellId.x + cellId.y, 2.0);
        float sx = sin(f.x * 3.14159), sy = sin(f.y * 3.14159);
        return lerp(sx * (0.6 + 0.4 * sy), sy * (0.6 + 0.4 * sx), warp);
    }
    if (kind < 1.5)
    {
        // twill: diagonal ribs
        float diag = frac((p.x + p.y) * 0.5);
        return sin(diag * 3.14159) * (0.75 + 0.25 * sin(f.x * 3.14159));
    }
    // canvas: heavier, double threads
    float sx = sin(f.x * 6.28318) * 0.5 + 0.5, sy = sin(f.y * 6.28318) * 0.5 + 0.5;
    return max(sx, sy) * 0.8 + 0.2 * sx * sy;
}

void FSClothFrag_float(float3 normalWS, float3 tangentWS, float3 bitangentWS, float3 viewWS, float4 uv0,
    UnityTexture2D mainTex, float4 tint, UnityTexture2D bumpMap, float bumpScale, float smooth, float weave, float threads, float detail, float sheen,
    out float3 baseColour, out float3 normal, out float smoothness, out float occlusion)
{
    float4 c = FSSample(mainTex, uv0.xy) * tint;
    float3 tn = FSUnpackNormal(FSSample(bumpMap, uv0.xy));
    tn.xy *= bumpScale;
    float2 p = uv0.xy * threads;
    float px = max(length(fwidth(p)), 1e-4);
    float near = saturate(1.4 - px * 1.6) * detail;
    float e = 0.08;
    float h = fc_weave(p, weave);
    float hx = fc_weave(p + float2(e, 0), weave), hy = fc_weave(p + float2(0, e), weave);
    float2 g = float2(hx - h, hy - h) / e * near * 0.18;
    float3 nTS = normalize(float3(tn.xy - g, max(tn.z, 0.2)));
    normal = fc_toWorld(nTS, normalWS, tangentWS, bitangentWS);
    occlusion = 1.0 - 0.25 * near * (1.0 - h);
    float rim = pow(1.0 - saturate(dot(normalize(normalWS), normalize(viewWS))), 4.0);
    baseColour = c.rgb * (0.94 + 0.12 * h * near) + sheen * rim * (0.35 + c.rgb);
    smoothness = smooth;
}

#endif
