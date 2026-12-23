// Characters, buildings, fish and tackle on HDRP (ported from BuiltinShaders/LitTex, Weathered, Fish, Tackle,
// TackleTex). The Built-in custom lighting maps onto HDRP's: the clear coat (lacquer, epoxy, wet eyes, the fish's wet
// film) is HDRP's clear coat; the rim and wrap terms have no HDRP equivalent and are left out (HDRP's own specular
// and translucency-free shading give the sheen); two-sided faces flip their normals through HDRP's double-sided mode.
#ifndef FS_MODELS_HLSL
#define FS_MODELS_HLSL

#include "FSCommon.hlsl"

// ---- FS/LitTex: villagers and the angler's arms --------------------------------------------------------------------
void FSLitTexFrag_float(float4 uv0, UnityTexture2D mainTex, float4 tint, UnityTexture2D bumpMap, float bumpScale,
    UnityTexture2D aoMap, float aoStrength, float aoLight, float glossiness, float clearcoat, float cutoff,
    out float3 baseColour, out float3 normalTS, out float occlusion, out float smoothness, out float coatMask,
    out float alpha, out float clipAt)
{
    float4 c = FSSample(mainTex, uv0.xy) * tint;
    alpha = c.a;
    clipAt = cutoff;
    float ao = lerp(1.0, FSSample(aoMap, uv0.xy).r, aoStrength);
    // the baked shade darkens the direct light too, by AOLight (HDRP's occlusion darkens only the indirect)
    baseColour = c.rgb * lerp(1.0, ao, aoLight);
    occlusion = ao;
    float3 nm = FSUnpackNormal(FSSample(bumpMap, uv0.xy));
    nm.xy *= bumpScale;
    normalTS = normalize(float3(nm.xy, max(nm.z, 0.2)));
    smoothness = glossiness;
    coatMask = clearcoat;
}

// ---- FS/Weathered: photographed building materials, weathered --------------------------------------------------------
float _Wetness;

// Recover a local frame from the actual mapped triangle. Mirrored UV islands
// need the determinant sign. Slivers keep their geometric normal.
float3 wt_frame(float3 p, float2 uv, float3 n, float3 sampleN)
{
    float3 px=ddx(p), py=ddy(p);
    float2 dx=ddx(uv), dy=ddy(uv);
    float orient=sign(dx.x*dy.y-dy.x*dx.y);
    float3 u=(px*dy.y-py*dx.y)*orient;
    float3 v=(py*dx.x-px*dy.x)*orient;
    u-=n*dot(n,u);
    v-=n*dot(n,v);
    u*=rsqrt(max(dot(u,u),1e-18));
    v*=rsqrt(max(dot(v,v),1e-18));
    return normalize(n*max(sampleN.z,.35)+u*sampleN.x+v*sampleN.y);
}

float3 wt_unpack(float4 t, float strength) { float3 n = t.xyz * 2.0 - 1.0; n.xy *= strength; return n; }

