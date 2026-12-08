// The caustics on the lake bed (stage 3, water; used by FSTerrain.hlsl): the waves focus the sun into a moving web on
// the bed. The web is made at the surface and falls along the (refracted) sun, so it slides over a slope as the depth
// changes; it sharpens in calm water, blurs and fades with depth, and only shows in sunshine (gone under a grey sky);
// a slight colour split at its edges. Returned as emission (already undone from the exposure, like the old term).
#ifndef FS_CAUSTICS_HLSL
#define FS_CAUSTICS_HLSL

#include "FSCommon.hlsl"
#include "FSWaves.hlsl"

float4 _FSSunLight;     // DayCycle: the sun's colour x strength (tints the web)

float water_web(UnityTexture2D caustics, float2 a, float2 b, float power)
{
    // the texture holds soft bands round the cell borders; the brighter of the two webs shows as a line, where both
    // meet the light gathers, and the power draws the bands into lines
    float c1 = FSSample(caustics, a).r, c2 = FSSample(caustics, b).r;
    return pow(saturate(max(c1, c2) * 0.75 + min(c1, c2) * 0.5), power);
}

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
    // calm water draws thin bright lines, a chop blurs them
    float calm = 1.0 - saturate(_WaterAmp * 6.0 - height * 0.1);
    float power = lerp(2.0, 3.5, calm);
    float cr = water_web(caustics, m1 + spread, m2 + spread, power);
    float cg = water_web(caustics, m1, m2, power);
    float cb = water_web(caustics, m1 - spread, m2 - spread, power);
    float sun = saturate(_Daylight * 1.6 - 0.6) * saturate(dot(n, L) * 1.5 + 0.2) * smoothstep(-0.03, 0.12, L.y);
    float fade = exp(height * 0.45) * smoothstep(-0.02, -0.12, height);
    float3 tint = _FSSunLight.rgb / max(dot(_FSSunLight.rgb, float3(0.3, 0.6, 0.1)), 0.35);
    return float3(cr, cg, cb) * float3(0.95, 1.0, 0.92) * tint * fade * sun * 1.8 * base * GetInverseCurrentExposureMultiplier();
}

#endif
