// The game's unlit shaders on HDRP (ported from BuiltinShaders/Unlit, Flame, Mayfly, Mist, Rain, RiseRing). HDRP's
// unlit colour is written as it is (pre-exposed), so the Built-in game's display colours keep their look.
#ifndef FS_UNLIT_HLSL
#define FS_UNLIT_HLSL

#include "FSCommon.hlsl"
#include "FSWaves.hlsl"

// ---- FS/Unlit: flat vertex colour x tint ---------------------------------------------------------------------------
void FSUnlitFrag_float(float4 colour, float4 tint, out float3 baseColour, out float alpha)
{
    float4 c = colour * tint;
    baseColour = c.rgb;
    alpha = c.a;
}

// ---- FS/Flame: additive flickering tongue (vertex colour = tint, uv.y 0 at the base) -------------------------------
float fl_hash(float2 p) { return frac(sin(dot(p, float2(127.1, 311.7))) * 43758.5453); }
float fl_noise(float2 p)
{
    float2 i = floor(p), f = frac(p);
    f = f * f * (3 - 2 * f);
    return lerp(lerp(fl_hash(i), fl_hash(i + float2(1, 0)), f.x), lerp(fl_hash(i + float2(0, 1)), fl_hash(i + 1), f.x), f.y);
}

void FSFlameFrag_float(float4 uv0, float4 colour, float time, float4 tint, float strength, out float3 baseColour, out float alpha)
{
    float t = time;
    float2 uv = uv0.xy;
    float n = fl_noise(float2(uv.x * 4 + colour.a * 13, uv.y * 3 - t * 3.5)) * 0.6 + fl_noise(float2(uv.x * 9, uv.y * 7 - t * 6)) * 0.4;
    float width = (1 - uv.y) * 0.5 + 0.05;
    float body = saturate(1 - abs(uv.x - 0.5 + (n - 0.5) * 0.25 * uv.y) / width);
    float tongue = saturate(body * 1.6 - uv.y * 1.1 - (1 - n) * 0.5);
    float3 hot = lerp(tint.rgb, float3(1, 0.95, 0.7), saturate(tongue * 1.4 - 0.3));
    baseColour = hot * tongue * strength * colour.rgb;
    alpha = 1;
}

// ---- FS/Mayfly: dancing insects; uv1.x = the insect's id -----------------------------------------------------------
float mf_hash(float n) { return frac(sin(n * 12.9898) * 43758.5453); }

// the dance at time t: the offset from the swarm's origin, the wings' flap and whether it is shown
float3 mf_dance(float id, float t, float fade, out float flap, out float shown)
{
    float ph = mf_hash(id) * 6.2831;
    float speed = 0.28 + 0.22 * mf_hash(id + 3.1);
    float cyc = frac(t * speed + mf_hash(id + 7.7));
    float h = cyc < 0.28 ? smoothstep(0.0, 1.0, cyc / 0.28) : 1.0 - smoothstep(0.0, 1.0, (cyc - 0.28) / 0.72);
    float r = 0.15 + 0.85 * mf_hash(id + 1.3);
    float a = t * (0.12 + 0.2 * mf_hash(id + 5.0)) + ph;
    flap = cyc < 0.28 ? abs(sin(t * 55.0 + ph)) : 0.85;
    shown = step(mf_hash(id + 11.0), fade);
    return float3(cos(a) * r, 0.8 + h * (0.7 + 0.7 * mf_hash(id + 9.0)), sin(a) * r * 0.7);
}

void FSMayflyVert_float(float4 uv0, float4 uv1, float time, float fade, out float3 position)
{
    float flap, shown;
    float3 off = mf_dance(uv1.x, time, fade, flap, shown);
    float3 origin = FSOrigin() + off;
    float3 right = UNITY_MATRIX_V[0].xyz, up = UNITY_MATRIX_V[1].xyz;
    float3 w = origin + (right * (uv0.x - 0.5) + up * (uv0.y - 0.5)) * 0.03 * shown;
    position = FSWorldToObjectPos(w);
}

void FSMayflyFrag_float(float4 uv0, float4 uv1, float time, float fade, float light, float4 tint,
    out float3 baseColour, out float alpha, out float clipAt)
{
    float flap, shown;
    mf_dance(uv1.x, time, fade, flap, shown);
    float2 p = uv0.xy * 2.0 - 1.0;
    p.y = -p.y;
    float body = smoothstep(0.16, 0.08, abs(p.y + p.x * 0.35)) * step(-0.55, p.x) * step(p.x, 0.75);
    float wing = smoothstep(1.0, 0.9, length(float2((p.x - 0.1) * 2.3, (p.y + 0.55) * 1.3 / max(flap, 0.25))));
    float tails = step(abs(p.y - (p.x + 0.55) * 0.9), 0.04) + step(abs(p.y - (p.x + 0.55) * 0.2), 0.04) + step(abs(p.y + (p.x + 0.55) * 0.5), 0.04);
    tails *= step(p.x, -0.5) * step(-1.0, p.x);
    alpha = max(body, max(wing * 0.7, tails * 0.8));
    clipAt = 0.35;
    float3 c = lerp(tint.rgb * 0.85, float3(1.0, 0.97, 0.9), wing * (1.0 - body));
    baseColour = c * (0.08 + 0.92 * light);
}