void FSWeatheredFrag_float(float3 posOS, float3 posWS, float3 normalWS, float4 uv0, float4 colour,
    UnityTexture2D mainTex, UnityTexture2D normalTex, float4 tint, float roughIn, float normalStrength, float uvScale,
    float triplanar, float weathering, float mossAmount, float dampHeight, float baseY, float vertexColour, float4 mean, float grain,
    out float3 baseColour, out float3 normal, out float smoothness)
{
    // (normalWS is already turned to the viewer on a two-sided material's back faces)
    float3 wgeo = normalize(normalWS);
    float3 ln = normalize(mul(wgeo, (float3x3)GetObjectToWorldMatrix()));
    float3 col;
    float3 wn;
    if (triplanar > 0.5)
    {
        float3 w = pow(abs(ln), 5.0);
        w /= (w.x + w.y + w.z);
        float3 p = posOS * uvScale;
        float2 uvx = float2(p.z * sign(ln.x), p.y);
        float2 uvy = float2(p.x, -p.z * sign(ln.y));
        float2 uvz = float2(-p.x * sign(ln.z), p.y);
        col = 0;
        float3 nobj = 0;
        if (w.x > 0.01) { col += FSSample(mainTex, uvx).rgb * w.x; float3 t = wt_unpack(FSSample(normalTex, uvx), normalStrength); nobj += float3(t.z * sign(ln.x), t.y, t.x * sign(ln.x)) * w.x; }
        if (w.y > 0.01) { col += FSSample(mainTex, uvy).rgb * w.y; float3 t = wt_unpack(FSSample(normalTex, uvy), normalStrength); nobj += float3(t.x, t.z * sign(ln.y), -t.y * sign(ln.y)) * w.y; }
        if (w.z > 0.01) { col += FSSample(mainTex, uvz).rgb * w.z; float3 t = wt_unpack(FSSample(normalTex, uvz), normalStrength); nobj += float3(-t.x * sign(ln.z), t.y, t.z * sign(ln.z)) * w.z; }
        nobj = normalize(ln + (nobj - ln * dot(nobj, ln)));
        wn = normalize(mul((float3x3)GetObjectToWorldMatrix(), nobj));
    }
    else
    {
        float2 uv = uv0.xy * uvScale;
        col = FSSample(mainTex, uv).rgb;
        float3 t = wt_unpack(FSSample(normalTex, uv), normalStrength);
        wn=wt_frame(posWS,uv,wgeo,t);
        // Alpha marks a cut through the beam. The local end UVs are in metres.
        if (vertexColour>1.5 && vertexColour<2.5 && colour.a<.6)
        {
            float2 q=uv0.xy;
            float radius=length(q*float2(1.0,1.14));
            float rings=radius*640.0+2.7*fs_noise2(q*21.0);
            float resolved=1.0-smoothstep(.7,3.0,fwidth(rings));
            col*=float3(.88,.81,.74)*(1.0+.135*resolved*sin(rings));
        }
    }
    bool built=vertexColour>1.5;
    if (built)
        col*=clamp(colour.rgb,.34,1.0);
    else if (vertexColour>0.5)
        col=colour.rgb*lerp(1.0,clamp(col/max(mean.rgb,.02),1.0-.58*grain,1.0+.75*grain),grain);
    // Dry roughness is estimated from the scan's small-scale relief and reflectance.
    float relief=saturate(6.0*(1.0-dot(wgeo,wn)));
    float fibre=saturate(dot(col,float3(.21,.72,.07))*4.0);
    col *= tint.rgb;
    float rough = roughIn;
    float big = fs_fbm2(posWS.xz * 0.11 + posWS.y * 0.07);
    float mid = fs_fbm2(float2(posWS.x + posWS.z, posWS.y) * 0.55);
    col *= lerp(1.0, lerp(0.86, 1.08, big) * lerp(float3(0.97, 0.99, 1.03), float3(1.04, 1.0, 0.94), mid), weathering);
    float vertical = 1.0 - abs(wgeo.y);
    float along = dot(posWS.xz, normalize(float2(-wgeo.z, wgeo.x) + 1e-4));
    float streak = smoothstep(0.55, 0.85, fs_noise2(float2(along * 6.0, posWS.y * 0.35)) * 0.7 + fs_noise2(float2(along * 1.3, 3.1)) * 0.5);
    col *= 1.0 - 0.16 * streak * vertical * weathering;
    // Exported buildings share their pivot at the foot. Keep the SRP batcher
    // active instead of using a separate material property block per renderer.
    float h = posWS.y - (built ? FSOrigin().y + .05 : baseY);
    if (h > -2.0 && h < dampHeight * 2.5)
    {
        float edge = dampHeight * (0.7 + 0.6 * fs_fbm2(float2(along, posWS.y) * 1.3 + posWS.xz * 0.2));
        float damp = (1.0 - smoothstep(edge * 0.35, edge, h)) * weathering * vertical;
        col = lerp(col, col * float3(0.66, 0.62, 0.55), damp * 0.85);
        float splash = (1.0 - smoothstep(0.0, 0.22, h)) * smoothstep(0.35, 0.7, fs_noise2(float2(along, posWS.y) * 9.0));
        col = lerp(col, float3(0.3, 0.26, 0.2), splash * 0.45 * weathering * vertical);
        rough = lerp(rough, min(rough + 0.08, 1.0), damp);
    }
    float up = smoothstep(0.35, 0.8, wgeo.y);
    float patch = smoothstep(0.5, 0.75, fs_fbm2(posWS.xz * 0.9 + 11.0) + fs_noise2(posWS.xz * 7.0) * 0.25);
    float mossy = saturate(up * patch * mossAmount);
    float3 mossCol = lerp(float3(0.22, 0.27, 0.1), float3(0.36, 0.4, 0.16), fs_noise2(posWS.xz * 13.0));
    col = lerp(col, mossCol * (0.75 + 0.5 * dot(col, 0.333)), mossy * 0.75);
    rough = lerp(rough, 0.95, mossy);
    if (built)
    {
        float openSky=saturate(dot(colour.rgb,float3(.3,.4,.3))*1.6-.48);
        float exposure=saturate(.21*vertical+.79*up+.22*streak*vertical);
        float wet=saturate(_Wetness*exposure*openSky);
        rough=clamp(rough+.105*relief-.085*fibre,.52,.96);
        rough=lerp(rough,.31+.19*relief,wet);
        col*=1.0-wet*float3(.26,.29,.31);
    }
    baseColour = col;
    normal = wn;
    smoothness = 1.0 - rough;
}

