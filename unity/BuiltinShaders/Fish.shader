// The fish (the user's Meshy models, nose along +Z, one unit long in the fish's frame): their 2K pictures with the
// close-up detail they cannot hold (overlapping scales' relief and edges, a thin-film sheen on the flanks, a wet film,
// light through the fins), and the swimming wave of the Godot game's fish_bend.gdshaderinc: the body bends sideways in a
// wave running from the head to the tail, the head almost still, the tail sweeping most. Per renderer (material
// property blocks): _ToFish / _FromFish (the mesh's space to the fish's frame and back), _SwimPhase, _SwimAmp.
Shader "FS/Fish"
{
    Properties
    {
        _MainTex ("Colour", 2D) = "white" {}
        _Color ("Tint", Color) = (1,1,1,1)
        _BumpMap ("Normal", 2D) = "bump" {}
        _BumpScale ("Normal strength", Float) = 1
        _Smooth ("Smoothness", Range(0,1)) = 0.5
        _Metal ("Metallic", Range(0,1)) = 0.1
        _ScaleRelief ("Relief from the picture", Float) = 1
        _Sheen ("Flank sheen", Float) = 0.35
        _SwimPhase ("Swim phase", Float) = 0
        _SwimAmp ("Swim amplitude (of the length)", Float) = 0
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        Cull Off
        CGPROGRAM
        #pragma surface surf Coat vertex:vert fullforwardshadows addshadow nolightmap nodynlightmap nodirlightmap nometa exclude_path:deferred exclude_path:prepass
        #pragma target 3.5
        #include "TackleCommon.cginc"
        sampler2D _MainTex, _BumpMap;
        float4 _MainTex_ST, _MainTex_TexelSize;
        fixed4 _Color;
        float _BumpScale, _Smooth, _Metal, _ScaleRelief, _Sheen, _SwimPhase, _SwimAmp;
        float4x4 _ToFish, _FromFish;
        struct Input { float2 tc; float3 fp; float3 wp; float3 wn; float4 wt; float face : VFACE; };

        // the sideways offset of the body at z (the fish's frame: nose +0.5, tail -0.5) and its slope along z
        float bend(float z, out float slope)
        {
            float s = saturate((0.32 - z) / 0.82);            // 0 behind the head .. 1 at the tail's end
            float env = 0.06 + 0.94 * s * s;                   // the head nearly still, the tail sweeping
            float k = 7.5;                                     // about one wave along the body
            float arg = _SwimPhase - k * (0.5 - z);
            float w = sin(arg);
            float denv = -0.94 * 2.0 * s / 0.82;               // d env / d z
            slope = _SwimAmp * (denv * w + env * cos(arg) * k);
            return _SwimAmp * env * w;
        }

        void vert(inout appdata_full v, out Input o)
        {
            UNITY_INITIALIZE_OUTPUT(Input, o);
            float3 f = mul(_ToFish, float4(v.vertex.xyz, 1)).xyz;
            o.fp = f;
            if (_SwimAmp > 0.0001)
            {
                float slope;
                f.x += bend(f.z, slope);
                // the normal turns with the bend: a shear of x by z
                float3 nf = mul((float3x3)_ToFish, v.normal);
                nf = normalize(float3(nf.x, nf.y, nf.z - slope * nf.x));
                v.vertex.xyz = mul(_FromFish, float4(f, 1)).xyz;
                v.normal = normalize(mul((float3x3)_FromFish, nf));
            }
            o.tc = v.texcoord.xy * _MainTex_ST.xy + _MainTex_ST.zw;
            o.wp = mul(unity_ObjectToWorld, v.vertex).xyz;
            o.wn = UnityObjectToWorldNormal(v.normal);
            o.wt = float4(UnityObjectToWorldDir(v.tangent.xyz), v.tangent.w * unity_WorldTransformParams.w);
        }

        float lum(float2 uv) { return dot(tex2D(_MainTex, uv).rgb, float3(0.3, 0.59, 0.11)); }

        void surf(Input IN, inout SurfaceOutputCoat o)
        {
            fixed4 c = tex2D(_MainTex, IN.tc) * _Color;
            float3 tn = UnpackNormal(tex2D(_BumpMap, IN.tc));
            tn.xy *= _BumpScale;

            // the picture's own detail, sharper close up: its painted scales give the relief (the luminance's slope
            // becomes the normal) and a light unsharp mask brings back what the 2K picture blurred
            float2 texel = _MainTex_TexelSize.xy * 1.2;
            float px = max(length(fwidth(IN.tc * _MainTex_TexelSize.zw)), 1e-4);    // texels per pixel
            float near = saturate(1.6 - px);                                         // 1 when a texel spans >1 pixel
            float lc = dot(c.rgb, float3(0.3, 0.59, 0.11));
            float lu = lum(IN.tc + float2(texel.x, 0)), lu2 = lum(IN.tc - float2(texel.x, 0));
            float lv = lum(IN.tc + float2(0, texel.y)), lv2 = lum(IN.tc - float2(0, texel.y));
            tn.xy -= float2(lu - lu2, lv - lv2) * 2.2 * _ScaleRelief * near;
            float blur = (lu + lu2 + lv + lv2) * 0.25;
            float3 col = c.rgb * (1.0 + (lc - blur) / max(lc, 0.02) * 0.45 * near);
            tn = normalize(float3(tn.xy, max(tn.z, 0.2)));

            float3 n = normalize(IN.wn) * (IN.face < 0 ? -1.0 : 1.0);
            float3 T = IN.wt.xyz - n * dot(IN.wt.xyz, n);
            T = dot(T, T) > 1e-8 ? normalize(T) : normalize(cross(n, abs(n.y) < 0.9 ? float3(0, 1, 0) : float3(1, 0, 0)));
            float3 B = cross(n, T) * (IN.wt.w < 0 ? -1.0 : 1.0);
            float3 wn = normalize(T * tn.x + B * tn.y + n * tn.z);

            // the body between the gill cover and the tail's root (the fins and the tail are thin and let light through)
            float3 f = IN.fp;
            float body = smoothstep(0.30, 0.20, f.z) * smoothstep(-0.36, -0.26, f.z);
            // thin-film sheen on the flanks: a faint blue-green to gold shift with the angle of view
            float3 view = normalize(_WorldSpaceCameraPos - IN.wp);
            float nv = saturate(dot(wn, view));
            float3 film = 0.5 + 0.5 * cos(6.2832 * (float3(0.0, 0.33, 0.67) + nv * 1.6));
            float flank = body * saturate(1.0 - abs(f.y) * 4.0);
            col += film * _Sheen * 0.08 * flank * (1.0 - nv) * c.rgb * 2.0;

            o.Bumped = wn;
            o.CoatNormal = n;
            o.Albedo = saturate(col);
            o.Metallic = _Metal + 0.06 * flank;
            o.Smoothness = _Smooth;
            o.Coat = 0.18 * body + 0.06;        // a thin wet film
            o.Wrap = 0.35 * (1.0 - body);
            o.Occlusion = 1;
            o.Alpha = 1;
        }
        ENDCG
    }
    FallBack "Diffuse"
}
