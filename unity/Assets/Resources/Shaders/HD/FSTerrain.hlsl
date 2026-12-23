// The ground on HDRP (ported from BuiltinShaders/Terrain.shader: the Godot game's terrain.gdshader): seven photographed
// layers blended by the mesh's weights and their heights, stochastic tiling, rock and snow, cobbles, the shore's wet band,
// swash film and drift line, rain wetness, caustics, and the far canopy and heath. The helpers are the Built-in file's.
#ifndef FS_TERRAIN_HLSL
#define FS_TERRAIN_HLSL

#include "FSCommon.hlsl"
#include "FSWaves.hlsl"
#include "FSCaustics.hlsl"

float4 _LayerTint[7];       // material arrays (WorldView), not Shader Graph properties
float _LayerRough[7];
float _Wetness;             // global (DayCycle)

float4 SampleA(UnityTexture2DArray t, float2 uv, float L, float2 dx, float2 dy) { return SAMPLE_TEXTURE2D_ARRAY_GRAD(t.tex, t.samplerstate, uv, L, dx, dy); }
float4 SampleN(UnityTexture2DArray t, float2 uv, float L, float2 dx, float2 dy) { return SAMPLE_TEXTURE2D_ARRAY_GRAD(t.tex, t.samplerstate, uv, L, dx, dy); }

float2 tr_turn(float2 p, float a)
{
    float c = cos(a), s = sin(a);
    return float2(c * p.x - s * p.y, s * p.x + c * p.y);
}

float2 tr_hash2(float2 p)
{
    p = float2(dot(p, float2(127.1, 311.7)), dot(p, float2(269.5, 183.3)));
    return frac(sin(p) * 43758.5453);
}

// the stochastic tiling: the triangle-grid corners round this point, their weights, places and turns
struct Hex
{
    float3 w;           // weights of the three corners
    float2 uv[3];       // the photograph's place read for each corner
    float2 cs[3];       // each corner's turn (cos, sin)
    float2 dx, dy;      // the screen derivatives of the plain place
};

Hex MakeHex(float2 uv)
{
    Hex h;
    h.dx = ddx(uv);
    h.dy = ddy(uv);
    // a triangle grid (skewed square cells split in two), about 0.8 photographs across a triangle
    float2 sk = mul(float2x2(1.0, 0.0, -0.57735027, 1.15470054), uv * 1.25);
    float2 base = floor(sk);
    float3 b = float3(frac(sk), 0);
    b.z = 1.0 - b.x - b.y;
    float2 v0, v1, v2;
    if (b.z > 0.0) { h.w = float3(b.z, b.y, b.x); v0 = base; v1 = base + float2(0, 1); v2 = base + float2(1, 0); }
    else { h.w = float3(-b.z, 1.0 - b.y, 1.0 - b.x); v0 = base + float2(1, 1); v1 = base + float2(1, 0); v2 = base + float2(0, 1); }
    float2 vs[3] = { v0, v1, v2 };
    [unroll] for (int k = 0; k < 3; k++)
    {
        float2 r = tr_hash2(vs[k]);
        float a = r.x * 6.2831853;
        h.cs[k] = float2(cos(a), sin(a));
        float2 p = float2(h.cs[k].x * uv.x - h.cs[k].y * uv.y, h.cs[k].y * uv.x + h.cs[k].x * uv.y);
        h.uv[k] = p + tr_hash2(vs[k] + 17.31) * 7.0;
    }
    // sharper corners: less of the soft triple mix, more of each patch's own picture
    h.w = pow(h.w, 3.0);
    h.w /= (h.w.x + h.w.y + h.w.z);
    return h;
}

float2 tr_rot(float2 v, float2 cs) { return float2(cs.x * v.x - cs.y * v.y, cs.y * v.x + cs.x * v.y); }

// the surface shader's analysis pass declares the arrays as plain samplers (no methods): sample them simply there

// ---- cobbles: one stone round a point. edge = metres to the stone's rim, offset = the point from the stone's
// middle (world xz, m), id = the stone's random number
void StreetStone(float2 p, out float edge, out float2 offset, out float id)
{
    // rounded fieldstones ("kocie ³by"): a jittered Voronoi of ~19 cm stones
    const float cell = 0.19;
    float2 q = p / cell;
    float2 b = floor(q);
    float d1 = 9.0, d2 = 9.0;
    float2 c1 = 0;
    [unroll] for (int y = -1; y <= 1; y++)
    [unroll] for (int x = -1; x <= 1; x++)
    {
        float2 g = b + float2(x, y);
        float2 c = g + 0.5 + (tr_hash2(g) - 0.5) * 0.78;
        float d = distance(q, c);
        if (d < d1) { d2 = d1; d1 = d; c1 = c; }
        else if (d < d2) d2 = d;
    }
    edge = (d2 - d1) * 0.5 * cell;
    offset = (q - c1) * cell;
    id = tr_hash2(c1 * 1.37 + 3.1).x;
}