// ---- FS/Fish: the Meshy fish with the swimming wave; _ToFish / _FromFish per renderer ------------------------------
float4x4 _ToFish, _FromFish;

float fi_bend(float z, float phase, float amp, out float slope)
{
    float s = saturate((0.32 - z) / 0.82);
    float env = 0.06 + 0.94 * s * s;
    float k = 7.5;
    float arg = phase - k * (0.5 - z);
    float w = sin(arg);
    float denv = -0.94 * 2.0 * s / 0.82;
    slope = amp * (denv * w + env * cos(arg) * k);
    return amp * env * w;
}

void FSFishVert_float(float3 posOS, float3 normalOS, float swimPhase, float swimAmp, out float3 position, out float3 normal)
{
    position = posOS;
    normal = normalOS;
    if (swimAmp > 0.0001)
    {
        float3 f = mul(_ToFish, float4(posOS, 1)).xyz;
        float slope;
        f.x += fi_bend(f.z, swimPhase, swimAmp, slope);
        float3 nf = mul((float3x3)_ToFish, normalOS);
        nf = normalize(float3(nf.x, nf.y, nf.z - slope * nf.x));
        position = mul(_FromFish, float4(f, 1)).xyz;
        normal = normalize(mul((float3x3)_FromFish, nf));
    }
}

float fi_lum(UnityTexture2D t, float2 uv) { return FSLum(FSSample(t, uv).rgb); }

// fish frame (nose +Z, one unit long) -> world direction
float3 fi_fishToWorldDir(float3 d) { return normalize(FSObjectToWorldDir(mul((float3x3)_FromFish, d))); }

