// The fishing line on HDRP (ported from BuiltinShaders/FishingLine.shader): a camera-facing ribbon widened in the
// vertex shader to the line's real thickness but never under about a pixel, unshaded colour dimmed by the daylight,
// a sun glint along the line. NORMAL = the line's tangent, uv0.x = side (-1 / +1), uv0.y = metres along the line.
#ifndef FS_LINE_HLSL
#define FS_LINE_HLSL

#include "FSCommon.hlsl"

float ln_pixel(float dist)
{
    return dist * 2.0 / (max(abs(UNITY_MATRIX_P._m11), 0.1) * _ScreenParams.y);
}

void FSLineVert_float(float3 posWS, float3 normalWS, float4 uv0, float diameter, float minPixels, out float3 position)
{
    float3 p = posWS;
    float3 t = normalize(normalWS);
    float3 toCam = _WorldSpaceCameraPos - p;
    float dist = length(toCam);
    float3 side = cross(t, toCam / max(dist, 1e-4));
    side = dot(side, side) > 1e-8 ? normalize(side) : float3(0, 1, 0);
    float pixel = ln_pixel(dist);
    float realPx = diameter / pixel;
    float widthPx = max(realPx + 1.5, 2.5 * minPixels);
    p += side * uv0.x * widthPx * pixel * 0.5;
    position = FSWorldToObjectPos(p);
}

void FSLineFrag_float(float3 posWS, float3 normalWS, float4 uv0, float4 colour, float diameter, float minPixels, float bands, float4 bandColour,
    out float3 baseColour, out float alpha)
{
    float3 toCam = _WorldSpaceCameraPos - posWS;
    float dist = length(toCam);
    float pixel = ln_pixel(dist);
    float realPx = diameter / pixel;
    float widthPx = max(realPx + 1.5, 2.5 * minPixels);
    float cover = saturate(0.45 + 0.55 * realPx);
    float3 col = colour.rgb;
    if (bands > 0)
        col = lerp(col, bandColour.rgb, step(0.5, frac(uv0.y / bands)));
    col *= 0.22 + 0.78 * _Daylight;
    float3 t = normalize(normalWS);
    float3 h = normalize(normalize(_SunDirection.xyz) + toCam / max(dist, 1e-4));
    float th = dot(t, h);
    float glint = pow(saturate(sqrt(saturate(1.0 - th * th))), 90.0) * _Daylight;
    col += _SunTint.rgb * glint * lerp(0.025, 0.19, saturate(col));
    float d = abs(uv0.x) * widthPx * 0.5;
    float core = max(0.5 * (widthPx - 1.5), 0.5);
    float profile = saturate(core + 0.5 - d);
    baseColour = col;
    alpha = colour.a * cover * profile;
}

#endif
