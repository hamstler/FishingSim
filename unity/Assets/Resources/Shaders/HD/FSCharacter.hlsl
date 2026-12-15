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
// The albedo as painted, over the model's own normal map (pores, furrows, knuckles, wrinkles baked by the factory in 3D)
// and, when the model has one (_UseMR 1), its glTF metallic-roughness picture: R the baked occlusion, G the roughness,
// A the skin's thinness for the light coming through (factory skin.py: ears, nose wings, lids and fingers thin, the
// forehead and cheeks over bone thick; 1 = no map: an older model). Pores finer than the picture as a procedural
// micro-normal in metres (TEXCOORD_1 from angler_import.py: _PoreScale pores a metre, ~1.1 mm apart at 900), fading
// out once a pore is under a pixel; without that set none (atlas UVs gave every part of the body another pore size:
// big bumps on the hands). The sheen breaks into oilier and drier patches a few centimetres across.
// First person: the angler's own surfaces nearer the camera than this are not drawn (Player.NearCut; 0 in third person)
float _FSNearCut;
// (0.22.9) and between _FSNearCut and _FSNearCut + _FSNearFade they dissolve (a dither in 2.5 mm world cells): an arm swinging
// past the eyes in the cast was cut hard into a torn sleeve across the view
float _FSNearFade;

void FSNearClip(float3 posRWS, float fade)
{
    if (_FSNearCut <= 0.0)
        return;
    float t = saturate((length(posRWS) - _FSNearCut) / max(fade, 1e-4));
    // 0.8 mm world cells, re-rolled every frame (TAA averages the dither into a see-through fade, not a speckle)
    float3 cell = floor(GetAbsolutePositionWS(posRWS) * 1250.0) + (_FrameCount % 8) * 17.0;
    float n = frac(sin(dot(cell, float3(12.9898, 78.233, 37.719))) * 43758.5453);
    clip(t - n * 0.999 - 0.0005);
}

void FSSkinFrag_float(float3 posRWS, float3 normalWS, float3 tangentWS, float3 bitangentWS, float4 uv0, float4 uv1,
    UnityTexture2D mainTex, float4 tint, UnityTexture2D bumpMap, float bumpScale, UnityTexture2D mrMap, float useMR,
    float smooth, float pores, float poreScale, float thicknessIn,
    out float3 baseColour, out float3 normal, out float smoothness, out float occlusion, out float thickness, out float subsurfaceMask)
{
    // (0.22.9) the Meshy body is one surface: its neck and collar skin lie by the first-person camera too
    FSNearClip(posRWS, 0.08);   // the hands: a short dissolve only (12-20 cm: the left hand by the chin at the top of the stroke; a wider one speckled them)
    float4 c = FSSample(mainTex, uv0.xy) * tint;
    baseColour = c.rgb;
    float3 tn = FSUnpackNormal(FSSample(bumpMap, uv0.xy));
    tn.xy *= bumpScale;
    float4 mr = lerp(float4(1, 1 - smooth, 0, 1), FSSample(mrMap, uv0.xy), useMR);
    // metres: the set is all zero on a mesh without it
    float metric = step(1e-7, length(fwidth(uv1.xy)));
    float2 p = uv1.xy * poreScale;
    float px = max(length(fwidth(p)), 1e-4);
    float near = saturate(1.5 - px * 1.5) * metric;
    float3 n1 = fc_noise(p);
    float3 n2 = fc_noise(p * 2.7 + 17.3);
    float2 g = (0.5 * n1.yz + n2.yz) * pores * near;
    // 0.05, the finer octave leading: at 0.18 and still at 0.1 the woman's forehead read as orange peel in grazing sun
    // (round 1 mm bumps); the factory's normal map carries the pores' own shape, this is only the micro-relief
    normal = fc_toWorld(normalize(float3(tn.xy - g * 0.05, max(tn.z, 0.2))), normalWS, tangentWS, bitangentWS);
    // the pits hold a little shade and the sheen breaks up over them; the model's baked occlusion in the creases
    occlusion = (1.0 - 0.08 * near * pores * saturate(0.55 - n1.x)) * mr.r;
    float oil = fc_noise(uv1.xy * 25.0).x * metric + 0.5 * (1.0 - metric);
    // the T-zone (forehead, nose, the middle of the face: where the factory's map is already glossier, ~0.45 against the
    // cheeks' 0.55) down to ~0.36: the face read flat and matt at noon (Dostęp 2026-12-14)
    float rough = mr.g - 0.09 * saturate((0.52 - mr.g) / 0.07) * useMR;
    smoothness = saturate(1.0 - rough + (oil - 0.5) * 0.1 - 0.05 * near * pores * (1.0 - n2.x));
    // thickness (HDRP: 0 thin, the light passes; 1 thick): the factory's map, or the old guess from the curvature
    // without the map one even thickness: the old guess from the curvature made every crease, the lids, the nose's
    // wings and the ear near 0 (all light through, HDRP's orange transmission tint): the face read orange plastic at
    // noon (r31: R/G 1.55, G/B 1.44 against the albedo's 1.36/1.30; the factory's map was lost in a JPEG)
    float guess = saturate(thicknessIn);
    bool mapped = mr.a < 0.997;
    thickness = mapped ? saturate(1.0 - mr.a) : guess;
    // the scattering's blur: full where the skin is thin, less over bone (a waxy forehead and cheeks otherwise)
    subsurfaceMask = mapped ? lerp(0.55, 1.0, saturate(mr.a * 1.6)) : 1.0;
}