void PlazaStone(float4 _Plaza, float2 p, out float edge, out float2 offset, out float id)
{
    // setts in rings round the square's middle (each ring offset by half a stone): a rosette, not a grid
    const float ring = 0.17;
    float2 q = p - _Plaza.xy;
    float r = max(length(q), 1e-3);
    float ri = floor(r / ring);
    float n = max(6.0, round(6.2831853 * (ri + 0.5) * ring / 0.2));
    float a = atan2(q.y, q.x) / 6.2831853 + 0.5;
    float u = a * n + frac(ri * 0.5);
    float ui = floor(u);
    float fu = frac(u) - 0.5, fr = frac(r / ring) - 0.5;
    float len = 6.2831853 * r / n;
    edge = min((0.5 - abs(fu)) * len, (0.5 - abs(fr)) * ring);
    float2 radial = q / r, tang = float2(-radial.y, radial.x);
    offset = radial * fr * ring + tang * fu * len;
    id = tr_hash2(float2(ri, fmod(ui, n)) + 7.7).x;
}

// the cobbles' colour, tilt and roughness laid over the ground's own (the earth shows in the joints)
void Cobbles(UnityTexture2D tr_noise, float4 _Plaza, float2 p, float weight, float mid, float fine, inout float3 base, inout float3 tilt, inout float rough)
{
    float edge, id; float2 offset;
    // hand-laid, not machine-cut: the pattern wanders a few centimetres
    float2 pw = p + (float2(FSSample(tr_noise, p * 1.9).r, FSSample(tr_noise, p * 1.9 + 0.5).r) - 0.5) * 0.07;
    float fromMiddle = distance(p, _Plaza.xy);
    float inPlaza = 1.0 - step(_Plaza.z - 0.55, fromMiddle);
    if (inPlaza > 0.5) PlazaStone(_Plaza, pw, edge, offset, id); else StreetStone(pw, edge, offset, id);
    // a kerb ring of long dark stones where the square's rosette meets the streets
    float kerb = 1.0 - smoothstep(0.1, 0.13, abs(fromMiddle - (_Plaza.z - 0.42)));
    if (kerb > 0.5)
    {
        float2 q = p - _Plaza.xy;
        float u = (atan2(q.y, q.x) / 6.2831853 + 0.5) * 6.2831853 * fromMiddle / 0.45;
        edge = min((0.5 - abs(frac(u) - 0.5)) * 0.45, (0.13 - abs(fromMiddle - (_Plaza.z - 0.42))));
        offset = 0;
        id = 0.07 + tr_hash2(float2(floor(u), 1.3)).x * 0.05;
    }
    float fw = length(fwidth(p));
    float stone = smoothstep(0.01, 0.022 + fw, edge);
    float3 h3 = frac(float3(id, id * 7.13, id * 13.7));
    // linear colours (the sRGB greys of granite and field stone)
    float3 granite = lerp(float3(0.075, 0.074, 0.072), float3(0.16, 0.15, 0.135), h3.y);
    granite = lerp(granite, float3(0.17, 0.115, 0.085), step(0.8, h3.x));    // a warm reddish stone here and there
    granite = lerp(granite, float3(0.045, 0.046, 0.05), step(h3.x, 0.15));   // and a dark one
    float grain = FSSample(tr_noise, p * 5.3 + id * 9.0).r * 0.45 + FSSample(tr_noise, p * 17.0).r * 0.3 + 0.55;
    float rim = lerp(0.5, 1.0, smoothstep(0.0, 0.04, edge));                 // the rounded rim falls into shadow
    float worn = 1.0 + 0.15 * smoothstep(0.035, 0.09, edge);                  // polished crowns
    float3 stoneCol = granite * grain * worn * rim;
    float3 joint = base * 0.32;
    joint = lerp(joint, float3(0.022, 0.03, 0.012), smoothstep(0.55, 0.75, mid + fine * 0.2) * 0.6);   // moss in the joints
    float pattern = 1.0 - smoothstep(0.03, 0.09, fw);                        // far away: the mean, no shimmering
    float3 cob = lerp(joint, stoneCol, stone);
    cob = lerp(cob, lerp(joint, granite * 0.85, 0.8), 1.0 - pattern);
    // domed stones: the tilt grows towards the rim
    float rr = length(offset);
    float2 dome = offset / max(rr, 1e-4) * smoothstep(0.015, 0.09, rr) * 1.3 * pattern;
    base = lerp(base, cob, weight);
    tilt = lerp(tilt, float3(dome.x, 0, dome.y), weight);
    rough = lerp(rough, lerp(0.92, 0.72, stone), weight);
}

