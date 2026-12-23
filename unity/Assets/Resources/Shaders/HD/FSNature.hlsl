// The forest, plants and stones on HDRP (ported from BuiltinShaders/Plant, Foliage, GrassCard, PlantLeaf, PlantBark,
// Bark, Rock, RockModel, Backdrop). The light through leaves is HDRP's translucency (the Foliage diffusion profile)
// instead of the Built-in shaders' backlight term; the per-instance tint is FSTint().
#ifndef FS_NATURE_HLSL
#define FS_NATURE_HLSL

#define FS_USE_TINT
#include "FSCommon.hlsl"
#include "FSWaves.hlsl"

float3 FSTintOrWhite()
{
    float3 t = FSTint().rgb;
    return dot(t, 1) < 1e-4 ? 1 : t;
}

// ---- one wind for every plant (stage 4b) ---------------------------------------------------------------------------
// The game's _FoliageWind (DayCycle: wind + rain) and the lake's wind direction (_WaterDir, Waves.cs): grass, reeds,
// shrubs and trees lean downwind and gusts sweep across the map along the wind (the same field everywhere, so a gust
// runs over the meadow into the trees), with a little sway across it.
float2 fs_windDir()
{
    return normalize(_WaterDir + float2(1e-5, 0));
}

// 0.35 (lull) .. 1 (gust) at a place: long bands travelling downwind at ~6 m/s, broken up across the wind
float fs_gust(float3 p)
{
    float2 d = fs_windDir();
    float along = dot(p.xz, d), across = dot(p.xz, float2(-d.y, d.x));
    float g = sin(along * 0.11 - _FoliageTime * 0.7 + sin(across * 0.045) * 1.7) * 0.5 + 0.5;
    g *= 0.55 + 0.45 * sin(along * 0.037 + across * 0.06 - _FoliageTime * 0.23);
    return 0.35 + 0.65 * g * g * (3.0 - 2.0 * g);
}

// a world-space bend (metres per metre of free height) at a place: downwind lean with the gusts, sway across the wind
float3 fs_windBend(float3 p, float phase)
{
    float2 d = fs_windDir();
    float gust = fs_gust(p);
    float wind = _FoliageWind;
    float lean = (0.04 + 0.3 * wind) * gust + 0.05 * wind * sin(_FoliageTime * 1.3 + phase);
    float across = (0.025 + 0.06 * wind) * sin(_FoliageTime * 1.1 + phase * 1.7);
    return float3(d.x * lean - d.y * across, 0, d.y * lean + d.x * across);
}

// ---- the ground kept clear of plants (GroundClear in Forest.cs) -------------------------------------------------------
// Things lying on the ground (the rowboat, following its hull every frame; the canoe, camp gear, logs, shore stones)
// give their footprints: centre xz and their right axis (x, z), half width, half length and roundness (0 box .. 1
// ellipse). A grass clump or a small plant whose foot stands in one is not drawn (the user: grass through the boats).
#define FS_CLEAR_MAX 32
float4 _GroundClear[FS_CLEAR_MAX];
float4 _GroundClearSize[FS_CLEAR_MAX];
float _GroundClearCount;

// 0 where a plant standing at origin would come up through a thing on the ground, else 1
float fs_groundKeep(float3 origin)
{
    int n = min((int)_GroundClearCount, FS_CLEAR_MAX);
    [loop] for (int i = 0; i < n; i++)
    {
        float4 c = _GroundClear[i];
        float4 s = _GroundClearSize[i];
        float2 d = origin.xz - c.xy;
        float2 l = float2(dot(d, c.zw), dot(d, float2(-c.w, c.z))) / s.xy;
        float inside = lerp(max(abs(l.x), abs(l.y)), length(l), s.z);
        if (inside < 1.0)
            return 0.0;
    }
    return 1.0;
}