// ---- FS/Hair (also brows and lashes) ------------------------------------------------------------------------------
// 1 while the world's camera resolves over frames (TAA, DLSS, FSR 2, TAA Upscale: HdLook.Camera); the strands' edges are
// then dithered (a coverage threshold hashed per pixel and frame) and the resolve makes them soft, else cut at _Cutoff
float _FSTemporalAA;
// first person (Player, 0.22.6): the clothes within this of the camera are not drawn (m; 0 in third person): walking and
// running the vest's and the collar's inside came into the picture (the user's play test of 0.22.5)

// Cut-out strands lit by HDRP's Hair (Kajiya-Kay on cards): the strand runs along the card's U or V (_StrandAxis), a
// darker root (the alpha's soft edge), the albedo's own normal map where it has one. Both highlights take the hair's own
// colour: the first (the strand's surface, _Aniso its strength: 0 for the brows) half white, half the hair's hue, the
// second (the light through the strand) and the sky's reflection (HDRP tints it with the second) the hair's hue. Under
// HDRP Lit's anisotropy the reflected sky gave dark hair a bluish sheen (Dostęp 2026-12-14).
void FSHairFrag_float(float3 normalWS, float3 tangentWS, float3 bitangentWS, float4 uv0,
    UnityTexture2D mainTex, float4 tint, UnityTexture2D bumpMap, float bumpScale, float smooth, float cutoff, float strandAxis, float aniso,
    out float3 baseColour, out float3 normal, out float smoothness, out float occlusion, out float alpha, out float clipAt,
    out float3 strandTS, out float3 transmittance, out float rim, out float3 specTint, out float specShift,
    out float3 specTint2, out float smoothness2, out float specShift2)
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
#if !(defined(SHADERPASS) && defined(SHADERPASS_SHADOWS) && SHADERPASS == SHADERPASS_SHADOWS)
    if (_FSTemporalAA > 0.5)
    {
        // pixel-sized cells in the picture (the footprint's power of two: steady as the head turns), a new pattern each
        // frame: the resolve averages a strand's soft edge to its coverage instead of a cut-out silhouette
        // (Dostęp 2026-12-14: hair and brows read as black paper cut-outs)
        float raw = 0.5 * log2(max(max(dot(tdx, tdx), dot(tdy, tdy)), 1e-8));
        float2 cell = floor(texel * exp2(-floor(raw)));
        float h = frac(fc_hash(cell) + _FrameCount * 0.6180339);
        clipAt = lerp(0.12, 0.88, h);
    }
#endif
    float3 tn = FSUnpackNormal(FSSample(bumpMap, uv0.xy));
    tn.xy *= bumpScale;
    normal = fc_toWorld(normalize(float3(tn.xy, max(tn.z, 0.2))), normalWS, tangentWS, bitangentWS);
    // strand-to-strand variation keeps the highlight from being one sheet
    float v = fc_noise(uv0.xy * float2(220.0, 9.0)).x;
    baseColour = c.rgb * (0.85 + 0.3 * v);
    // a soft shade towards the roots and the thin ends only (0.55 made the hair and brows near black)
    occlusion = lerp(0.82, 1.0, saturate(alpha * 1.4));
    smoothness = saturate(smooth + (v - 0.5) * 0.1);
    // the strand in the card's tangent space (HDRP turns it to the world with the geometry's frame)
    strandTS = strandAxis > 0.5 ? float3(0.0, 1.0, 0.0) : float3(1.0, 0.0, 0.0);
    // the hair's hue at full brightness, a fifth of the way back to white (a dark brown's hue alone was a strong orange)
    float3 hue = lerp(1.0, baseColour / max(max(baseColour.r, max(baseColour.g, baseColour.b)), 1e-3), 0.8);
    specTint = lerp(1.0, hue, 0.5) * aniso;
    specTint2 = hue * 0.75;
    smoothness2 = smoothness * 0.8;
    // the highlights' shift along the strand wanders from strand to strand
    specShift = 0.1 + (v - 0.5) * 0.08;
    specShift2 = -0.1 + (v - 0.5) * 0.08;
    transmittance = sqrt(saturate(baseColour)) * 0.6;
    rim = 0.15;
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
    // the upper lid's shade on the ball: the part of the ball that faces up lies under the lid and its lashes
    // (world up: the head is near upright in every clip), a softer one under the lower lid
    float lidUp = smoothstep(0.12, 0.55, n.y), lidDown = smoothstep(0.35, 0.75, -n.y);
    baseColour = c.rgb * (1.0 - limbalIn * limbal) * (1.0 - 0.42 * lidUp - 0.18 * lidDown);
    normal = n;
    // the sclera duller than the cornea and with less clear coat (one wet highlight, not a glass marble: the model's
    // own cornea and its tear film add theirs)
    smoothness = lerp(smooth * 0.7, smooth, inIris);
    coatMask = lerp(0.35, 1.0, inIris);
}

