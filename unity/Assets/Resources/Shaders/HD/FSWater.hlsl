// The lake on HDRP (ported from BuiltinShaders/Water.shader). The same Gerstner waves, chop, wind-ripple maps, raindrop
// rings and dynamic ripples shape the normal; the bottom is seen through the moving surface (HDRP's colour pyramid)
// and coloured by the water it shows through (Beer-Lambert absorption per map), from the opaque depth; foam laps the
// shore and white caps break in a strong wind. HDRP lights it as a lit transparent surface: the sky, the reflection
// probes and screen-space reflections, and the sun's glint come from HDRP (the Built-in shader marched its own
// reflections and read a captured sky); the water's body colour is its base colour, lit by HDRP's sun and sky.
#ifndef FS_WATER_HLSL
#define FS_WATER_HLSL

#include "FSCommon.hlsl"
#include "FSWaves.hlsl"

float4 _FSSunLight;     // DayCycle: the sun's colour x strength in the Built-in game's units (for the glow through waves)

void FSWaterVert_float(float3 posWS, out float3 position)
{
    float3 w = posWS;
    float3 d = gerstner(w.xz, 0, VERTEX_WAVES);
    w += d;
    w.y += ripple_height(w.xz);
    position = FSWorldToObjectPos(w);
}

float2 wa_ripple(UnityTexture2D ripples, float2 uv) { return FSSample(ripples, uv).rg * 2.0 - 1.0; }

float2 wa_rain(float2 p, float rain)
{
    float2 cell = floor(p / 0.6);
    float2 slope = 0;
    [unroll] for (int i = 0; i < 4; i++)
    {
        float2 c = cell + float2(i & 1, i >> 1) - 0.5;
        float rnd = frac(sin(dot(c, float2(12.9898, 78.233))) * 43758.5453);
        float phase = frac(_WaterTime * (0.9 + rnd * 0.6) + rnd * 7.0);
        float2 centre = (c + 0.25 + 0.5 * frac(float2(rnd * 13.1, rnd * 7.7))) * 0.6;
        float2 d = p - centre;
        float r = length(d);
        float ring = phase * 0.32;
        float wave = sin((r - ring) * 60.0) * exp(-abs(r - ring) * 40.0) * (1.0 - phase);
        slope += (r > 0.001 ? d / r : 0) * wave;
    }
    return slope * 0.25 * rain;
}

// the distance from the camera to whatever the opaque scene shows at uv, along that pixel's ray
float wa_scene(float2 uv, float3 rayDir)
{
    float eye = LinearEyeDepth(SampleCameraDepth(uv), _ZBufferParams);
    float3 fwd = -UNITY_MATRIX_V[2].xyz;
    return eye / max(dot(rayDir, fwd), 0.05);
}