// Stage 5 (docs/GraphicsOverhaul): HDRP Lit, Translucent + clear coat. The painted Meshy skin stays as it is; on it:
//  - the wet film: HDRP's clear coat (IOR 1.5, mirror smooth) over a slimy base; it dries patchily with the air
//    time (_Wet 1 in the water .. ~0.2 after a couple of minutes on the bank: FishSwim.Wetness from Fishing);
//  - scale glints: the painted scales' light middles (a high pass of the picture) are smoother than their rims and
//    tilt with the normal map, so the sun catches single scales as the fish turns;
//  - fins: _FinMap (FishSwim: where the model is thin across, from its vertices) lets light through as a thin
//    translucent membrane (HDRP thin-object transmission, foliage diffusion profile) and lowers the film;
//  - the eye: _Eye (fish frame: |x|, y, z of the eye's middle, w = radius; FishSwim finds the dark pupil in the
//    picture) gets a cornea: a dome normal under a full clear coat, so it holds a sharp highlight.
void FSFishFrag_float(float3 posOS, float3 posWS, float3 normalWS, float3 tangentWS, float3 bitangentWS, float4 uv0,
    UnityTexture2D mainTex, float4 tint, UnityTexture2D bumpMap, float bumpScale, float smooth, float metal, float scaleRelief, float sheen,
    float wet, UnityTexture2D finMap, float4 eye,
    out float3 baseColour, out float3 normal, out float smoothness, out float coatMask, out float thickness, out float transmissionMask)
{
    float2 tc = uv0.xy * mainTex.scaleTranslate.xy + mainTex.scaleTranslate.zw;
    float4 c = FSSample(mainTex, tc) * tint;
    float3 tn = FSUnpackNormal(FSSample(bumpMap, tc));
    tn.xy *= bumpScale;
    float2 texel = mainTex.texelSize.xy * 1.2;
    float px = max(length(fwidth(tc * mainTex.texelSize.zw)), 1e-4);
    float near = saturate(1.6 - px);
    float lc = FSLum(c.rgb);
    float lu = fi_lum(mainTex, tc + float2(texel.x, 0)), lu2 = fi_lum(mainTex, tc - float2(texel.x, 0));
    float lv = fi_lum(mainTex, tc + float2(0, texel.y)), lv2 = fi_lum(mainTex, tc - float2(0, texel.y));
    tn.xy -= float2(lu - lu2, lv - lv2) * 2.2 * scaleRelief * near;
    float blur = (lu + lu2 + lv + lv2) * 0.25;
    float detail = (lc - blur) / max(lc, 0.02);
    float3 col = c.rgb * (1.0 + detail * 0.45 * near);
    tn = normalize(float3(tn.xy, max(tn.z, 0.2)));
    float3 n = normalize(normalWS);
    float3 wn = normalize(tangentWS * tn.x + bitangentWS * tn.y + n * tn.z);
    // (the fish's frame from the bent mesh: the bend moves x only, the masks read y and z)
    float3 f = mul(_ToFish, float4(posOS, 1)).xyz;
    float body = smoothstep(0.30, 0.20, f.z) * smoothstep(-0.36, -0.26, f.z);
    float fin = FSSample(finMap, float2(f.z + 0.5, f.y / 0.75 + 0.5)).r;
    float3 view = normalize(_WorldSpaceCameraPos - posWS);
    float nv = saturate(dot(wn, view));
    float flank = body * saturate(1.0 - abs(f.y) * 4.0) * (1.0 - fin);
    float3 film = 0.5 + 0.5 * cos(6.2832 * (float3(0.0, 0.33, 0.67) + nv * 1.6));
    col += film * sheen * 0.08 * flank * (1.0 - nv) * c.rgb * 2.0;
    // the guanine under the scales: a dielectric (translucent) lit material has no metallic, so the silvery flank's
    // brightness rises a little instead (as metallic did on Built-in)
    col *= 1.0 + (metal + 0.06 * flank) * 0.6 * flank;

    // the slime: streaks along the body, fixed to the fish; it dries patchily, first on the back and the fins
    float wetNow = saturate(wet);
    float streak = fs_fbm2(float2(f.z * 31.0, f.y * 9.0 + f.x * 4.0)) * 0.65 + fs_noise2(float2(f.z * 90.0, f.y * 70.0)) * 0.35;
    float dryFirst = saturate(f.y * 3.0 + 0.4) * 0.25 + fin * 0.35;
    float filmCover = saturate((wetNow - 0.12) / 0.88 + (streak - 0.55) * 0.9 * (1.0 - wetNow) - dryFirst * (1.0 - wetNow));
    // scale glints: the scales' light middles (the picture's high pass) are smooth, their rims rougher
    float glint = saturate(detail * 3.0) * near * (1.0 - fin);
    float baseSmooth = lerp(0.26, smooth + 0.08, filmCover);
    smoothness = saturate(baseSmooth + glint * lerp(0.10, 0.22, filmCover) - saturate(-detail * 3.0) * 0.08 * near);
    coatMask = filmCover * lerp(0.9, 0.55, fin) * (0.82 + 0.18 * streak);
    // a wet skin darkens (less light scattered at the surface), a dry one turns a touch dull and grey
    col *= lerp(0.94, 1.0, filmCover);
    col = lerp(col, lerp(col, FSLum(col).xxx, 0.12) * 1.04, (1.0 - wetNow) * 0.6);

    // fins: thin, translucent membranes
    thickness = lerp(1.0, 0.22, fin);
    transmissionMask = fin * 0.85;

    // the cornea
    if (eye.w > 0.0)
    {
        float side = f.x >= 0.0 ? 1.0 : -1.0;
        float3 e = float3(side * eye.x, eye.y, eye.z);
        float2 d2 = (f.yz - e.yz) / eye.w;
        float d = length(d2);
        if (d < 1.15)
        {
            float dome = smoothstep(1.15, 0.85, d);
            float h = sqrt(saturate(1.0 - d * d));
            float3 nf = normalize(float3(side * (0.35 + h), d2.x * 0.9, d2.y * 0.9));
            float3 dn = fi_fishToWorldDir(nf);
            if (dot(dn, n) < 0.0) dn = -dn;   // a mirrored model part keeps the dome facing out
            wn = normalize(lerp(wn, dn, dome));
            coatMask = lerp(coatMask, 1.0, dome);
            smoothness = lerp(smoothness, 0.93, dome);
            thickness = lerp(thickness, 1.0, dome);
            transmissionMask *= 1.0 - dome;
            col *= lerp(1.0, 0.85, dome * smoothstep(0.75, 0.2, d));
        }
    }
    baseColour = saturate(col);
    normal = wn;
}

