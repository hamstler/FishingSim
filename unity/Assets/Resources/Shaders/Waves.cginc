// The lake's wind waves (Game/Waves.cs computes them and mirrors this file exactly: the float and the boat ride these):
// 16 Gerstner components of a fetch-limited JONSWAP spectrum, in pairs crossing either side of the wind. 0..7 move the
// water mesh, 8..15 only shape the light (and drift in cat's paws: patches of stronger and weaker wind). Each point reads the wave map (_WaveMap: R depth / max depth, G fetch / FetchRange): a wave grows only
// where its fetch is long enough (calm under the lee shore), and in the shallows it feels the bottom, swells a little and
// fades out, so no crest runs through the beach. Also the dynamic ripples (Game/WaterRipples: rings of the float, the
// lure, rises and fish, the boat's wake and oars) read from a wave-equation texture round the camera.
#ifndef FS_WAVES_INCLUDED
#define FS_WAVES_INCLUDED

float _WaterTime;
float _WaterAmp;
float2 _WaterDir;
float _WaterChop;

#define WAVES 16
#define VERTEX_WAVES 8

float4 _WaveK[WAVES];      // direction xy, wavenumber, phase (with -omega t, wrapped)
float4 _WaveA[WAVES];      // amplitude, horizontal swing, 1 / the fetch it needs, -
sampler2D _WaveMap;
float4 _WaveMapRect;       // x0, z0, width, length
float4 _WaveMapParams;     // max depth, fetch range

sampler2D _RippleTex;      // R height (m), G previous, BA slope
float4 _RippleRect;        // x0, z0, size, on

// depth (m) and fetch (m) at a point
float2 wave_site(float2 p)
{
    float2 uv = (p - _WaveMapRect.xy) / max(_WaveMapRect.zw, 1e-3);
    float2 t = tex2Dlod(_WaveMap, float4(uv, 0, 0)).rg;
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
        float sc = wave_scale(i, site) * (1.0 - smoothstep(0.8, 1.8, K.z * footprint)) * (i >= VERTEX_WAVES ? paws : lerp(1.0, paws, 0.45));
        float sn, cs;
        sincos(K.z * dot(K.xy, p) + K.w, sn, cs);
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
    return tex2Dlod(_RippleTex, float4(uv, 0, 2)).r * w;
}

// the ripples' slope (dh/dx, dh/dz) for the normal
float2 ripple_slope(float2 p)
{
    float2 uv;
    float w = ripple_weight(p, uv);
    return tex2D(_RippleTex, saturate(uv)).ba * w;
}

#endif