// ---- the far land (FS/Backdrop and the terrain past ~90 m): the Godot game's distant look ---------------------------
// a dark mottled canopy for forest, olive heath and meadow with scrub and copses, cool grey rock with gullies running
// down the fall line, layered beds and heath on its ledges, and snow that gives way to rock on the steep. Colours are
// linear albedo; the noise field (ProcTextures.NoiseField, 8 cells a repeat) is read at world scales in metres.
float ld_n(UnityTexture2D t, float2 p, float repeat) { return FSSample(t, p / repeat).r; }

struct LandNoise
{
    float big, macro, mid, fine, tiny;
};

LandNoise MakeLandNoise(UnityTexture2D t, float2 p)
{
    LandNoise o;
    o.big = ld_n(t, p + 913.0, 6000.0);
    o.macro = ld_n(t, p + 271.0, 2000.0);
    // Warp the small repeating canopy fields by broad stands of trees.
    p += float2(o.big - 0.5, o.macro - 0.5) * 146.0;
    o.mid = ld_n(t, p + 537.0, 480.0);
    o.fine = ld_n(t, p + 71.0, 120.0);
    o.tiny = ld_n(t, p + 13.0, 36.0);
    return o;
}

// the canopy seen from afar: spruce dark and blue-green, birch/oak stands lighter, crowns lit over dark gaps;
// crown (0..1) is returned for the relief and the occlusion
float3 LandCanopy(LandNoise q, out float crown)
{
    float decid = smoothstep(0.45, 0.7, q.mid * 0.65 + q.macro * 0.35);
    crown = smoothstep(0.28, 0.78, q.tiny * 0.46 + q.fine * 0.34 + q.mid * 0.20);
    float3 spruce = float3(0.022, 0.041, 0.032);
    float3 leafy = float3(0.048, 0.072, 0.035);
    float3 c = lerp(spruce, leafy, decid) * lerp(0.72, 1.13, crown);
    return c * lerp(0.82, 1.12, q.big);
}

// open ground from afar: olive heath meadows with dry patches, dark juniper scrub and copses of trees
float3 LandMeadow(LandNoise q, float3 canopy, out float copse)
{
    float3 c = lerp(float3(0.075, 0.088, 0.038), float3(0.14, 0.13, 0.068), q.macro * 0.45 + q.fine * 0.55);
    c = lerp(c, float3(0.055, 0.075, 0.03), smoothstep(0.55, 0.75, q.mid) * 0.6);
    float scrub = smoothstep(0.64, 0.8, q.tiny * 0.6 + q.fine * 0.4);
    c = lerp(c, float3(0.032, 0.046, 0.024), scrub * 0.75);
    copse = smoothstep(0.68, 0.8, q.fine * 0.55 + q.mid * 0.45);
    return lerp(c, canopy, copse * 0.9);
}

// moorland: olive heather with rust and brown patches
float3 LandHeath(LandNoise q)
{
    float3 c = lerp(float3(0.085, 0.07, 0.036), float3(0.12, 0.1, 0.052), q.fine);
    c = lerp(c, float3(0.06, 0.07, 0.032), smoothstep(0.4, 0.7, q.mid * 0.7 + q.tiny * 0.3) * 0.7);
    c = lerp(c, float3(0.13, 0.075, 0.04), smoothstep(0.7, 0.85, q.tiny * 0.5 + q.macro * 0.5) * 0.6);
    return c * lerp(0.85, 1.1, q.big);
}

// gully streaks down the fall line: the noise read on the two upright planes, stretched downwards, blended by facing
float LandStreak(UnityTexture2D t, float3 p, float3 n, float across, float down)
{
    float2 w = abs(n.xz) / max(abs(n.x) + abs(n.z), 1e-3);
    float a = ld_n(t, float2(p.z, p.y * across / down) + 37.0, across);
    float b = ld_n(t, float2(p.x, p.y * across / down) + 61.0, across);
    return a * w.x + b * w.y;
}