// ---- FS/Plant: vertex colour x tint, swaying by vertex alpha, floating plants ride the waves -----------------------
void FSPlantVert_float(float3 posWS, float4 colour, float floating, float swayAmount, out float3 position)
{
    float3 origin = FSOrigin();
    float keep = fs_groundKeep(origin);
    float3 w = posWS;
    if (floating > 0.5)
    {
        float3 d = gerstner(w.xz, 0, VERTEX_WAVES);
        w.y += d.y + 0.45 * _WaterAmp;
        w.xz += d.xz;
    }
    else
    {
        float sway = (1.0 - colour.a) * swayAmount;
        float phase = origin.x * 0.7 + origin.z * 0.53;
        float3 bend = fs_windBend(origin, phase) * 0.8;
        bend.xz += sin(_FoliageTime * 5.0 + w.y * 3.0 + phase) * 0.015 * (0.3 + _FoliageWind);
        w.xz += bend.xz * sway;
        w.y -= dot(bend.xz, bend.xz) * sway * 0.5;   // the tip swings round, not out
    }
    // a plant under a thing on the ground folds into its foot (degenerate triangles, nothing drawn)
    position = FSWorldToObjectPos(w) * keep;
}

// reeds, flowers, lilies: lit through from behind like the leaves (thin blades; lily pads face the sky, so the sun
// never shines through them)
void FSPlantFrag_float(float4 colour, float gloss, out float3 baseColour, out float smoothness, out float thickness, out float specOcclusion)
{
    baseColour = colour.rgb * FSTint().rgb;
    smoothness = gloss;
    thickness = 0.55;
    specOcclusion = 0.85;
}

// ---- FS/Foliage: leaf-card crowns (atlas), darker deep inside (vertex alpha), far crowns darker and greyer ----------
// Forest's far crowns end and its horizon crowns (tint alpha 2: a few big cards per tree) begin at _FarTreeEnd, each
// tree at its own distance between 0.88 and 1 of it (no seam line; the two never overlap or leave a gap). 0 = unset.
// The stands on the land round the map (tint alpha 3) are horizon crowns at any distance (FS_STAND_SWAP 0).
float _FarTreeEnd, _FSCanopyLod, _FSBladeRange;
#define FS_STAND_SWAP 0.0

void FSFoliageVert_float(float3 posOS, float3 posWS, out float3 position)
{
    float3 origin = FSOrigin();
    float a = FSTint().a;
    // Remote stands have no second mesh. Leaf flutter is subpixel here.
    if (_FSCanopyLod > 0.5 && a > 2.5)
    {
        position = posOS;
        return;
    }
    float end = _FarTreeEnd * (a > 2.5 || (a > 1.1 && a < 1.5) ? FS_STAND_SWAP : 1.0);
    float swap = end * (0.88 + 0.12 * frac(sin(dot(origin.xz, float2(12.9898, 78.233))) * 43758.5453));
    float seen = distance(origin, _WorldSpaceCameraPos);
    float keep = a > 1.5 ? step(swap, seen) * step(0.5, _FarTreeEnd) : (_FarTreeEnd < 0.5 || seen < swap ? 1.0 : 0.0);
    if (keep < 0.5)
    {
        position = 0;   // folded into the crown's middle: nothing drawn
        return;
    }
    if (_FSCanopyLod > 0.5 && seen > 175.0)
    {
        position = posOS;
        return;
    }
    float phase = origin.x * 0.31 + origin.z * 0.27;
    float h = clamp(posOS.y + 2.0, 0.0, 6.0);
    float3 bend = FSWorldToObjectDir(fs_windBend(origin, phase)) * FSObjectScale();
    float2 sway = bend.xz * 0.1 * h;
    float flutter = sin(_FoliageTime * 8.0 + dot(posWS, float3(3.1, 4.7, 2.3))) * 0.02 * _FoliageWind * fs_gust(posWS);
    position = posOS;
    position.xz += (sway + flutter) * (1.0 - _FSCanopyLod * smoothstep(90.0,175.0,seen));
    position.y += flutter * 0.5;
}

void FSFoliageFrag_float(float3 posWS, float4 uv0, float4 colour, UnityTexture2D leaves, float4 translucency,
    out float3 baseColour, out float occlusion, out float smoothness, out float alpha, out float clipAt, out float thickness,
    out float specOcclusion)
{
    float4 leaf = FSSample(leaves, uv0.xy);
    float dist = distance(posWS, _WorldSpaceCameraPos);
    alpha = leaf.a;
    // the atlases keep their coverage in every mip (CoverageMips): only a little lower far off against shimmering gaps
    clipAt = lerp(0.5, 0.38, smoothstep(25.0, 110.0, dist));
    float shade = colour.a;                          // 1 on the crown's outside, 0 deep inside
    float3 tint = FSTint().rgb;
    float3 albedo = leaf.rgb * tint * lerp(0.72, 1.0, shade);
    float far = smoothstep(30.0, 220.0, dist);
    float grey = FSLum(albedo);
    baseColour = lerp(albedo, lerp(grey, albedo, 0.68) * 0.66, far);
    occlusion = lerp(0.35, 1.0, saturate(shade * 1.4 - 0.4)) * (1.0 - 0.3 * far);
    smoothness = 0.38;
    // light through the leaves: the outer leaves thin (the sun shines through the crown's edge), the inner ones thick
    // (light through a whole crown is gone); far crowns flatter. Never thinner than 0.3: thinner leaves glared in the
    // studios' back light
    thickness = lerp(lerp(0.85, 0.3, shade), 0.7, far) * (1.0 - 0.3 * FSLum(translucency.rgb));
    specOcclusion = occlusion * occlusion;
}

