// The Meshy rods' handles and the reels, on their own 4K pictures (colour, glTF metal/roughness, normal map) with the
// close-up detail a 4K atlas over a whole reel cannot hold, chosen by what each texel looks like: cork granules on
// cork, pores in EVA foam and rubber, a bead-blasted grain on anodised metal, an orange-peel film and a clear coat on
// painted, glossy plastic. Detail in object space (metres), relief by the surface gradient.
Shader "FS/TackleTex"
{
    Properties
    {
        _MainTex ("Colour", 2D) = "white" {}
        _Color ("Tint", Color) = (1,1,1,1)
        _BumpMap ("Normal", 2D) = "bump" {}
        _BumpScale ("Normal strength", Float) = 1
        _MRMap ("Metal (B) / roughness (G)", 2D) = "white" {}
        _MetalF ("Metallic factor", Float) = 1
        _RoughF ("Roughness factor", Float) = 1
        _Detail ("Detail strength", Float) = 1
        _Unit ("Object units per metre", Float) = 1
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        CGPROGRAM
        #pragma surface surf Coat vertex:vert fullforwardshadows addshadow nolightmap nodynlightmap nodirlightmap nometa exclude_path:deferred exclude_path:prepass
        #pragma target 3.5
        #include "TackleCommon.cginc"
        sampler2D _MainTex, _BumpMap, _MRMap;
        float4 _MainTex_ST;
        fixed4 _Color;
        float _BumpScale, _MetalF, _RoughF, _Detail, _Unit;
        struct Input { float2 tc; float3 op; float3 wp; float3 wn; float4 wt; };

        void vert(inout appdata_full v, out Input o)
        {
            UNITY_INITIALIZE_OUTPUT(Input, o);
            o.tc = v.texcoord.xy * _MainTex_ST.xy + _MainTex_ST.zw;
            o.op = v.vertex.xyz / max(_Unit, 1e-4);
            o.wp = mul(unity_ObjectToWorld, v.vertex).xyz;
            o.wn = UnityObjectToWorldNormal(v.normal);
            o.wt = float4(UnityObjectToWorldDir(v.tangent.xyz), v.tangent.w * unity_WorldTransformParams.w);
        }

        void surf(Input IN, inout SurfaceOutputCoat o)
        {
            fixed4 c = tex2D(_MainTex, IN.tc) * _Color;
            float4 mr = tex2D(_MRMap, IN.tc);
            float metal = saturate(mr.b * _MetalF);
            // Meshy's roughness maps read glossy (painted plastic like wet glass): never below 0.34 (the user: too glossy)
            float rough = max(saturate(mr.g * _RoughF), 0.34);
            float3 tn = UnpackNormal(tex2D(_BumpMap, IN.tc));
            tn.xy *= _BumpScale;
            tn = normalize(float3(tn.xy, max(tn.z, 0.2)));

            float3 col = c.rgb;
            float lum = dot(col, float3(0.3, 0.59, 0.11));
            float mx = max(col.r, max(col.g, col.b)), mn = min(col.r, min(col.g, col.b));
            float sat = (mx - mn) / max(mx, 1e-3);
            // what the texel is
            float isMetal = smoothstep(0.45, 0.7, metal);
            float warm = saturate((col.r - col.b) / max(mx, 1e-3));
            float isCork = (1 - isMetal) * smoothstep(0.3, 0.5, warm) * smoothstep(0.15, 0.3, lum) * (1 - smoothstep(0.75, 0.9, lum))
                * smoothstep(0.35, 0.55, rough);
            float isFoam = (1 - isMetal) * (1 - isCork) * (1 - smoothstep(0.1, 0.2, lum)) * smoothstep(0.4, 0.6, rough) * (1 - smoothstep(0.3, 0.5, sat));
            float isPaint = (1 - isMetal) * (1 - isCork) * (1 - isFoam);

            float3 p = IN.op;
            float fade = saturate(1.0 - length(fwidth(IN.wp)) / 0.0005) * _Detail;
            float h = 0;
            // cork: pressed granules ~1.5 mm, each its own shade, dark pits between
            if (isCork > 0.01)
            {
                float2 g = tk_cells(p / 0.0015);
                float pit = step(0.86, tk_hash13(floor(p / 0.0007)));
                col *= lerp(1.0, (0.82 + 0.3 * g.y) * (1 - 0.45 * pit), isCork * fade);
                h += isCork * (smoothstep(0.65, 0.2, g.x) * 0.00012 - pit * 0.0001);
                rough = lerp(rough, 0.72, isCork);
            }
            // EVA foam and rubber: closed pores 0.3-0.5 mm, soft sheen
            if (isFoam > 0.01)
            {
                float2 g = tk_cells(p / 0.0004);
                float pore = smoothstep(0.32, 0.18, g.x) * step(0.45, g.y);
                h += isFoam * (-pore * 0.00006 + tk_noise(p / 0.00015) * 0.00001);
                col *= lerp(1.0, 1.0 - 0.25 * pore, isFoam * fade);
                rough = lerp(rough, 0.62, isFoam);
            }
            // anodised / machined metal: bead-blasted grain, still bright
            if (isMetal > 0.01)
            {
                h += isMetal * tk_noise(p / 0.00006) * 0.000004;
                rough = lerp(rough, clamp(rough, 0.34, 0.62), isMetal);
            }
            // paint and moulded plastic: a faint orange peel; glossy ones get a clear coat
            float coat = 0;
            if (isPaint > 0.01)
            {
                h += isPaint * tk_noise(p / 0.0008) * 0.000008;
                coat = isPaint * smoothstep(0.5, 0.34, rough) * 0.35;
            }

            float3 n = normalize(IN.wn);
            float3 T = IN.wt.xyz - n * dot(IN.wt.xyz, n);
            T = dot(T, T) > 1e-8 ? normalize(T) : normalize(cross(n, abs(n.y) < 0.9 ? float3(0, 1, 0) : float3(1, 0, 0)));
            float3 B = cross(n, T) * (IN.wt.w < 0 ? -1.0 : 1.0);
            float3 mapped = normalize(T * tn.x + B * tn.y + n * tn.z);
            float3 wn = tk_bump(mapped, IN.wp, h * fade);
            o.Bumped = wn;
            o.CoatNormal = n;
            o.Albedo = saturate(col);
            o.Metallic = metal;
            o.Smoothness = 1 - rough;
            o.Coat = coat;
            o.Wrap = 0;
            o.Occlusion = 1;
            o.Alpha = 1;
        }
        ENDCG
    }
    FallBack "Diffuse"
}