// cool grey rock: gullies dark, ribs between them light, layered beds, lichen, heath and grass on the ledges
float3 LandStone(UnityTexture2D t, LandNoise q, float3 p, float3 n, float3 heath, out float gully, out float ledge)
{
    float slope = 1.0 - n.y;
    float streak = LandStreak(t, p, n, 220.0, 1400.0) * 0.6 + LandStreak(t, p, n, 60.0, 420.0) * 0.4;
    gully = smoothstep(0.5, 0.72, streak) * smoothstep(0.12, 0.35, slope);
    float rib = smoothstep(0.42, 0.25, streak);
    float strata = p.y * .23 + dot(p.xz,float2(.025,-.014)) + q.mid*6.0 + q.fine*2.7;
    float beds = smoothstep(-.86,.66,sin(strata) + .36*sin(strata*2.74+q.tiny*3.1));
    float3 c = lerp(float3(0.12, 0.125, 0.13), float3(0.24, 0.24, 0.235), q.macro * 0.4 + q.fine * 0.6);
    c *= lerp(0.76, 1.12, beds) * (1.0 - 0.57 * gully) * (1.0 + 0.18 * rib);
    c = lerp(c, c * float3(1.05, 1.08, 0.9), smoothstep(0.55, 0.8, q.tiny) * 0.5);
    ledge = smoothstep(0.4, 0.22, slope + (q.fine - 0.5) * 0.25) * smoothstep(0.38, 0.62, q.mid * 0.5 + q.tiny * 0.5);
    return lerp(c, heath * 0.9, ledge * 0.85);
}

// how well a pattern of cells this many metres across is resolved at fw metres per pixel (0 below ~3 pixels)
float LandResolved(float cell, float fw)
{
    return saturate((cell / fw - 3.0) / 4.0);
}

float3 LandSnow(LandNoise q, float3 n, float streak)
{
    float3 c = lerp(float3(0.7, 0.73, 0.78), float3(0.86, 0.88, 0.9), q.fine);
    return c * (1.0 - 0.12 * smoothstep(0.5, 0.8, streak));
}

