// The caustics on the lake bed (stage 3, water; used by FSTerrain.hlsl): the waves focus the sun into a moving web on
// the bed. The web is made at the surface and falls along the (refracted) sun, so it slides over a slope as the depth
// changes; it sharpens in calm water, blurs and fades with depth, and only shows in sunshine (gone under a grey sky);
// a slight colour split at its edges. Returned as emission (already undone from the exposure, like the old term).
#ifndef FS_CAUSTICS_HLSL
#define FS_CAUSTICS_HLSL

#include "FSCommon.hlsl"
#include "FSWaves.hlsl"

float4 _FSSunLight;     // DayCycle: the sun's colour x strength (tints the web)

float3 water_caustics(float3 wpos, float3 n, float3 base, UnityTexture2D caustics)
{
    float height = wpos.y;
    if (height >= -0.02)
        return 0;
    float3 L = normalize(_SunDirection.xyz + float3(0, 1e-4, 0));
    float3 Lr = normalize(float3(L.x * 0.75, max(L.y, 0.05), L.z * 0.75));
    float2 atSurface = wpos.xz + Lr.xz / max(Lr.y, 0.2) * (-height);
    float2 cuv = atSurface * 0.22;
    float spread = 0.012 * saturate(-height * 0.4);
    float2 m1 = cuv + float2(_WaterTime * 0.03, _WaterTime * 0.02);
    float2 m2 = cuv * 1.3 - float2(_WaterTime * 0.025, _WaterTime * 0.035);
    float sharp = lerp(0.12, 0.3, saturate(_WaterAmp * 10.0 - height * 0.15));
    float cr = smoothstep(0.62 - sharp, 0.78, min(FSSample(caustics, m1 + spread).r, FSSample(caustics, m2 + spread).r));
    float cg = smoothstep(0.62 - sharp, 0.78, min(FSSample(caustics, m1).r, FSSample(caustics, m2).r));
    float cb = smoothstep(0.62 - sharp, 0.78, min(FSSample(caustics, m1 - spread).r, FSSample(caustics, m2 - spread).r));
    float sun = saturate(_Daylight * 1.6 - 0.6) * saturate(dot(n, L) * 1.5 + 0.2) * smoothstep(-0.03, 0.12, L.y);
    float fade = exp(height * 0.45) * smoothstep(-0.02, -0.12, height);
    float3 tint = _FSSunLight.rgb / max(dot(_FSSunLight.rgb, float3(0.3, 0.6, 0.1)), 0.35);
    return float3(cr, cg, cb) * float3(0.95, 1.0, 0.92) * tint * fade * sun * 0.85 * base * GetInverseCurrentExposureMultiplier();
}

#endif
