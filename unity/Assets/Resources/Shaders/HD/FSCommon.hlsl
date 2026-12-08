// Helpers shared by the game's HDRP shaders (Resources/Shaders/HD). Shader Graph passes world positions as absolute
// world space (the "posWS" input), so the maths here is the Built-in shaders' maths unchanged; "posRWS" is the
// camera-relative position (for screen derivatives of tiny relief: absolute metres lose the sub-millimetre steps).
#ifndef FS_COMMON_HLSL
#define FS_COMMON_HLSL

// the per-instance tint of Graphics.DrawMeshInstanced (MaterialPropertyBlock arrays) and of lone renderers (a block
// or the material); not a Shader Graph property, so it can live in an instancing buffer
#ifdef FS_USE_TINT
UNITY_INSTANCING_BUFFER_START(FSInstance)
    UNITY_DEFINE_INSTANCED_PROP(float4, _Tint)
UNITY_INSTANCING_BUFFER_END(FSInstance)
#endif

#ifdef FS_USE_TINT
float4 FSTint()
{
    return UNITY_ACCESS_INSTANCED_PROP(FSInstance, _Tint);
}
#endif

// globals the game sets (Shader.SetGlobal*)
float _FoliageWind, _FoliageTime, _TreeShadowReach, _Daylight;
float4 _SunDirection, _SunTint;
float4 _FSFogColor;        // DayCycle: the haze's colour (the Built-in game read unity_FogColor)

// a world-space offset into object space (vertex stage)
float3 FSWorldToObjectDir(float3 v)
{
    return mul((float3x3)GetWorldToObjectMatrix(), v);
}

float3 FSObjectToWorldDir(float3 v)
{
    return mul((float3x3)GetObjectToWorldMatrix(), v);
}

// absolute world position -> object space (HDRP's matrices are camera-relative)
float3 FSWorldToObjectPos(float3 absWS)
{
    return TransformWorldToObject(GetCameraRelativePositionWS(absWS));
}

float3 FSObjectToWorldPos(float3 posOS)
{
    return GetAbsolutePositionWS(TransformObjectToWorld(posOS));
}

// the object's origin in absolute world space
float3 FSOrigin()
{
    return GetAbsolutePositionWS(GetObjectToWorldMatrix()._m03_m13_m23);
}

float FSObjectScale()
{
    return length(GetObjectToWorldMatrix()._m00_m10_m20);
}

float4 FSSample(UnityTexture2D t, float2 uv)
{
    return SAMPLE_TEXTURE2D(t.tex, t.samplerstate, uv);
}

float4 FSSampleLod(UnityTexture2D t, float2 uv, float lod)
{
    return SAMPLE_TEXTURE2D_LOD(t.tex, t.samplerstate, uv, lod);
}

float3 FSUnpackNormal(float4 packed)
{
    // a DXT5nm / BC5 map keeps x in alpha or red, y in green; a plain RGB map in red and green
    packed.x *= packed.w;
    float3 n;
    n.xy = packed.xy * 2.0 - 1.0;
    n.z = sqrt(saturate(1.0 - dot(n.xy, n.xy)));
    return n;
}

float FSLum(float3 c)
{
    return dot(c, float3(0.3, 0.59, 0.11));
}

// FS/Lit's world grain: triplanar by the normal plus a broad second reading, 1 when strength is 0
float FSGrain(UnityTexture2D grainTex, float3 posWS, float3 normalWS, float scale, float strength)
{
    float3 n = abs(normalWS);
    n /= (n.x + n.y + n.z);
    float3 p = posWS * scale;
    float g = FSSample(grainTex, p.xz).r * n.y + FSSample(grainTex, p.xy).r * n.z + FSSample(grainTex, p.zy).r * n.x;
    float g2 = FSSample(grainTex, p.xz * 0.13 + 0.37).r;
    return lerp(1.0, (0.55 + g * 0.9) * (0.8 + g2 * 0.4), strength);
}

// ---- TackleCommon: noise and the surface-gradient bump ----------------------------------------------------------------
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

// Mikkelsen's surface gradient: the normal n bent by the screen-space slope of the height h (in metres); wp is best
// the camera-relative position
float3 tk_bump(float3 n, float3 wp, float h)
{
    float3 dpdx = ddx(wp), dpdy = ddy(wp);
    float dhdx = ddx(h), dhdy = ddy(h);
    float3 r1 = cross(dpdy, n), r2 = cross(n, dpdx);
    float det = dot(dpdx, r1);
    float3 grad = sign(det) * (dhdx * r1 + dhdy * r2);
    float3 b = abs(det) * n - grad;
    return dot(b, b) > 1e-30 ? normalize(b) : n;
}

// 2D value noise of the Weathered and Flame shaders
float fs_hash2(float2 p) { p = frac(p * float2(123.34, 456.21)); p += dot(p, p + 45.32); return frac(p.x * p.y); }
float fs_noise2(float2 p)
{
    float2 i = floor(p), f = frac(p);
    f = f * f * (3.0 - 2.0 * f);
    return lerp(lerp(fs_hash2(i), fs_hash2(i + float2(1, 0)), f.x), lerp(fs_hash2(i + float2(0, 1)), fs_hash2(i + float2(1, 1)), f.x), f.y);
}
float fs_fbm2(float2 p) { return fs_noise2(p) * 0.55 + fs_noise2(p * 2.13 + 7.1) * 0.3 + fs_noise2(p * 4.37 + 3.3) * 0.15; }

#endif
