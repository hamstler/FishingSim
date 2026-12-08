// HDRP copy of BuiltinShaders/Waves.cginc (the Built-in RippleSim still includes Resources/Shaders/Waves.cginc): keep the two alike.
// The lake's wind waves (Game/Waves.cs computes them and mirrors this file exactly: the float and the boat ride these):
// 16 Gerstner components of a fetch-limited JONSWAP spectrum, in pairs crossing either side of the wind. 0..7 move the
// water mesh, 8..15 only shape the light (and drift in cat's paws: patches of stronger and weaker wind). Each point reads the wave map (_WaveMap: R depth / max depth, G fetch / FetchRange): a wave grows only
// where its fetch is long enough (calm under the lee shore), and in the shallows it feels the bottom, swells a little and
// fades out, so no crest runs through the beach. Also the dynamic ripples (Game/WaterRipples: rings of the float, the
// lure, rises and fish, the boat's wake and oars) read from a wave-equation texture round the camera.
#ifndef FS_WAVES_HLSL
#define FS_WAVES_HLSL

float _WaterTime;
float _WaterAmp;
float2 _WaterDir;
float _WaterChop;

#define WAVES 16
#define VERTEX_WAVES 8

float4 _WaveK[WAVES];      // direction xy, wavenumber, phase (with -omega t, wrapped)
float4 _WaveA[WAVES];      // amplitude, horizontal swing, 1 / the fetch it needs, -
TEXTURE2D(_WaveMap); SAMPLER(sampler_WaveMap);
float4 _WaveMapRect;       // x0, z0, width, length
float4 _WaveMapParams;     // max depth, fetch range

TEXTURE2D(_RippleTex); SAMPLER(sampler_RippleTex);      // R height (m), G previous, BA slope
float4 _RippleRect;        // x0, z0, size, on

// depth (m) and fetch (m) at a point
float2 wave_site(float2 p)
{
    float2 uv = (p - _WaveMapRect.xy) / max(_WaveMapRect.zw, 1e-3);
    float2 t = SAMPLE_TEXTURE2D_LOD(_WaveMap, sampler_WaveMap, uv, 0).rg;
    return t * _WaveMapParams.xy;
}

float wave_scale(int i, float2 site)
{
    float grown = sqrt(saturate(max(site.y, 6.0) * _WaveA[i].z));
    float s = saturate(_WaveK[i].z * site.x * 1.25);
    float bottom = s * s * (3.0 - 2.0 * s) * (1.0 + 0.9 * s * (1.0 - s));
    return grown * max(bottom, 0.08);
}

float3 gerstner(float2 p, int first, int last)
{
    float2 site = wave_site(p);
    float3 d = 0;
    [unroll] for (int i = 0; i < WAVES; i++)
    {
        if (i < first || i >= last) continue;
        float4 K = _WaveK[i];
        float s = wave_scale(i, site);
        float sn, cs;
        sincos(K.z * dot(K.xy, p) + K.w, sn, cs);
        d.xz += K.xy * (_WaveA[i].y * s * cs);
        d.y += _WaveA[i].x * s * sn;
    }
    return d;
}

// cat's paws: slow patches of stronger and weaker wind drifting downwind over the water, 0..1 (a calm lake is glassy in
// places and ruffled in others; a strong wind roughens it all)
float wind_gust(float2 p)
{
    float2 w = normalize(_WaterDir + float2(1e-5, 0));
    float2 q = p - w * (_WaterTime * 2.2);
    float g = sin(dot(q, float2(0.061, 0.037))) + sin(dot(q, float2(-0.029, 0.083)) + 1.7)
        + 0.6 * sin(dot(q, float2(0.13, -0.055)) + 4.1) + 0.4 * sin(dot(q, float2(-0.21, -0.17)) + 2.3)
        + 0.5 * sin(dot(q, float2(0.37, 0.23)) + 0.6) + 0.35 * sin(dot(q, float2(-0.31, 0.44)) + 5.2);
    return saturate(0.5 + 0.17 * g);
}