void FSTerrainFrag_float(float3 posWS, float3 normalWS, float4 uv0, float4 uv1, float4 colour,
    UnityTexture2DArray groundAlb, UnityTexture2DArray groundNrm, UnityTexture2D tr_noise, UnityTexture2D caustics,
    float _Tile, float _Bump, float _SnowLine, float _RockLine, float4 _DarkGrassTint, float4 _ShoreMix, float4 _Plaza,
    out float3 baseColour, out float3 normal, out float smoothness, out float occlusion, out float3 emission)
{
    float3 wpos = posWS;
    emission = 0;
    float3 n = normalize(normalWS);
    float macro = FSSample(tr_noise, wpos.xz * 0.013).r;
    float mid = FSSample(tr_noise, wpos.xz * 0.09 + float2(0.37, 0.11)).r;
    float fine = FSSample(tr_noise, wpos.xz * 0.43 + float2(0.71, 0.29)).r;
    float slope = 1.0 - n.y;

    float4 g = saturate(float4(uv0.xy, uv1.xy));
    float finer = FSSample(tr_noise, wpos.xz * 1.7 + float2(0.13, 0.57)).r;
    float wander = fine * 0.55 + finer * 0.45 - 0.5;
    g += float4(wander, mid - 0.5 + (finer - 0.5) * 0.5, wander, wander) * g * (1.0 - g) * 4.5;
    g = saturate(g);
    // Broken outcrops on eroded slopes. Keep paths, sand and the waterline clear.
    float exposure = smoothstep(1.6,6.0,wpos.y) * (1.0-saturate(g.x+g.y+g.w));
    float face = slope + (mid-.5)*.24 + (fine-.5)*.11;
    float rock = max(smoothstep(0.30-.13*exposure, 0.50-.11*exposure, face),
        smoothstep(_RockLine, _RockLine + 5.5, wpos.y + (mid - 0.5) * 8.0) * smoothstep(0.35, 0.65, fine * 0.7 + mid * 0.5));
    float snow = smoothstep(_SnowLine - 1.0, _SnowLine + 5.0, wpos.y + (mid - 0.5) * 6.0) * (1.0 - smoothstep(0.3, 0.5, slope + (fine - 0.5) * 0.2));
    float w[7];
    w[0] = max(1.0 - g.x - g.y - g.z - g.w, 0.0);
    w[1] = g.z;
    w[2] = g.x;
    w[3] = g.y;
    w[4] = g.w;
    float2 shore = g.x * _ShoreMix.xy * lerp(0.68, 1.0, mid);
    w[2] -= shore.x + shore.y;
    w[4] += shore.x;
    w[1] += shore.y;
    [unroll] for (int a = 0; a < 5; a++) w[a] *= (1.0 - rock) * (1.0 - snow);
    w[5] = rock * (1.0 - snow);
    w[6] = snow;

    float2 uvA = wpos.xz / _Tile;
    float2 dAx = ddx(uvA), dAy = ddy(uvA);
    Hex hx = MakeHex(uvA);
    float3 hw[7];       // each layer's corner weights after its own height blend
    float3 tw = pow(abs(n), 4.0);
    tw /= (tw.x + tw.y + tw.z);
    float2 uvX = wpos.zy / _Tile, uvZ = wpos.xy / _Tile;
    float2 dXx = ddx(uvX), dXy = ddy(uvX), dZx = ddx(uvZ), dZy = ddy(uvZ);

    float4 alb[7];
    float s[7];
    float top = -1.0;
    // every element set before any is read (dx11 refused the partly initialised array)
    [unroll] for (int z = 0; z < 7; z++) { alb[z] = 0; s[z] = -1.0; hw[z] = float3(1, 0, 0); }
    [unroll] for (int i = 0; i < 7; i++)
    {
        if (w[i] < 0.002) continue;
        float L = i;
        if (i == 5)
        {
            if (tw.y > 0.01) alb[i] += SampleA(groundAlb, uvA, L, dAx, dAy) * tw.y;
            if (tw.x > 0.01) alb[i] += SampleA(groundAlb, uvX, L, dXx, dXy) * tw.x;
            if (tw.z > 0.01) alb[i] += SampleA(groundAlb, uvZ, L, dZx, dZy) * tw.z;
        }
        else
        {
            // the three corners' readings, blended by weight and the ground's own height (the higher stone or
            // tuft wins at the seam, so no soft cross-fade shows the grid)
            float4 c0 = SampleA(groundAlb, hx.uv[0], L, tr_rot(hx.dx, hx.cs[0]), tr_rot(hx.dy, hx.cs[0]));
            float4 c1 = SampleA(groundAlb, hx.uv[1], L, tr_rot(hx.dx, hx.cs[1]), tr_rot(hx.dy, hx.cs[1]));
            float4 c2 = SampleA(groundAlb, hx.uv[2], L, tr_rot(hx.dx, hx.cs[2]), tr_rot(hx.dy, hx.cs[2]));
            float3 e = hx.w + float3(c0.a, c1.a, c2.a) * 0.6;
            float3 q = max(e - max(e.x, max(e.y, e.z)) + 0.35, 0.0);
            q /= (q.x + q.y + q.z);
            hw[i] = q;
            alb[i] = c0 * q.x + c1 * q.y + c2 * q.z;
        }
        s[i] = w[i] + alb[i].a * 0.45;
        top = max(top, s[i]);
    }

    float3 base = 0;
    float3 tilt = 0;
    float rough = 0, total = 0, hgt = 0;
    float3 grassTint = lerp(_LayerTint[0].rgb, _DarkGrassTint.rgb, smoothstep(2.0, 8.0, wpos.y));
    [unroll] for (int j = 0; j < 7; j++)
    {
        // Wet gravel, sand and silt share a wider blend than the dry terrain layers.
        float mixWidth = lerp(0.32, 0.16, smoothstep(0.3, 1.2, abs(wpos.y)));
        float b = max(s[j] - top + mixWidth, 0.0);
        if (b <= 0.0) continue;
        float L = j;
        float4 nm = 0;
        float3 t3 = 0;
        if (j == 5)
        {
            if (tw.y > 0.01) { float4 q = SampleN(groundNrm, uvA, L, dAx, dAy); t3 += float3(q.r * 2 - 1, 0, q.g * 2 - 1) * tw.y; }
            if (tw.x > 0.01) { float4 q = SampleN(groundNrm, uvX, L, dXx, dXy); t3 += float3(0, q.g * 2 - 1, q.r * 2 - 1) * tw.x; }
            if (tw.z > 0.01) { float4 q = SampleN(groundNrm, uvZ, L, dZx, dZy); t3 += float3(q.r * 2 - 1, q.g * 2 - 1, 0) * tw.z; }
        }
        else
        {
            // each corner's tilt turned back from its reading's turn into the world
            float2 tsum = 0;
            [unroll] for (int k = 0; k < 3; k++)
            {
                float wk = hw[j][k];
                if (wk < 0.002) continue;
                float4 q = SampleN(groundNrm, hx.uv[k], L, tr_rot(hx.dx, hx.cs[k]), tr_rot(hx.dy, hx.cs[k]));
                tsum += tr_rot(q.rg * 2.0 - 1.0, float2(hx.cs[k].x, -hx.cs[k].y)) * wk;
            }
            t3 = float3(tsum.x, 0, tsum.y);
        }
        float3 tint = j == 0 ? grassTint : _LayerTint[j].rgb;
        // the lake bed's pebbles also make the shore's gravel (_ShoreMix): above the waterline they keep the
        // photograph's own colours, not the dark underwater bed tint (dry shores and paths read as flat asphalt)
        if (j == 4) tint = lerp(tint, float3(1.05, 1.03, 1.0), smoothstep(0.12, 0.7, wpos.y));
        float3 layerCol = alb[j].rgb;
        if (j == 5) layerCol = lerp(FSLum(layerCol).xxx, layerCol, 0.55) * float3(0.92, 0.97, 1.04);
        base += layerCol * tint * b;
        hgt += alb[j].a * b;
        tilt += t3 * b;
        rough += _LayerRough[j] * b;
        total += b;
    }
    total = max(total, 1e-4);
    base /= total;
    tilt /= total;
    rough /= total;
    hgt /= total;
    base *= lerp(0.88, 1.03, smoothstep(0.1, 0.75, hgt));
    // the photographs' hollows (their height in alpha) hold less of the sky's light
    float occl = lerp(0.62, 1.0, smoothstep(0.06, 0.6, hgt));
    float dist = distance(wpos, _WorldSpaceCameraPos);

    float green = saturate(w[0] + w[1]);
    base *= lerp(0.86, 1.1, macro);
    base *= lerp(1.0, lerp(float3(1.06, 1.03, 0.86), float3(0.9, 1.0, 0.95), mid), green);
    float dry = smoothstep(0.52, 0.78, macro * 0.6 + fine * 0.25 + finer * 0.15) * w[0];
    float lush = smoothstep(0.55, 0.8, (1.0 - macro) * 0.55 + mid * 0.45) * w[0];
    base = lerp(base, base * float3(1.18, 1.02, 0.66), dry * 0.55);
    base = lerp(base, base * float3(0.78, 0.9, 0.74), lush * 0.5);
    float luma = dot(base, float3(0.299, 0.587, 0.114));
    base = lerp(base, luma, 0.22 * green);
    base *= lerp(1.0, float3(1.02, 0.95, 0.84), w[0]);
    // patches against the photographs' sameness: lusher and drier tufts every few metres, broad swells of colour
    // over tens of metres (a meadow seen across the bank read as one mown lawn)
    float patch = FSSample(tr_noise, wpos.xz * 0.033 + float2(0.83, 0.41)).r;
    float broad = FSSample(tr_noise, wpos.xz * 0.0045 + float2(0.27, 0.66)).r;
    float vary = smoothstep(0.25, 0.75, patch * 0.55 + broad * 0.45);
    float earthy = saturate(w[1] + w[3] + w[2] * 0.6);
    base *= lerp(1.0, lerp(float3(0.6, 0.76, 0.58), float3(1.18, 1.07, 0.78), vary), green * 0.85);
    base *= lerp(1.0, lerp(0.82, 1.12, vary), earthy * 0.6);
    float fwN = max(length(fwidth(wpos)), 1e-3);
    float undulate = (broad * 0.8 + patch * 0.2 * LandResolved(3.8, fwN)) * (1.0 - w[5]);
    // rock: moss on the faces turned up, dark runnels down the steep ones
    float runnel = LandStreak(tr_noise, wpos, n, 7.0, 45.0);
    base *= lerp(1.0, 1.0 - 0.35 * smoothstep(0.55, 0.75, runnel), w[5] * smoothstep(0.25, 0.5, slope));
    float bank = exposure * smoothstep(.045,.28,slope) * green;
    float channel = smoothstep(.48,.75,runnel + .18*(fine-.5));
    base *= lerp(1.0,lerp(float3(1.04,.93,.81),float3(.56,.68,.49),channel),bank);
    occl *= 1.0 - .18 * channel * bank;
    float moss = w[5] * smoothstep(0.72, 0.92, n.y + (mid - 0.5) * 0.3) * smoothstep(0.4, 0.65, patch * 0.5 + fine * 0.5);
    base = lerp(base, float3(0.05, 0.075, 0.022) * lerp(0.7, 1.2, finer), moss * 0.8);
    rough = lerp(rough, 0.9, moss);
    float cobble = smoothstep(0.3, 0.7, colour.a + (fine - 0.5) * 0.35) * (1.0 - rock) * (1.0 - snow);
    if (cobble > 0.002)
        Cobbles(tr_noise, _Plaza, wpos.xz, cobble, mid, fine, base, tilt, rough);

    float height = wpos.y;
    // the damp bank: sand, soil and litter soak darker than stone; glossiest just above the water
    float porous = saturate(w[2] + w[3] + w[1] + w[0] * 0.8);
    float wet = 1.0 - smoothstep(-0.02, 0.55 + mid * 0.35, height + (fine - 0.5) * 0.16);
    wet *= wet * (3.0 - 2.0 * wet);
    base *= lerp(1.0, lerp(0.62, 0.45, porous), wet);
    base = lerp(base, base * 0.3, saturate(-height / 7.0));
    float wetAbove = wet * smoothstep(-0.15, 0.05, height);
    rough = lerp(rough, lerp(0.42, 0.14, wet), wetAbove);
    occl = lerp(occl, 1.0, wetAbove * 0.5);
    float film = 0.0;
    if (abs(height) < 1.2)
    {
        float swell = water_height(wpos.xz);
        float above = height - swell;
        film = (1.0 - smoothstep(0.0, 0.08 + _WaterAmp * 0.6, above)) * smoothstep(-0.04, 0.0, above);
    }
    base *= 1.0 - 0.12 * film;
    rough = lerp(rough, 0.12, film);
    float driftAt = 0.16 + 0.05 * sin(wpos.x * 0.7 + mid * 6.0);
    // the drift line: a broken band of dark wrack (reed stalks, leaves, twigs) where the swell leaves it
    float debris = FSSample(tr_noise, wpos.xz * 2.9 + float2(0.21, 0.77)).r;
    float drift = smoothstep(0.075, 0.015, abs(height - driftAt)) * smoothstep(0.35, 0.55, finer) * saturate(w[2] + w[4] + w[3] + 0.6 * (w[0] + w[1]));
    drift *= smoothstep(0.25, 0.5, debris);
    base = lerp(base, float3(0.045, 0.036, 0.026) * lerp(0.7, 1.4, debris), saturate(drift) * 0.85);
    rough = lerp(rough, 0.8, saturate(drift) * 0.7);
    float rainWet = _Wetness * step(0.0, height) * (1.0 - snow);
    base *= 1.0 - lerp(0.16, 0.36, porous) * rainWet;
    rough = lerp(rough, max(rough * 0.5, 0.22), rainWet);
    // puddles: the rain gathers in the hollows of flat paths, sand, cobbles and the forest floor
    float level = smoothstep(0.07, 0.02, slope);
    float hollow = smoothstep(0.6, 0.78, (1.0 - hgt) * 0.45 + (1.0 - patch) * 0.35 + (1.0 - mid) * 0.2);
    float puddle = smoothstep(0.35, 0.8, _Wetness) * level * hollow * saturate(w[3] + w[1] * 0.6 + w[2] * 0.4 + cobble * 0.7) * step(0.08, height);
    base *= lerp(1.0, 0.55, puddle);
    rough = lerp(rough, 0.04, puddle);
    tilt *= 1.0 - puddle;
    undulate *= 1.0 - puddle;
    occl = lerp(occl, 1.0, puddle);

    float3 pn = normalize(n + tilt * _Bump);

    emission = water_caustics(wpos, n, base, caustics);

    // far away (90-280 m): the Godot game's distant ground, as FS/Backdrop paints the land beyond the map: the forest
    // floor becomes a dark mottled canopy (it fills the gaps between far trees), meadows olive heath, rock cool grey
    // with gullies and heath patches below the rock line
    float faraway = smoothstep(90.0, 280.0, dist);
    float farH = 0.0;
    if (faraway > 0.0)
    {
        LandNoise q = MakeLandNoise(tr_noise, wpos.xz);
        float crown, copse, gully, ledge;
        float3 canopy = LandCanopy(q, crown);
        float3 meadowC = LandMeadow(q, canopy, copse);
        float3 heathC = LandHeath(q);
        float3 stoneC = LandStone(tr_noise, q, wpos, n, heathC, gully, ledge);
        float scrub = smoothstep(0.5, 0.72, macro * 0.6 + fine * 0.4) * (1.0 - smoothstep(_RockLine + 4.0, _RockLine + 22.0, wpos.y));
        stoneC = lerp(stoneC, heathC * 0.85, scrub * 0.7);
        base = lerp(base, canopy, w[1] * faraway * 0.9);
        base = lerp(base, meadowC, w[0] * faraway * 0.75);
        base = lerp(base, stoneC, w[5] * faraway * 0.8);
        rough = lerp(rough, 0.95, faraway * (w[0] + w[1]));
        occl = lerp(occl, lerp(0.6, 1.0, crown), w[1] * faraway);
        float fwF = max(length(fwidth(wpos)), 1e-3);
        farH = (crown * 0.85 * (w[1] + copse * w[0]) * LandResolved(4.5, fwF) - gully * 2.5 * w[5] * LandResolved(27.0, fwF)) * faraway;
    }
    // the ground's own swells (and the far crowns and gullies) in the lighting, through the screen-space slope
    pn = tk_bump(pn, wpos, (undulate * (1.0 - cobble) + farH) * (1.0 - snow * 0.5));

    normal = pn;
    baseColour = base;
    smoothness = 1.0 - rough;
    occlusion = occl;
}