// ---- FS/Tackle: the rod's parts without pictures (modes 0-10, see BuiltinShaders/Tackle.shader) ---------------------
// Stage 5: HDRP Lit, Anisotropy + clear coat. Every part has an axis (object y: the blank, a guide's frame, the spool);
// fibres, threads and line run along it or round it, and the highlight stretches across them (HDRP: a negative
// anisotropy stretches it along the bitangent, i.e. across the tangent's grooves). The lacquers are the clear coat.

// the direction round a part turned about axisWS at a surface with normal n (exact on a surface of revolution, whatever
// the axis's position); len -> 0 where the surface faces along the axis
float3 tk_round(float3 axisWS, float3 n, out float len)
{
    float3 c = cross(axisWS, n);
    len = length(c);
    return len > 1e-4 ? c / len : float3(1, 0, 0);
}

float tk_stripe(float x, float width)
{
    float d = abs(frac(x) - 0.5) * 2.0;
    float aa = max(fwidth(x) * 2.0, 1e-4);
    return smoothstep(width + aa, width - aa, 1.0 - d);
}

void FSTackleFrag_float(float3 posOS, float3 posRWS, float3 normalWS, float4 colour1, float4 colour2, float modeIn, float tipFrom,
    float smoothIn, float metalIn, float coatIn, float pitchIn, float braid,
    out float3 baseColour, out float3 normal, out float metallic, out float smoothness, out float coatMask,
    out float3 tangent, out float anisotropy)
{
    float3 p = posOS;
    float3 axisWS = normalize(FSObjectToWorldDir(float3(0, 1, 0)));
    float roundLen;
    float3 roundWS = tk_round(axisWS, normalize(normalWS), roundLen);
    float3 along = axisWS;      // the groove (fibre, thread, line) direction
    float aniso = 0.0;
    float r = max(length(p.xz), 1e-5);
    float ang = atan2(p.z, p.x);
    float u = ang * r;
    float v = p.y;
    float3 col = colour1.rgb;
    if (p.y > tipFrom)
        col = colour2.rgb;
    float h = 0.0;
    float smooth = smoothIn, metal = metalIn, coat = coatIn;
    float3 flakeTilt = 0;
    float fade = saturate(1.0 - fwidth(v) / 0.0006);
    int mode = (int)round(modeIn);
    if (mode <= 2 || mode == 6)
    {
        float spiral = tk_stripe((v + u * 0.18) / 0.0028, 0.18);
        h += spiral * 0.000012 * fade;
        col *= 1.0 + (spiral - 0.5) * 0.06 * fade;
    }
    if (mode == 0)
    {
        // carbon under a gloss lacquer: the unidirectional fibres show as faint streaks along the blank
        float fibre = tk_noise(float3(u * 2400.0, v * 18.0, 0.5));
        col *= 1.0 + (fibre - 0.5) * 0.07 * fade;
        smooth = max(smooth, 0.45);
        aniso = -0.35;
    }
    else if (mode == 1)
    {
        float g = tk_noise(p * float3(1800, 120, 1800));
        h += g * 0.000006 * fade;
        col *= 0.96 + 0.08 * g;
        coat = 0.0;
        aniso = -0.5;           // matt carbon: bare fibres along the blank
    }
    else if (mode == 2)
    {
        float3 cell = floor(p / 0.00022);
        float rnd = tk_hash13(cell);
        float3 t = tk_hash33(cell + 3.1) - 0.5;
        float on = step(0.55, rnd) * fade;
        flakeTilt = t * 0.9 * on;
        metal = lerp(metal, 0.7, on);
        col = lerp(col, col * 3.0 + 0.004, on * 0.6);
        smooth = lerp(smooth, 0.66, on);
    }
    else if (mode == 3)
    {
        float s = tk_stripe((v + u * 0.22) / 0.0025, 0.32);
        h += s * 0.00003 * fade;
        col *= 1.0 + (s - 0.5) * 0.18 * fade;
        smooth = lerp(0.32, 0.55, s);
        coat = 0.0;
        aniso = -0.45;
    }
    else if (mode == 4)
    {
        float w = tk_fbm(float3(u * 160.0, v * 6.0, 0.0));
        float lines = tk_stripe(u / 0.0011 + w * 3.0, 0.22);
        float pores = tk_noise(float3(u * 3000.0, v * 300.0, 1.0));
        col *= 0.86 + 0.22 * w - 0.12 * lines * fade - 0.06 * step(0.78, pores) * fade;
        h += (lines * 0.00002 + step(0.8, pores) * -0.00001) * fade;
        aniso = -0.2;           // ash: the grain along the blank under the varnish
    }
    else if (mode == 5)
    {
        float f = tk_noise(float3(u * 2600.0, v * 40.0, 0.0));
        col *= 0.9 + 0.2 * f;
        h += f * 0.000006 * fade;
        aniso = -0.25;
    }
    else if (mode == 6)
    {
        float a = u / 0.0022, b = v / 0.0022;
        float ia = floor(a), ib = floor(b);
        float over = step(frac((ia + ib) * 0.25), 0.375);
        float across = over > 0.5 ? frac(b) : frac(a);
        float tow = sin(across * 3.14159);
        float tone = lerp(0.86, 1.14, over) * (0.95 + 0.05 * tow);
        col *= lerp(1.0, tone, fade);
        h += tow * 0.000006 * fade;
        coat = 0.7;
        // the 3K weave: each tow's fibres run along or round the blank, so the sheen flips from square to square
        along = over > 0.5 ? axisWS : roundWS;
        aniso = -0.55 * lerp(1.0, smoothstep(0.1, 0.35, roundLen), over > 0.5 ? 0.0 : 1.0);
    }
    else if (mode == 7)
    {
        float g = tk_noise(p * float3(4000, 4000, 4000));
        h += g * 0.000002;
        metal = 1.0;
        coat = 0.0;
        aniso = -0.3;           // the guide's polished frame: drawn wire, along its axis
    }
    else if (mode == 8)
    {
        float edge = saturate(1.0 - (r - pitchIn) / 0.0006);
        col = lerp(col, col * 2.4 + 0.04, edge);
        smooth = 0.78;
        metal = 0.3;
        coat = 0.0;
    }
    else if (mode == 9)
    {
        float t = tk_stripe(v / 0.00022, 0.6);
        col *= 0.82 + 0.3 * t;
        h += t * 0.00002 * fade;
        coat = 0.45;
        along = roundWS;        // the whipping thread goes round the blank under its epoxy
        aniso = -0.6 * smoothstep(0.1, 0.35, roundLen);
    }
    else if (mode == 10)
    {
        // _Braid carries the line kind: 0 mono, 1 braid, 2 fluorocarbon
        float isBraid = step(0.5, braid) * step(braid, 1.5);
        float fluoro = step(1.5, braid);
        float pitch = max(pitchIn, 0.00006);
        float layPitch = max(5.0 * pitch, 0.00076);
        float2 along = float2(v + u * 0.076, v - u * 0.076);
        float2 pixel = fwidth(along);
        float layer = smoothstep(0.30, 0.70, tk_noise(float3(u * 141.0, v * 119.0, 2.7)));
        float2 thread = 0.5 + 0.5 * cos(along * (6.2831853 / pitch));
        float2 lay = 0.5 + 0.5 * cos(along * (6.2831853 / layPitch) + float2(0.0, 1.3));
        float2 threadsVisible = 1.0 - smoothstep(0.25, 0.88, pixel / pitch);
        float2 layersVisible = 1.0 - smoothstep(0.38, 1.08, pixel / layPitch);
        float threadRelief = lerp((thread.x - 0.5) * threadsVisible.x, (thread.y - 0.5) * threadsVisible.y, layer);
        float layRelief = lerp((lay.x - 0.5) * layersVisible.x, (lay.y - 0.5) * layersVisible.y, layer);
        float fibre = tk_noise(float3(u * 2150.0, v * 2850.0, 4.0)) - 0.5;
        float grainVisible = 1.0 - smoothstep(0.00016, 0.00044, max(fwidth(u), fwidth(v)));
        col *= 0.96 + 0.44 * layRelief + 0.31 * threadRelief + 0.12 * isBraid * fibre * grainVisible;
        // fluorocarbon: a denser, glassier polymer; the turns read darker with sharper crossing glints
        col *= lerp(1.0, 0.8 + 0.5 * threadRelief, fluoro);
        h += pitch * threadRelief * 0.33 + layPitch * layRelief * 0.082;
        smooth = saturate(lerp(0.5, 0.3, isBraid) + 0.16 * fluoro + 0.14 * layRelief + 0.10 * threadRelief);
        // the wound line: a mono's glassy round surface catches a long highlight across the turns (a thin coat for
        // the nylon's gloss), a braid's fibres a softer one
        coat = lerp(0.15, 0.0, isBraid) + 0.2 * fluoro;
        // HDRP's sky reflection cools a light line (the studio session: cooler than in Built-in); nylon and
        // braid fibres scatter a little warmer light through themselves
        col *= float3(1.035, 1.0, 0.93);
        along = roundWS;
        aniso = (lerp(-0.75, -0.5, isBraid) - 0.1 * fluoro) * smoothstep(0.1, 0.35, roundLen);
    }
    float3 n = normalize(normalWS);
    float3 wn = tk_bump(n, posRWS, h);
    if (any(flakeTilt != 0))
        wn = normalize(wn + flakeTilt);
    normal = wn;
    baseColour = saturate(col);
    metallic = metal;
    smoothness = smooth;
    coatMask = coat;
    tangent = along;
    anisotropy = aniso;
}

