Shader "FS/PlantBark"
{
    Properties
    {
        _MainTex ("Bark", 2D) = "white" {}
        _BarkNormal ("Scanned bark normal (linear RGB)", 2D) = "gray" {}
        _NormalStrength ("Scanned relief", Float) = 1
        _WoodExposure ("Wood exposure", Float) = 1
        _Color ("Tint", Color) = (1,1,1,1)
        _Relief ("Relief from the picture (m)", Float) = 0.004
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        CGPROGRAM
        #pragma surface surf Coat vertex:vert addshadow fullforwardshadows nolightmap nodynlightmap nodirlightmap nometa exclude_path:deferred exclude_path:prepass
        #pragma multi_compile_instancing
        #pragma multi_compile_local __ BARK_TRIPLANAR
        #pragma multi_compile_local __ BARK_SCAN
        #pragma target 3.5
        #include "TackleCommon.cginc"
        sampler2D _MainTex, _BarkNormal;
        float _NormalStrength, _WoodExposure;
        fixed4 _Color;
        float _Relief, _FoliageWind, _FoliageTime;
        UNITY_INSTANCING_BUFFER_START(Props)
            UNITY_DEFINE_INSTANCED_PROP(float4, _Tint)
        UNITY_INSTANCING_BUFFER_END(Props)
        struct Input
        {
            float2 uv_MainTex; float3 wp; float3 wn;
            #ifdef BARK_TRIPLANAR
            float3 barkPosition;
            float3 barkNormal;
            #endif
        };

        void vert(inout appdata_full v, out Input o)
        {
            UNITY_SETUP_INSTANCE_ID(v);
            UNITY_INITIALIZE_OUTPUT(Input, o);
            float3 origin = mul(unity_ObjectToWorld, float4(0, 0, 0, 1)).xyz;
            float phase = origin.x * 0.31 + origin.z * 0.27;
            float h = saturate(v.vertex.y);
            float gust = 0.6 + 0.4 * sin(_FoliageTime * 0.35 + phase * 0.2);
            float2 sway = float2(sin(_FoliageTime * 1.1 + phase), cos(_FoliageTime * 0.9 + phase * 1.3)) * 0.012 * h * h * _FoliageWind * gust;
            #ifdef BARK_TRIPLANAR
            // The willow uses a packed atlas. Project its new scan in local metres before wind,
            // so the furrows stay fixed on the wood as the instance turns or sways.
            o.barkPosition = v.vertex.xyz * length(unity_ObjectToWorld._m00_m10_m20);
            o.barkNormal = v.normal;
            #endif
            v.vertex.xz += sway;
            o.wp = mul(unity_ObjectToWorld, v.vertex).xyz;
            o.wn = UnityObjectToWorldNormal(v.normal);
        }

        #ifdef BARK_SCAN
        // Build a cotangent frame for the actual UV projection, including mirrored islands.
        float3 scannedSlope(float2 uv, float3 dpdx, float3 dpdy, float3 n)
        {
            float2 du = ddx(uv), dv = ddy(uv);
            float3 a = cross(dpdy, n), b = cross(n, dpdx);
            float3 t = a * du.x + b * dv.x;
            float3 v = a * du.y + b * dv.y;
            float scale = sign(dot(dpdx, a)) * rsqrt(max(max(dot(t,t), dot(v,v)), 1e-20));
            float3 sampleNormal = tex2D(_BarkNormal, uv).rgb * 2.0 - 1.0;
            return (t * sampleNormal.x + v * sampleNormal.y) * scale / max(sampleNormal.z, 0.35);
        }
        #endif

        void surf(Input IN, inout SurfaceOutputCoat o)
        {
            #ifdef BARK_TRIPLANAR
            float3 weights = pow(abs(normalize(IN.barkNormal)), 6.0);
            weights /= max(dot(weights, 1.0), 1e-5);
            float3 p = IN.barkPosition;
            fixed4 c = (tex2D(_MainTex, p.zy) * weights.x
                      + tex2D(_MainTex, p.xz) * weights.y
                      + tex2D(_MainTex, p.xy) * weights.z) * _Color;
            #else
            fixed4 c = tex2D(_MainTex, IN.uv_MainTex) * _Color;
            #endif
            float l = dot(c.rgb, float3(0.3, 0.59, 0.11));
            float3 n = normalize(IN.wn);
            #ifdef BARK_SCAN
            float3 dx = ddx(IN.wp), dy = ddy(IN.wp);
            #ifdef BARK_TRIPLANAR
            float3 slope = scannedSlope(p.zy, dx, dy, n) * weights.x
                         + scannedSlope(p.xz, dx, dy, n) * weights.y
                         + scannedSlope(p.xy, dx, dy, n) * weights.z;
            #else
            float3 slope = scannedSlope(IN.uv_MainTex, dx, dy, n);
            #endif
            o.Bumped = normalize(n + slope * _NormalStrength);
            #else
            o.Bumped = tk_bump(n, IN.wp, l * _Relief);
            #endif
            o.CoatNormal = n;
            float3 tint = UNITY_ACCESS_INSTANCED_PROP(Props, _Tint).rgb;
            o.Albedo = c.rgb * _WoodExposure * (dot(tint, 1) < 1e-4 ? 1 : tint);
            o.Smoothness = 0.12;
            o.Metallic = 0;
            o.Coat = 0;
            o.Wrap = 0;
            o.Occlusion = 1;
            o.Alpha = 1;
        }
        ENDCG
    }
    FallBack "Diffuse"
}