// ---- FS/Cornea --------------------------------------------------------------------------------------------------------
// The model's own cornea (V0.3 from build v03h): a clear dome over the eyeball, drawn transparent with HDRP's preserved
// specular, so it adds only the wet highlights and the sky's reflection; nearly no colour of its own.
void FSCorneaFrag_float(float3 normalWS, float4 tint, float smooth, float alphaIn,
    out float3 baseColour, out float3 normal, out float smoothness, out float alpha)
{
    baseColour = tint.rgb;
    float3 n = normalize(normalWS);
    // the dome's rim seen edge on: the Fresnel there went to 1 and the sky drew a thin bright line along both lids (the
    // Solver on v22/v23, 2026-12-14, unchanged with the cornea tucked 0.8 mm under them). Where the surface turns away the
    // normal leans towards the camera (its view axis: the eye is small on the screen), so the reflection is the head-on
    // 2 % of a wet surface, and it is rougher there
    float3 toCamera = normalize(UNITY_MATRIX_V[2].xyz);
    float edge = 1.0 - smoothstep(0.15, 0.5, dot(n, toCamera));
    normal = normalize(lerp(n, toCamera, 0.85 * edge));
    smoothness = smooth * lerp(1.0, 0.6, edge);
    alpha = alphaIn;
}

// ---- FS/Cloth ---------------------------------------------------------------------------------------------------------
// The garment's picture and normal map (folds, seams) with the cloth's weave as procedural micro-relief (_Weave 0 plain
// shirting, 1 twill, 2 canvas), _Threads repeats a metre of TEXCOORD_1 (per UV unit without it), fading out once a
// thread is under a pixel; a faint lint sheen at grazing angles from the fibres.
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

void FSClothFrag_float(float3 posRWS, float3 normalWS, float3 tangentWS, float3 bitangentWS, float3 viewWS, float4 uv0, float4 uv1,
    UnityTexture2D mainTex, float4 tint, UnityTexture2D bumpMap, float bumpScale, float smooth, float weave, float threads, float detail, float sheen,
    UnityTexture2D detailMap, float detailTile,
    out float3 baseColour, out float3 normal, out float smoothness, out float occlusion)
{
    FSNearClip(posRWS, _FSNearFade);
    float4 c = FSSample(mainTex, uv0.xy) * tint;
    float3 tn = FSUnpackNormal(FSSample(bumpMap, uv0.xy));
    tn.xy *= bumpScale;
    // the threads in metres where the garment has TEXCOORD_1 in metres (angler_import.py: _Threads a metre, 900 =
    // 1.1 mm threads, a flannel's), else as before in the atlas's UVs (a check the size of a finger on the sleeve)
    float metric = step(1e-7, length(fwidth(uv1.xy)));
    float2 p = (metric > 0.5 ? uv1.xy : uv0.xy) * threads;
    float px = max(length(fwidth(p)), 1e-4);
    float near = saturate(1.4 - px * 1.6) * detail;
    float e = 0.08;
    float h = fc_weave(p, weave);
    float hx = fc_weave(p + float2(e, 0), weave), hy = fc_weave(p + float2(0, e), weave);
    float2 g = float2(hx - h, hy - h) / e * near * 0.18;
    float dAlb = 1.0, dSmooth = 0.0;
    if (detailTile > 0.0 && metric > 0.5)
    {
        // the factory's photographed cloth (a CC0 Poly Haven set: the garment's own threads, extras.detail_map): one tile
        // of detailTile per metre of TEXCOORD_1, Unity HDRP detail packing (R albedo, 0.5 neutral; G normal Y; B
        // smoothness, 0.5 neutral; A normal X; OpenGL), high-passed, so its far mips average out to neutral by themselves.
        // In place of the procedural weave (the user, 2026-12-14: "tekstury wysokiej jakości")
        float4 d = FSSample(detailMap, uv1.xy * detailTile);
        g = -(float2(d.a, d.g) * 2.0 - 1.0) * detail;
        dAlb = 1.0 + (d.r - 0.5) * 2.0 * detail;
        dSmooth = (d.b - 0.5) * 2.0 * detail;
        h = 0.5 + 0.5 * saturate(dAlb - 0.5);
        near = 0.0;
    }
    float3 nTS = normalize(float3(tn.xy - g, max(tn.z, 0.2)));
    normal = fc_toWorld(nTS, normalWS, tangentWS, bitangentWS);
    occlusion = 1.0 - 0.25 * near * (1.0 - h);
    float rim = pow(1.0 - saturate(dot(normalize(normalWS), normalize(viewWS))), 4.0);
    baseColour = c.rgb * dAlb * (0.94 + 0.12 * h * near) + sheen * rim * (0.35 + c.rgb);
    smoothness = saturate(smooth + dSmooth * 0.5);
}

#endif