// ---- FS/Mist: low drifting mist layers; uv1.x = the layer (0 lowest .. 1 highest) ----------------------------------
void FSMistFrag_float(float3 posWS, float4 uv1, UnityTexture2D noiseTex, float4 mistColour, float density,
    out float3 baseColour, out float alpha)
{
    float layer = uv1.x;
    float2 drift = float2(_WaterTime * 0.015, _WaterTime * 0.005) * (1.0 + layer);
    float n = FSSample(noiseTex, posWS.xz * 0.012 + drift + layer * 3.1).r * 0.65 + FSSample(noiseTex, posWS.xz * 0.045 - drift * 1.6).r * 0.35;
    float sheet = smoothstep(0.38, 0.8, n) * (1.0 - layer * 0.65);
    float3 v = posWS - _WorldSpaceCameraPos;
    float d = length(v);
    float near = smoothstep(3.0, 18.0, d);
    float far = 1.0 - smoothstep(260.0, 420.0, d);
    float graze = clamp(1.0 / max(abs(v.y / d), 0.08), 1.0, 6.0);
    baseColour = mistColour.rgb;
    alpha = clamp(sheet * near * far * density * 0.055 * graze, 0.0, 0.42);
}

// ---- FS/Rain: falling streaks wrapped in a box round the camera; uv0 = the quad's corner, uv1 = the drop's place ----
float3 rn_drop(float4 uv1, float4 area, float speed, float slant, float time)
{
    float3 anchor = _WorldSpaceCameraPos;
    anchor.y = 0;
    float fall = time * speed * (0.88 + 0.24 * frac(uv1.w * 7.13));
    float3 base = uv1.xyz * area.xyz;
    float3 p;
    p.x = fmod(fmod(base.x + slant * fall - anchor.x, area.x) + area.x, area.x) - area.x * 0.5;
    p.y = fmod(fmod(base.y - fall, area.y) + area.y, area.y) - 1.0;
    p.z = fmod(fmod(base.z - anchor.z, area.z) + area.z, area.z) - area.z * 0.5;
    return p + anchor;
}

float rn_width(float dist)
{
    float pixel = 2.0 * dist / (max(abs(UNITY_MATRIX_P._m11), 0.1) * _ScreenParams.y);
    return max(0.003, pixel * 1.15);
}

void FSRainVert_float(float4 uv0, float4 uv1, float time, float4 area, float speed, float slant, float streak, float shownPart,
    out float3 position)
{
    float3 p = rn_drop(uv1, area, speed, slant, time);
    float2 toCam = _WorldSpaceCameraPos.xz - p.xz;
    toCam = length(toCam) > 0.001 ? normalize(toCam) : float2(0, 1);
    float3 right = float3(toCam.y, 0, -toCam.x);
    float width = rn_width(distance(p, _WorldSpaceCameraPos));
    float3 w = p + right * uv0.x * width + float3(slant * uv0.y * streak, uv0.y * streak, 0);
    if (uv1.w > shownPart)
        w = float3(0, -1000, 0);
    position = FSWorldToObjectPos(w);
}

void FSRainFrag_float(float3 posWS, float4 uv0, float4 tint, out float3 baseColour, out float alpha)
{
    float dist = distance(posWS, _WorldSpaceCameraPos);
    float coverage = 0.003 / rn_width(dist);
    float fade = smoothstep(0.7, 2.6, dist) * (1.0 - smoothstep(13.0, 20.0, dist)) * lerp(0.3, 1.0, coverage);
    float across = saturate(1.0 - abs(uv0.x * 2.0));
    float along = smoothstep(0.5, 0.12, abs(uv0.y));
    float3 light = _FSFogColor.rgb * 1.7 + 0.03;
    baseColour = light * tint.rgb;
    alpha = tint.a * fade * across * along;
}

// ---- FS/RiseRing: two spreading rings on a quad riding the waves; age 0..1 -----------------------------------------
void FSRiseRingVert_float(float3 posWS, out float3 position)
{
    float3 w = posWS;
    w.y += water_height(w.xz) + _WaterAmp * 0.15;
    position = FSWorldToObjectPos(w);
}

float rr_ring(float d, float r, float w) { return smoothstep(w, 0.0, abs(d - r)); }

void FSRiseRingFrag_float(float4 uv0, float age, float4 tint, float light, out float3 baseColour, out float alpha)
{
    float d = length(uv0.xy - 0.5) * 2.0;
    float r1 = 0.12 + 0.85 * sqrt(age);
    float r2 = max(0.0, r1 - 0.3);
    float a = rr_ring(d, r1, 0.035) + 0.6 * rr_ring(d, r2, 0.03) * step(0.05, r2);
    float trough = rr_ring(d, r1 - 0.06, 0.04) + 0.6 * rr_ring(d, r2 - 0.05, 0.035) * step(0.1, r2);
    float fade = (1.0 - age) * (1.0 - age) * step(d, 1.0);
    baseColour = lerp(tint.rgb * 0.25, tint.rgb, a / max(a + trough, 0.001)) * light;
    alpha = saturate((a * 0.45 + trough * 0.18) * fade);
}

#endif