// ---- FS/TackleTex: the Meshy rods' handles and the reels with close-up detail by what each texel is ----------------
// Stage 5: HDRP Lit, Anisotropy + clear coat. The 4K pictures stay; by what a texel is (from its metal/roughness and
// colour): turned metal gets anisotropic highlights round the part's axis (object y: the spool's, the handle's) and
// fine lathe rings, coloured metal is anodised aluminium (dyed oxide over brushed metal: the colour is its F0, a
// little rougher), cork gets granules, filler and pits, EVA closed foam cells, paint a lacquer coat.
void FSTackleTexFrag_float(float3 posOS, float3 posRWS, float3 normalWS, float3 tangentWS, float3 bitangentWS, float4 uv0,
    UnityTexture2D mainTex, float4 tint, UnityTexture2D bumpMap, float bumpScale, UnityTexture2D mrMap, float metalF, float roughF,
    float detail, float unit,
    out float3 baseColour, out float3 normal, out float metallic, out float smoothness, out float coatMask,
    out float3 tangent, out float anisotropy)
{
    float2 tc = uv0.xy * mainTex.scaleTranslate.xy + mainTex.scaleTranslate.zw;
    float4 c = FSSample(mainTex, tc) * tint;
    float4 mr = FSSample(mrMap, tc);
    float metal = saturate(mr.b * metalF);
    float rough = max(saturate(mr.g * roughF), 0.34);
    float3 tn = FSUnpackNormal(FSSample(bumpMap, tc));
    tn.xy *= bumpScale;
    tn = normalize(float3(tn.xy, max(tn.z, 0.2)));
    float3 col = c.rgb;
    float lum = FSLum(col);
    float mx = max(col.r, max(col.g, col.b)), mn = min(col.r, min(col.g, col.b));
    float sat = (mx - mn) / max(mx, 1e-3);
    float isMetal = smoothstep(0.45, 0.7, metal);
    float anodised = isMetal * smoothstep(0.22, 0.4, sat);
    float warm = saturate((col.r - col.b) / max(mx, 1e-3));
    float isCork = (1 - isMetal) * smoothstep(0.3, 0.5, warm) * smoothstep(0.15, 0.3, lum) * (1 - smoothstep(0.75, 0.9, lum))
        * smoothstep(0.35, 0.55, rough);
    float isFoam = (1 - isMetal) * (1 - isCork) * (1 - smoothstep(0.1, 0.2, lum)) * smoothstep(0.4, 0.6, rough) * (1 - smoothstep(0.3, 0.5, sat));
    float isPaint = (1 - isMetal) * (1 - isCork) * (1 - isFoam);
    float3 p = posOS / max(unit, 1e-4);
    float fade = saturate(1.0 - length(fwidth(posRWS)) / 0.0005) * detail;
    float h = 0;
    float3 n = normalize(normalWS);
    float3 mapped = normalize(tangentWS * tn.x + bitangentWS * tn.y + n * tn.z);
    float3 axisWS = normalize(FSObjectToWorldDir(float3(0, 1, 0)));
    float roundLen;
    float3 roundWS = tk_round(axisWS, mapped, roundLen);
    float aniso = 0.0;
    if (isCork > 0.01)
    {
        // agglomerated cork: granules of ~1.5 mm with darker filler between, fine pores on each, a few deep pits
        float2 g = tk_cells(p / 0.0015);
        float pit = step(0.86, tk_hash13(floor(p / 0.0007)));
        float2 big = tk_cells(p / 0.004);
        float hole = smoothstep(0.22, 0.12, big.x) * step(0.82, big.y);
        float grainTex = tk_noise(p / 0.00022);
        float filler = smoothstep(0.55, 0.85, g.x);
        col *= lerp(1.0, (0.82 + 0.3 * g.y) * (1 - 0.45 * pit) * (1 - 0.35 * hole) * (1 - 0.18 * filler) * (0.94 + 0.12 * grainTex), isCork * fade);
        h += isCork * (smoothstep(0.65, 0.2, g.x) * 0.00012 - pit * 0.0001 - hole * 0.0003 + grainTex * 0.00002);
        rough = lerp(rough, 0.74 + 0.1 * filler - 0.08 * g.y, isCork);
    }
    if (isFoam > 0.01)
    {
        // EVA: closed cells of a few tenths of a millimetre, an orange-peel swell over them, a soft satin skin
        float2 g = tk_cells(p / 0.0004);
        float pore = smoothstep(0.32, 0.18, g.x) * step(0.45, g.y);
        float peel = tk_noise(p / 0.0025);
        h += isFoam * (-pore * 0.00006 + tk_noise(p / 0.00015) * 0.00001 + peel * 0.00004);
        col *= lerp(1.0, (1.0 - 0.25 * pore) * (0.97 + 0.06 * peel), isFoam * fade);
        rough = lerp(rough, 0.6 + 0.08 * pore, isFoam);
    }
    if (isMetal > 0.01)
    {
        // turned and brushed: rings round the axis a tenth of a millimetre apart, the highlight stretched along it
        float rings = tk_noise(float3(p.y / 0.00012, 0.0, 0.0)) * 0.7 + tk_noise(float3(p.y / 0.00004, 3.0, 0.0)) * 0.3;
        h += isMetal * (tk_noise(p / 0.00006) * 0.000004 + rings * 0.000006);
        rough = lerp(rough, clamp(rough, 0.3, 0.55), isMetal);
        rough = lerp(rough, max(rough, 0.4), anodised);
        aniso = -lerp(0.6, 0.45, anodised) * isMetal * smoothstep(0.1, 0.35, roundLen);
        // anodising: the dyed oxide is the colour (kept), a fine grain under it
        col *= lerp(1.0, 0.96 + 0.08 * tk_noise(p / 0.0001), anodised * fade);
    }
    float coat = 0;
    if (isPaint > 0.01)
    {
        h += isPaint * tk_noise(p / 0.0008) * 0.000008;
        coat = isPaint * smoothstep(0.5, 0.34, rough) * 0.35;
    }
    normal = tk_bump(mapped, posRWS, h * fade);
    baseColour = saturate(col);
    metallic = metal;
    smoothness = 1 - rough;
    coatMask = coat;
    tangent = roundWS;
    anisotropy = aniso;
}

#endif