// ---- FS/GrassCard: photographed clumps, each instance one atlas cell, tinted part way to the meadow ---------------
int gc_cell(float3 origin)
{
    float pick = frac(sin(dot(floor(origin.xz * 7.0), float2(12.9898, 78.233))) * 43758.5453);
    return (int)min(pick * 4.0, 3.0);
}

void FSGrassCardVert_float(float3 posOS, float3 normalOS, float4 uv0, float4 cellHeight, float4 cellWidth, UnityTexture2D noiseTex,
    out float3 position, out float3 normal)
{
    float3 origin = FSOrigin();
    int cell = gc_cell(origin);
    float h = cellHeight[cell], w = cellWidth[cell];
    float3 v = posOS;
    bool ribbon = uv0.x < 0.0;
    float blend = 0.0;
    if (_FSBladeRange > 0.0)
    {
        float d = distance(origin.xz, _WorldSpaceCameraPos.xz);
        blend = 1.0 - smoothstep(_FSBladeRange*.5, _FSBladeRange, d);
    }
    if (ribbon)
    {
        if (blend <= 0.0) { position=0; normal=normalOS; return; }
        v *= blend;
    }
    else
    {
        // Keep a low photographic understorey while the solid tips emerge.
        v.y *= (h / 0.5) * (1.0 - .31*blend);
        v.xz *= w;
    }
    float tip = uv0.y;
    // downwind with the gusts (world space, so every clump bends the same way whatever its turn), a little noise per
    // clump and a flutter of the blades
    float g = FSSampleLod(noiseTex, origin.xz * 0.02 + fs_windDir() * _FoliageTime * 0.05, 0).r;
    float3 bend = fs_windBend(origin, origin.x * 1.7 + origin.z * 1.3) * (0.7 + 0.6 * g) * 0.6;
    float3 flutter = float3(sin(_FoliageTime * 3.2 + origin.x * 1.7 + origin.z * 1.3 + v.x * 7.0), 0,
                            cos(_FoliageTime * 2.7 + origin.z * 1.9 + v.z * 6.0)) * 0.03 * (0.3 + _FoliageWind);
    float3 offWS = (bend + flutter) * tip * tip;
    offWS *= ribbon ? blend : 1.0-.31*blend;
    offWS.y = -dot(offWS.xz, offWS.xz) * 0.8;
    v += FSWorldToObjectDir(offWS);
    position = v * fs_groundKeep(origin);
    // the clump's normals (up and out from its middle) lean further up (a clump is lit much like the meadow it stands in)
    normal = normalize(lerp(normalOS, float3(0, 1, 0), 0.4));
}

