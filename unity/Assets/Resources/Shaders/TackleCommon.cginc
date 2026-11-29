// Shared by FS/Tackle and FS/TackleTex: noise, the surface-gradient bump (relief from screen derivatives, so no extra
// textures and no tangents needed for the detail) and a clear-coat lobe over the standard metallic lighting.
#ifndef FS_TACKLE_COMMON
#define FS_TACKLE_COMMON

#include "UnityPBSLighting.cginc"

float tk_hash13(float3 p)
{
    p = frac(p * 0.1031);
    p += dot(p, p.zyx + 31.32);
    return frac((p.x + p.y) * p.z);
}

float3 tk_hash33(float3 p)
{
    p = frac(p * float3(0.1031, 0.1030, 0.0973));
    p += dot(p, p.yxz + 33.33);
    return frac((p.xxy + p.yxx) * p.zyx);
}

float tk_noise(float3 p)
{
    float3 i = floor(p), f = frac(p);
    f = f * f * (3.0 - 2.0 * f);
    float a = tk_hash13(i), b = tk_hash13(i + float3(1, 0, 0)), c = tk_hash13(i + float3(0, 1, 0)), d = tk_hash13(i + float3(1, 1, 0));
    float e = tk_hash13(i + float3(0, 0, 1)), g = tk_hash13(i + float3(1, 0, 1)), h = tk_hash13(i + float3(0, 1, 1)), k = tk_hash13(i + float3(1, 1, 1));
    return lerp(lerp(lerp(a, b, f.x), lerp(c, d, f.x), f.y), lerp(lerp(e, g, f.x), lerp(h, k, f.x), f.y), f.z);
}

float tk_fbm(float3 p)
{
    return tk_noise(p) * 0.55 + tk_noise(p * 2.13 + 7.1) * 0.3 + tk_noise(p * 4.37 + 3.3) * 0.15;
}

// Worley: x = distance to the nearest feature point, y = that cell's random value
float2 tk_cells(float3 p)
{
    float3 i = floor(p), f = frac(p);
    float best = 8.0, id = 0.0;
    for (int z = -1; z <= 1; z++)
    for (int y = -1; y <= 1; y++)
    for (int x = -1; x <= 1; x++)
    {
        float3 o = float3(x, y, z);
        float3 r = o + tk_hash33(i + o) - f;
        float d = dot(r, r);
        if (d < best) { best = d; id = tk_hash13(i + o + 17.0); }
    }
    return float2(sqrt(best), id);
}

// Mikkelsen's surface gradient: the normal n bent by the screen-space slope of the height h (in metres)
float3 tk_bump(float3 n, float3 wp, float h)
{
    float3 dpdx = ddx(wp), dpdy = ddy(wp);
    float dhdx = ddx(h), dhdy = ddy(h);
    float3 r1 = cross(dpdy, n), r2 = cross(n, dpdx);
    float det = dot(dpdx, r1);
    float3 grad = sign(det) * (dhdx * r1 + dhdy * r2);
    return normalize(abs(det) * n - grad);
}

struct SurfaceOutputCoat
{
    fixed3 Albedo; fixed3 Normal; half3 Emission; half Metallic; half Smoothness; half Occlusion; fixed Alpha;
    half Coat; half Wrap; float3 CoatNormal; float3 Bumped;   // world normals: the coat's (geometric) and the detailed one
};

SurfaceOutputStandard tk_std(SurfaceOutputCoat s)
{
    SurfaceOutputStandard o;
    o.Albedo = s.Albedo; o.Normal = normalize(s.Bumped); o.Emission = s.Emission; o.Metallic = s.Metallic;
    o.Smoothness = s.Smoothness; o.Occlusion = s.Occlusion; o.Alpha = s.Alpha;
    return o;
}

half4 LightingCoat(SurfaceOutputCoat s, half3 viewDir, UnityGI gi)
{
    half3 L = gi.light.dir;
    s.Normal = normalize(s.Bumped);
    half4 c = LightingStandard(tk_std(s), viewDir, gi);
    half3 cn = normalize(s.CoatNormal);
    if (s.Coat > 0)
    {
        // a lacquer / epoxy film over the colour: a sharp GGX highlight on the smooth geometric normal and the sky's
        // reflection on it (Fresnel 4 %), the light under it dimmed by what the film reflects
        half3 h = normalize(L + viewDir);
        half nh = saturate(dot(cn, h)), nl = saturate(dot(cn, L)), nv = saturate(dot(cn, viewDir));
        half a2 = 0.07 * 0.07;                          // a satin film, not a mirror
        half d = nh * nh * (a2 - 1.0) + 1.0;
        half ggx = a2 / (3.14159 * d * d + 1e-5);
        half fl = 0.04 + 0.96 * pow(1.0 - saturate(dot(h, viewDir)), 5.0);
        half fv = 0.04 + 0.96 * pow(1.0 - nv, 5.0);
        c.rgb *= 1.0 - fv * s.Coat;
        c.rgb += gi.light.color * ggx * fl * nl * s.Coat * 0.3;
        half3 refl = reflect(-viewDir, cn);
        half4 env = UNITY_SAMPLE_TEXCUBE_LOD(unity_SpecCube0, refl, 2.0);
        c.rgb += DecodeHDR(env, unity_SpecCube0_HDR) * fv * s.Coat * s.Occlusion * 0.6;
    }
    if (s.Wrap > 0)
    {
        // light through a thin translucent blank (fibreglass, wood veneer): a soft wrap round the shadow side
        half w = saturate((dot(s.Normal, L) + 0.5) / 1.5);
        c.rgb += s.Albedo * gi.light.color * w * w * s.Wrap * 0.35;
    }
    return c;
}

void LightingCoat_GI(SurfaceOutputCoat s, UnityGIInput data, inout UnityGI gi)
{
    LightingStandard_GI(tk_std(s), data, gi);
}

#endif