// short crests: each wave's phase is bent along its own crest line (a sine across the wave's direction, a few
// wavelengths long, its own offset and slant), so a crest runs two or three wavelengths and then breaks or shifts, and
// no two waves keep step: sixteen straight sines otherwise beat into a regular lattice of long bands near the camera
// (a shared warp only bent them all alike into arcs). Light only: the heights stay as Waves.cs computes them.
float crest_bend(int i, float4 K, float2 p)
{
    float fi = (float)i;
    float2 along = float2(-K.y, K.x);
    float slant = 0.35 * sin(fi * 3.7);
    float2 d = normalize(along + K.xy * slant) * (K.z * (0.34 + 0.05 * sin(fi * 5.3)));
    float2 d2 = normalize(along - K.xy * (0.5 * slant + 0.2)) * (K.z * (0.19 + 0.03 * cos(fi * 2.1)));
    return 1.6 * sin(dot(p, d) + fi * 2.17) + 0.9 * sin(dot(p, d2) + fi * 4.03);
}

// wave groups: each wave swells and fades in its own patches (0.3..1.5), so the crossing pattern changes from place
// to place instead of repeating
float wave_group(int i, float2 p)
{
    float fi = (float)i;
    float2 d1 = float2(sin(fi * 2.399), cos(fi * 2.399)) * (0.21 + 0.017 * fi);
    float2 d2 = float2(cos(fi * 1.713 + 0.5), sin(fi * 1.713 + 0.5)) * (0.33 + 0.011 * fi);
    float g = sin(dot(p, d1) + fi * 1.91) + 0.7 * sin(dot(p, d2) + fi * 0.77);
    return lerp(0.3, 1.5, saturate(0.5 + 0.3 * g));
}

// (fragment shaders only: waves shorter than about four pixels fade out, they only made moire far off)
float3 gerstner_slope(float2 p, int first, int last)
{
    float2 site = wave_site(p);
    float footprint = max(length(ddx(p)), length(ddy(p)));
    // (the mesh's own waves too, but only in the light: their height stays as Waves.cs computes it for the float)
    float paws = lerp(0.15 + 1.6 * wind_gust(p), 1.0, smoothstep(0.02, 0.07, _WaterAmp));
    float2 s = 0;
    float squeeze = 1.0;
    [unroll] for (int i = 0; i < WAVES; i++)
    {
        if (i < first || i >= last) continue;
        float4 K = _WaveK[i];
        bool light = i >= VERTEX_WAVES;
        float group = wave_group(i, p);
        float sc = wave_scale(i, site) * (1.0 - smoothstep(0.8, 1.8, K.z * footprint)) * (light ? paws : lerp(1.0, paws, 0.45))
            * (light ? group : lerp(1.0, group, 0.5));
        // (the mesh's waves bend half as much in the light: their crests stay near the geometry's)
        float bend = crest_bend(i, K, p) * (light ? 1.0 : 0.5);
        float sn, cs;
        sincos(K.z * dot(K.xy, p) + K.w + bend, sn, cs);
        s += K.xy * (K.z * _WaveA[i].x * sc * cs);
        squeeze -= K.z * _WaveA[i].y * sc * sn;
    }
    return float3(s / max(squeeze, 0.2), squeeze);
}

float water_height(float2 p)
{
    float2 rest = p - gerstner(p, 0, VERTEX_WAVES).xz;
    return gerstner(rest, 0, VERTEX_WAVES).y;
}

// the dynamic ripples: how much of the texture to trust at p (fades to its edge)
float ripple_weight(float2 p, out float2 uv)
{
    uv = (p - _RippleRect.xy) / max(_RippleRect.z, 1.0);
    float2 e = min(uv, 1.0 - uv);
    return _RippleRect.w > 0.5 ? smoothstep(0.0, 0.08, min(e.x, e.y)) : 0.0;
}

// height of the ripples (m), for the vertices (a blurred read: the mesh is coarser than the ripples)
float ripple_height(float2 p)
{
    float2 uv;
    float w = ripple_weight(p, uv);
    if (w <= 0.0) return 0.0;
    return SAMPLE_TEXTURE2D_LOD(_RippleTex, sampler_RippleTex, uv, 2).r * w;
}

// the ripples' slope (dh/dx, dh/dz) for the normal
float2 ripple_slope(float2 p)
{
    float2 uv;
    float w = ripple_weight(p, uv);
    return SAMPLE_TEXTURE2D(_RippleTex, sampler_RippleTex, saturate(uv)).ba * w;
}

#endif