void FSGrassCardFrag_float(float4 uv0, UnityTexture2D cards, float4 cellHeight, float4 cellWidth, float4 cardMean, UnityTexture2D noiseTex,
    out float3 baseColour, out float3 emission, out float occlusion, out float smoothness, out float alpha, out float clipAt,
    out float thickness, out float specOcclusion)
{
    float3 origin = FSOrigin();
    int cell = gc_cell(origin);
    float h = cellHeight[cell], w = cellWidth[cell];
    if (uv0.x < 0.0)
    {
        float tip=saturate(uv0.y);
        float3 root=FSTint().rgb;
        float3 pigment=lerp(float3(.57,.67,.49),float3(.94,.91,.76),saturate(-uv0.x));
        if (uv0.x < -1.5) pigment=float3(1.31,.91,.53);
        float variation=frac(sin(dot(origin.xz,float2(17.37,63.91)))*2323.1);
        baseColour=root*pigment*lerp(.39,1.05,tip)*lerp(.75,1.07,variation);
        alpha=1; clipAt=.5; emission=0;
        occlusion=lerp(.38,1.0,tip);
        smoothness=.135;
        thickness=lerp(.76,.38,tip);
        specOcclusion=occlusion*occlusion;
        return;
    }
    float2 corner = float2((cell % 2) * 0.5, 0.5 - (cell / 2) * 0.5);
    float4 cellBox = float4(corner + float2(0.5 * (1.0 - w) * 0.5, 0.0), 0.5 * w, 0.5 * h);
    // the meadow's colour per clump (the Built-in shader worked it out per vertex; the same for every pixel of a clump)
    float3 base = FSTint().rgb;
    float macro = FSSampleLod(noiseTex, origin.xz * 0.013, 0).r;
    float mid = FSSampleLod(noiseTex, origin.xz * 0.09 + float2(0.37, 0.11), 0).r;
    float fine = FSSampleLod(noiseTex, origin.xz * 0.43 + float2(0.71, 0.29), 0).r;
    float finer = FSSampleLod(noiseTex, origin.xz * 1.7 + float2(0.13, 0.57), 0).r;
    float dry = smoothstep(0.52, 0.78, macro * 0.6 + fine * 0.25 + finer * 0.15);
    float lush = smoothstep(0.55, 0.8, (1.0 - macro) * 0.55 + mid * 0.45);
    float lumBase = FSLum(base), lumMean = max(FSLum(cardMean.rgb), 0.002);
    float3 hue = base / max(lumBase, 0.002) * lumMean / max(cardMean.rgb, 0.002);
    float3 k = clamp(lumBase / lumMean, 0.65, 1.0) * lerp(1.0, clamp(hue, 0.85, 1.15), 0.3);
    k *= lerp(0.88, 1.08, macro);
    k = lerp(k, k * float3(1.16, 1.02, 0.7), dry * 0.55);
    k = lerp(k, k * float3(0.8, 0.9, 0.76), lush * 0.45);
    float3 tintK = clamp(k, 0.35, 1.05);

    float2 uv = cellBox.xy + uv0.xy * cellBox.zw;
    float4 c = FSSample(cards, uv);
    // the card atlas keeps its coverage in every mip (CoverageMips at the cutoff 0.5): no alpha lift by mip any more
    alpha = c.a;
    clipAt = 0.5;
    float t = smoothstep(0.0, 1.0, uv0.y);
    baseColour = c.rgb * tintK;
    emission = c.rgb * tintK * 0.02 * t * GetInverseCurrentExposureMultiplier();
    // the clump's foot sits in the others' shade: dark ambient and no sky sheen down there
    occlusion = lerp(0.4, 1.0, t);
    smoothness = 0.12;
    thickness = lerp(0.75, 0.45, t);
    specOcclusion = occlusion * occlusion;
}

// ---- FS/PlantLeaf: the Meshy plant set's leaves (R tint, G phase, A height on the leaf; UV1.x the depth in the crown) -
// the plant's sway (shared with FS/PlantBark so the leaves stay on their twigs): downwind lean growing with the height
// in the model (the models are about one unit high), gusts from the shared field
float3 fs_plantSway(float3 posOS, float3 origin)
{
    float phase = origin.x * 0.31 + origin.z * 0.27;
    float h = saturate(posOS.y);
    // turned into the model's frame at its own length (the model is ~1 unit high: 0.25 x lean x the plant's height
    // at the top, ~15 cm on a 5 m tree in a breeze)
    float3 bend = FSWorldToObjectDir(fs_windBend(origin, phase)) * FSObjectScale();
    return float3(bend.x, 0, bend.z) * 0.25 * h * h;
}

void FSPlantLeafVert_float(float3 posOS, float4 colour, out float3 position)
{
    float3 origin = FSOrigin();
    float leafPhase = colour.g * 6.2832;
    float f = sin(_FoliageTime * 9.0 + leafPhase) * 0.0035 * colour.a * (0.4 + _FoliageWind) * (0.5 + 0.5 * fs_gust(origin));
    position = posOS + fs_plantSway(posOS, origin);
    position.xz += float2(f, -f * 0.6);
    position.y += f * 0.5;
}