// ---- FS/Backdrop: the land beyond the map (Backdrop.cs: vertex colour, uv0 = forest, rock, snow, heath shares,
// uv1.x = open water; the rest is meadow). HDRP's fog does the haze.
void FSLandFrag_float(float3 posWS, float3 normalWS, float4 colour, float4 uv0, float4 uv1, UnityTexture2D grain,
    UnityTexture2D noise, UnityTexture2DArray groundAlb, UnityTexture2DArray groundNrm, float hasPhotos,
    out float3 baseColour, out float3 normal, out float smoothness, out float occlusion)
{
    float3 p = posWS;
    float3 n = normalize(normalWS);
    float slope = 1.0 - n.y;
    float4 k = saturate(uv0);
    float water = saturate(uv1.x);
    float shares = k.x + k.y + k.z + k.w + water;
    if (shares > 1.0) { k /= shares; water /= shares; }
    float meadow = saturate(1.0 - k.x - k.y - k.z - k.w - water);
    // an old mesh without the shares: all from the vertex colour as before
    bool old = dot(uv0, uv0) + uv1.x < 1e-6 && FSLum(colour.rgb) > 0.02;

    LandNoise q = MakeLandNoise(noise, p.xz);
    float crown, copse, gully, ledge;
    float3 canopy = LandCanopy(q, crown);
    float3 meadowC = LandMeadow(q, canopy, copse);
    float3 heathC = LandHeath(q);
    float3 stoneC = LandStone(noise, q, p, n, heathC, gully, ledge);
    float relief = 0.0;
    if (hasPhotos > 0.5 && k.y > 0.01)
    {
        // the photographed rock's grain at ~24 m (triplanar), against its own mean so only the pattern shows
        float3 tw = pow(abs(n), 4.0);
        tw /= tw.x + tw.y + tw.z;
        float L = 5.0;
        float3 rx = SAMPLE_TEXTURE2D_ARRAY(groundAlb.tex, groundAlb.samplerstate, p.zy / 24.0, L).rgb;
        float3 ry = SAMPLE_TEXTURE2D_ARRAY(groundAlb.tex, groundAlb.samplerstate, p.xz / 24.0, L).rgb;
        float3 rz = SAMPLE_TEXTURE2D_ARRAY(groundAlb.tex, groundAlb.samplerstate, p.xy / 24.0, L).rgb;
        float g = FSLum(rx) * tw.x + FSLum(ry) * tw.y + FSLum(rz) * tw.z;
        float mean = FSLum(SAMPLE_TEXTURE2D_ARRAY_LOD(groundAlb.tex, groundAlb.samplerstate, float2(0.5, 0.5), L, 12).rgb);
        float detail = clamp(g / max(mean, 0.02), 0.45, 1.7);
        stoneC *= lerp(1.0, detail, 0.65);
    }
    float streak = LandStreak(noise, p, n, 220.0, 1400.0);
    float3 snowC = LandSnow(q, n, streak);
    // snow slides off the steep and the ribs: rock shows through
    float snowLie = k.z * (1.0 - smoothstep(0.5, 0.8, slope + (streak - 0.5) * 0.4));
    float rockAll = k.y + (k.z - snowLie);
    float3 waterC = float3(0.012, 0.02, 0.024);

    // Exposed ribs along steep wooded slopes, broken up by gullies and ledges.
    float ribs = smoothstep(0.12, 0.43, slope + (q.mid - 0.5)*0.18 + (streak - 0.5)*0.14);
    float exposed = ribs * (k.x + k.w + meadow);
    k.x *= 1.0 - ribs;
    k.w *= 1.0 - ribs;
    meadow *= 1.0 - ribs;
    rockAll += exposed;
    float3 c = canopy * k.x + stoneC * rockAll + snowC * snowLie + heathC * k.w + meadowC * meadow + waterC * water;
    if (old)
        c = colour.rgb * lerp(0.8, 1.2, q.fine);
    baseColour = c;

    // relief only from patterns several pixels across (the screen-space slope of sub-pixel noise drew blocks)
    float fw = max(length(fwidth(p)), 1e-3);
    float h = crown * 0.9 * (k.x + copse * meadow) * LandResolved(4.5, fw)
        - gully * 4.0 * rockAll * LandResolved(27.0, fw)
        + (q.fine - 0.5) * 1.2 * (meadow + k.w) * LandResolved(15.0, fw);
    normal = tk_bump(n, p, h * (1.0 - water));
    float rough = 0.95 * (k.x + meadow + k.w) + 0.78 * rockAll + 0.55 * snowLie + 0.08 * water;
    rough = lerp(rough, max(rough * 0.6, 0.25), _Wetness * (1.0 - water) * 0.6);
    smoothness = 1.0 - rough;
    occlusion = lerp(1.0, lerp(0.55, 1.0, crown), k.x) * lerp(1.0, 0.7, gully * rockAll);
}
#endif