void FSWaterFrag_float(float3 posWS, UnityTexture2D depthMap, UnityTexture2D ripples, UnityTexture2D foamNoise,
    float4 shallow, float4 deep, float clarity, float4 extinctionTint, float wind, float rain, float detail, float maxDepth,
    float openDepth, float4 mapRect,
    out float3 baseColour, out float3 normal, out float smoothness, out float3 emission, out float alpha)
{
    float3 cam = _WorldSpaceCameraPos;
    float3 toSurf = posWS - cam;
    float dist = length(toSurf);
    float3 V = -toSurf / dist;
    float3 rest3 = gerstner(posWS.xz, 0, VERTEX_WAVES);
    float2 rest = posWS.xz - rest3.xz;
    float crest = saturate(gerstner(rest, 0, VERTEX_WAVES).y / max(_WaterAmp * 0.9, 0.0001) * 0.5 + 0.5);
    float nearw = 1.0 - smoothstep(25.0, 140.0, dist);
    float footprint = max(length(ddx(posWS.xz)), length(ddy(posWS.xz)));
    float restFootprint = max(length(ddx(rest)), length(ddy(rest)));
    float shortWaves = nearw * (1.0 - smoothstep(0.10, 0.38, restFootprint));
    float swellFade = 1.0 - smoothstep(0.6, 3.0, restFootprint);
    float2 s = gerstner_slope(rest, 0, VERTEX_WAVES).xy * swellFade;
    s += gerstner_slope(rest, VERTEX_WAVES, WAVES).xy * (0.6 + 2.4 * nearw) * shortWaves;
    float2 wd = normalize(_WaterDir + float2(1e-5, 0));
    float2 across = float2(-wd.y, wd.x);
    float chop = (0.08 + wind * 1.45) * detail;
    float2 r1 = wa_ripple(ripples, posWS.xz / 6.5 + wd * _WaterTime * 0.045);
    float2 r2 = wa_ripple(ripples, posWS.xz / 2.3 - across * _WaterTime * 0.07 + wd * _WaterTime * 0.03);
    float rippleWide = (1.0 - smoothstep(25.0, 120.0, dist)) * (1.0 - smoothstep(0.025, 0.12, footprint));
    float rippleFine = (1.0 - smoothstep(12.0, 65.0, dist)) * (1.0 - smoothstep(0.01, 0.045, footprint));
    s += (r1 * 0.26 * rippleWide + r2 * 0.17 * rippleFine) * chop;
    if (rain > 0.01)
        s += wa_rain(posWS.xz, rain) * (1.0 - smoothstep(6.0, 25.0, dist)) * (1.0 - smoothstep(0.015, 0.05, footprint));
    s += ripple_slope(posWS.xz);
    float3 n = normalize(float3(-s.x, 1.0, -s.y));
    float cosv = saturate(dot(n, V));
    float fresnel = 0.02 + 0.98 * pow(1.0 - cosv, 5.0);

    float3 posRWS = GetCameraRelativePositionWS(posWS);
    float2 suv = ComputeNormalizedDeviceCoordinates(posRWS, UNITY_MATRIX_VP);
    float3 rd = -V;
    float behind = wa_scene(suv, rd);
    float thickness = max(behind - dist, 0.0);
    float below = thickness * clamp(V.y, 0.05, 1.0);
    float2 muv = (posWS.xz - mapRect.xy) / mapRect.zw;
    float bed = FSSample(depthMap, muv).r * maxDepth;
    float2 outside = max(-muv, muv - 1.0);
    bed = lerp(bed, max(bed, openDepth), smoothstep(0.0, 0.08, max(outside.x, outside.y)));
    float localDepth = max(bed + posWS.y, 0.0);
    float littoral = 1.0 - smoothstep(0.5, 2.5, localDepth);
    float localThickness = localDepth / max(V.y, 0.24);
    thickness = lerp(thickness, min(thickness, localThickness), littoral);
    below = min(below, localDepth);
    // the refraction: the colour lookup distorted, the absorption kept on the straight ray
    float3 nView = mul((float3x3)UNITY_MATRIX_V, n);
    float2 shift = nView.xy * float2(1, -1) * 0.045 * saturate(thickness * 0.7) / (1.0 + dist * 0.03);
    float2 border = min(suv, 1.0 - suv);
    shift *= smoothstep(0.0, 0.07, min(border.x, border.y));
    float2 ruv = suv + shift;
    if (wa_scene(ruv, rd) < dist) ruv = suv;
    float3 refracted = SampleCameraColor(ruv);            // pre-exposed, like the colour this shader returns
    float3 extinction = extinctionTint.rgb * (1.4 / max(clarity, 0.3));
    float3 through = exp(-thickness * extinction);
    float seen = (through.r + through.g + through.b) / 3.0;
    float3 body = lerp(shallow.rgb, deep.rgb, smoothstep(0.25, 6.0, bed));

    // foam at the shore, white caps in a strong wind
    float ft = _WaterTime;
    float2 fp = posWS.xz;
    float2 warp = float2(FSSample(foamNoise, fp * 0.043 + ft * 0.003).r, FSSample(foamNoise, fp.yx * 0.051 + float2(0.37, 0.61) - ft * 0.002).r) - 0.5;
    float2 wp = fp + warp * 5.0;
    float swash = water_height(posWS.xz) / max(_WaterAmp, 0.0001);
    float lap = 0.045 + 0.03 * swash * clamp(_WaterAmp * 12.0, 0.2, 1.0);
    float foamTex = FSSample(foamNoise, wp * 0.35 + ft * 0.02).r;
    float foamFine = FSSample(foamNoise, wp * float2(1.6, 1.47) - float2(ft * 0.03, 0)).r;
    float lace = 1.0 - abs(foamFine * 2.0 - 1.0);
    float band = 1.0 - smoothstep(0.0, max(lap, 0.01), below);
    float bubbles = smoothstep(0.6, 0.9, lace) * smoothstep(0.3, 0.65, foamTex);
    float sheet = smoothstep(0.55, 0.85, foamTex) * smoothstep(0.25, 0.6, foamFine);
    float foam = band * saturate(bubbles * 0.8 + sheet * band * 0.6) * 0.65;
    foam *= smoothstep(0.004, 0.036, below);
    float2 capUv = float2(dot(wp, wd) * 0.09, dot(wp, across) * 0.24) - float2(ft * 0.045, 0);
    float caps = smoothstep(0.55, 0.95, wind) * smoothstep(0.72, 0.95, crest) * smoothstep(0.6, 0.82, FSSample(foamNoise, capUv).r) * (0.55 + 0.45 * lace) * nearw;
    foam = max(foam, caps * 0.8);
    float shore = smoothstep(0.0, 0.14, below);

    float transmit = 1.0 - fresnel * shore;
    // the light scattered back from inside the water and the foam: lit by HDRP (base colour); the bottom through the
    // water: emission, undone from the exposure so it adds the colour pyramid's own (pre-exposed) value
    baseColour = body * (1.0 - seen) * transmit * shore * (1.0 - foam) + float3(0.85, 0.88, 0.88) * foam;
    float3 col = refracted * lerp(1.0, through, shore) * transmit * (1.0 - foam);
    // sunlight through the thin wave tops when looking towards a low sun
    float3 L = normalize(_SunDirection.xyz + float3(0, 1e-4, 0));
    float3 Lt = normalize(L + n * 0.6);
    float sss = pow(saturate(dot(V, -Lt)), 4.0) + 0.25 * pow(saturate(dot(V.xz, -L.xz) / max(length(V.xz) * length(L.xz), 1e-4)), 6.0);
    float thin = saturate(crest * 1.3 - 0.25) * saturate(_WaterAmp * 14.0);
    float3 glow = normalize(shallow.rgb + 1e-4) * (0.4 + 0.6 * dot(shallow.rgb, float3(0.3, 0.6, 0.1)));
    col += _FSSunLight.rgb * glow * sss * thin * (1.0 - fresnel) * shore * (1.0 - foam) * (1.0 - smoothstep(0.35, 0.8, L.y)) * 0.6;
    emission = col * GetInverseCurrentExposureMultiplier();
    float glintFilter = max(smoothstep(15.0, 100.0, dist), smoothstep(0.02, 0.18, footprint));
    float rough = 0.035 + wind * 0.06 + rain * 0.08;
    rough = lerp(lerp(rough, max(rough, 0.24), glintFilter), 0.8, foam);
    smoothness = 1.0 - rough;
    // the reflections fade out at the waterline's last centimetres like the Built-in water's (shore factor)
    normal = normalize(lerp(float3(0, 1, 0), n, shore * 0.85 + 0.15));
    alpha = 1.0;
}

#endif