void FSPlantLeafFrag_float(float3 posWS, float4 uv0, float4 uv1, float4 colour, UnityTexture2D leafTex, float4 translucency, float cutoff, float photo,
    out float3 baseColour, out float occlusion, out float smoothness, out float alpha, out float clipAt, out float thickness,
    out float specOcclusion)
{
    float2 uv = uv0.xy;
    float pick = frac(colour.g * 7.31 + 0.13);
    if (photo > 0.5 && uv.x < 0.5)
    {
        float k = floor(pick * 4.0);
        float2 cell = float2(fmod(k, 2.0), floor(k * 0.5));
        uv = float2((cell.x + uv.x * 2.0) * 0.25, (cell.y + uv.y) * 0.5);
    }
    float4 leaf = FSSample(leafTex, uv);
    float dist = distance(posWS, _WorldSpaceCameraPos);
    alpha = leaf.a;
    // the photographed atlases keep their coverage in every mip (CoverageMips at _Cutoff)
    clipAt = lerp(cutoff, cutoff * 0.8, smoothstep(20.0, 90.0, dist));
    bool fruit = uv0.x > 0.99 && uv0.y > 0.97;
    float3 tint = FSTintOrWhite();
    float3 albedo = fruit ? colour.rgb : leaf.rgb * lerp(0.85, 1.12, colour.r) * tint;
    if (!fruit)
    {
        float g0 = FSLum(albedo);
        albedo = lerp(g0.xxx, albedo, 0.82) * 0.8;
        float v1 = frac(colour.g * 91.7), v2 = frac(colour.g * 37.3 + 0.5), v3 = frac(colour.g * 53.9 + 0.21);
        albedo *= lerp(0.7, 1.18, v1 * v1 * (3.0 - 2.0 * v1)) * float3(lerp(0.92, 1.08, v2), 1.0, lerp(1.06, 0.88, v2));
        float yellow = smoothstep(0.91, 0.97, v3);
        float red = smoothstep(0.97, 0.995, v3);
        float l = FSLum(albedo);
        albedo = lerp(albedo, l * float3(1.45, 1.25, 0.42), yellow * lerp(0.55, 0.9, v2));
        albedo = lerp(albedo, l * float3(1.7, 0.78, 0.38), red * 0.85);
    }
    // depth in the crown (Forest.CrownDepth): inner leaves in the crown's own shade
    float depth = saturate(uv1.x);
    float inner = depth * depth * (3.0 - 2.0 * depth);
    albedo *= lerp(1.0, 0.82, inner);
    float far = smoothstep(30.0, 200.0, dist);
    float grey = FSLum(albedo);
    baseColour = lerp(albedo, lerp(grey, albedo, 0.7) * 0.7, far);
    occlusion = fruit ? 1.0 : lerp(0.75, 1.0, colour.a) * lerp(1.0, 0.3, inner);
    smoothness = 0.35;
    thickness = fruit ? 1.0 : lerp(lerp(0.32, 0.9, inner), 0.75, far) * (1.0 - 0.25 * FSLum(translucency.rgb));
    specOcclusion = occlusion * occlusion;
}

// ---- FS/PlantBark: the Meshy plant set's wood; _BarkTriplanar (the willow's packed atlas) and _BarkScan (scanned
// normal map) replace the Built-in BARK_TRIPLANAR / BARK_SCAN keywords --------------------------------------------
void FSPlantBarkVert_float(float3 posOS, out float3 position)
{
    position = posOS + fs_plantSway(posOS, FSOrigin());
}

float3 pb_scannedSlope(UnityTexture2D barkNormal, float2 uv, float3 dpdx, float3 dpdy, float3 n)
{
    float2 du = ddx(uv), dv = ddy(uv);
    float3 a = cross(dpdy, n), b = cross(n, dpdx);
    float3 t = a * du.x + b * dv.x;
    float3 v = a * du.y + b * dv.y;
    float scale = sign(dot(dpdx, a)) * rsqrt(max(max(dot(t, t), dot(v, v)), 1e-20));
    float3 sampleNormal = FSSample(barkNormal, uv).rgb * 2.0 - 1.0;
    return (t * sampleNormal.x + v * sampleNormal.y) * scale / max(sampleNormal.z, 0.35);
}

void FSPlantBarkFrag_float(float3 posOS, float3 posRWS, float3 normalOS, float3 normalWS, float4 uv0, UnityTexture2D mainTex, UnityTexture2D barkNormal,
    float normalStrength, float woodExposure, float4 tint, float relief, float triplanar, float scan,
    out float3 baseColour, out float3 normal, out float smoothness, out float occlusion)
{
    float3 weights = pow(abs(normalize(normalOS)), 6.0);
    weights /= max(dot(weights, 1.0), 1e-5);
    // (the Built-in shader projected the unswayed vertex; the sway is a few centimetres at the crown)
    float3 p = posOS * FSObjectScale();
    float4 c;
    if (triplanar > 0.5)
        c = (FSSample(mainTex, p.zy) * weights.x + FSSample(mainTex, p.xz) * weights.y + FSSample(mainTex, p.xy) * weights.z) * tint;
    else
        c = FSSample(mainTex, uv0.xy) * tint;
    float l = FSLum(c.rgb);
    float3 n = normalize(normalWS);
    if (scan > 0.5)
    {
        float3 dx = ddx(posRWS), dy = ddy(posRWS);
        float3 slope;
        if (triplanar > 0.5)
            slope = pb_scannedSlope(barkNormal, p.zy, dx, dy, n) * weights.x + pb_scannedSlope(barkNormal, p.xz, dx, dy, n) * weights.y
                  + pb_scannedSlope(barkNormal, p.xy, dx, dy, n) * weights.z;
        else
            slope = pb_scannedSlope(barkNormal, uv0.xy, dx, dy, n);
        normal = normalize(n + slope * normalStrength);
    }
    else
        normal = tk_bump(n, posRWS, l * relief);
    float3 wood = c.rgb * woodExposure * FSTintOrWhite();
    float fadeBark = smoothstep(8.0, 42.0, length(posRWS));
    baseColour = lerp(wood, lerp(wood, FSLum(wood).xxx, 0.4) * 0.78, fadeBark);
    smoothness = 0.12;
    // the bark's furrows (dark in the photograph) hold less of the sky's light (HDRP's specular occlusion follows it)
    occlusion = lerp(0.55, 1.0, saturate(l * 2.8));
}

// ---- FS/Bark: photographed bark tinted to the tree's colour, far trunks darker and flat ----------------------------
void FSBarkFrag_float(float3 posWS, float4 uv0, UnityTexture2D mainTex, UnityTexture2D bumpMap, float4 mean, float relief, float rough,
    out float3 baseColour, out float3 normalTS, out float occlusion, out float smoothness)
{
    float4 a = FSSample(mainTex, uv0.xy);
    float3 n = FSSample(bumpMap, uv0.xy).rgb * 2 - 1;
    float3 tint = FSTint().rgb;
    float3 albedo = saturate(tint * a.rgb / max(mean.rgb, 0.01));
    float dist = distance(posWS, _WorldSpaceCameraPos);
    float far = smoothstep(25.0, 160.0, dist);
    float grey = FSLum(albedo);
    albedo = lerp(albedo, grey.xxx, 0.38 * smoothstep(14.0, 48.0, dist));
    float canopy = smoothstep(_TreeShadowReach * 0.7, _TreeShadowReach + 5.0, dist);
    float3 shaded = lerp(albedo, lerp(grey, albedo, 0.6) * 0.55, canopy);
    baseColour = lerp(shaded, lerp(grey, albedo, 0.5) * 0.4, far);
    normalTS = normalize(float3(n.xy * relief * (1.0 - far), max(n.z, 0.3)));
    float lum = FSLum(a.rgb) / max(FSLum(mean.rgb), 0.01);
    occlusion = lerp(0.5, 1.0, saturate(lum)) * (1.0 - 0.45 * far);
    smoothness = (1.0 - rough) * (1.0 - far);
}

// ---- FS/Rock: the ground's rock layer (Texture2DArray layer 5), triplanar, moss on top ------------------------------
void FSRockFrag_float(float3 posWS, float3 normalWS, UnityTexture2DArray groundAlb, UnityTexture2DArray groundNrm, UnityTexture2D noiseTex,
    float4 rockMean, float4 mossTint, float moss, float tile,
    out float3 baseColour, out float3 normal, out float smoothness)
{
    float3 n = normalize(normalWS);
    float3 tw = pow(abs(n), 4.0);
    tw /= (tw.x + tw.y + tw.z);
    float t = tile * 0.8;
    float2 uy = posWS.xz / t, ux = posWS.zy / t, uz = posWS.xy / t;
    float4 a = SAMPLE_TEXTURE2D_ARRAY(groundAlb.tex, groundAlb.samplerstate, uy, 5) * tw.y
             + SAMPLE_TEXTURE2D_ARRAY(groundAlb.tex, groundAlb.samplerstate, ux, 5) * tw.x
             + SAMPLE_TEXTURE2D_ARRAY(groundAlb.tex, groundAlb.samplerstate, uz, 5) * tw.z;
    float4 qy = SAMPLE_TEXTURE2D_ARRAY(groundNrm.tex, groundNrm.samplerstate, uy, 5);
    float4 qx = SAMPLE_TEXTURE2D_ARRAY(groundNrm.tex, groundNrm.samplerstate, ux, 5);
    float4 qz = SAMPLE_TEXTURE2D_ARRAY(groundNrm.tex, groundNrm.samplerstate, uz, 5);
    float3 tilt = float3(qy.r * 2 - 1, 0, qy.g * 2 - 1) * tw.y + float3(0, qx.g * 2 - 1, qx.r * 2 - 1) * tw.x + float3(qz.r * 2 - 1, qz.g * 2 - 1, 0) * tw.z;
    float3 tint = FSTint().rgb;
    float3 col = a.rgb * tint / max(rockMean.rgb, 0.01);
    col = min(col, float3(0.3, 0.3, 0.29));
    float nz = FSSample(noiseTex, posWS.xz * 0.35 + posWS.y * 0.21).r;
    float m = smoothstep(0.45, 0.8, n.y + (nz - 0.5) * 0.7 + (0.5 - a.a) * 0.4) * moss;
    float3 mossc = mossTint.rgb * (0.7 + 0.6 * nz) * lerp(0.8, 1.2, a.a);
    col = lerp(col, mossc, m);
    normal = normalize(n + tilt * lerp(1.2, 0.4, m));
    baseColour = saturate(col);
    smoothness = 1.0 - lerp(0.75, 0.95, m);
}

// ---- FS/RockModel: the photographed rocks, per-stone tint, moss on faces that look up ------------------------------
void FSRockModelFrag_float(float3 posWS, float3 normalWS, float3 tangentWS, float3 bitangentWS, float4 uv0,
    UnityTexture2D mainTex, UnityTexture2D bumpMap, UnityTexture2D noiseTex, float4 mossTint, float moss, float gloss,
    out float3 baseColour, out float3 normal, out float smoothness)
{
    float4 tint = FSTint();
    if (dot(tint.rgb, tint.rgb) < 1e-4) tint = float4(1, 1, 1, 0);
    float3 c = FSSample(mainTex, uv0.xy).rgb * tint.rgb;
    float3 tn = FSUnpackNormal(FSSample(bumpMap, uv0.xy));
    float3 wn = normalize(tangentWS * tn.x + bitangentWS * tn.y + normalWS * tn.z);
    float n1 = FSSample(noiseTex, posWS.xz * 0.35).r;
    float n2 = FSSample(noiseTex, posWS.xz * 2.1 + posWS.y * 0.7).r;
    float m = smoothstep(0.35, 0.8, wn.y + (n1 - 0.5) * 0.6) * smoothstep(0.3, 0.6, n2 * 0.6 + n1 * 0.4) * moss * (0.6 + tint.a);
    c = lerp(c, mossTint.rgb * (0.7 + 0.6 * n2) * dot(c, float3(0.3, 0.6, 0.1)) * 3.2, saturate(m));
    baseColour = c;
    normal = wn;
    smoothness = lerp(gloss, 0.08, saturate(m));
}

// ---- FS/Backdrop: the land beyond the map (HDRP's fog does the haze the Built-in shader drew itself) ---------------
void FSBackdropFrag_float(float3 posWS, float3 normalWS, float4 colour, UnityTexture2D grain, out float3 baseColour, out float smoothness)
{
    float3 p = posWS;
    float g = FSSample(grain, p.xz * 0.004).r * 0.45 + FSSample(grain, p.xz * 0.019 + 0.3).r * 0.3 + FSSample(grain, p.xz * 0.09 + 0.7).r * 0.25;
    float steep = saturate((0.78 - normalWS.y) * 3.0);
    float3 c = colour.rgb;
    float lum = FSLum(c);
    c = lerp(c, lerp(c, float3(0.11, 0.105, 0.095), 0.7), steep * (lum < 0.3 ? 0.65 : 0.85));
    baseColour = c * (0.7 + 0.6 * g);
    smoothness = 0.05;
}

#endif
