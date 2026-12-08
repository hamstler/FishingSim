// The wood of the user's Meshy plant set: its bark picture with relief from the picture itself (screen-space slope:
// no tangents needed), swaying with the same global foliage wind as its leaves (FS/PlantLeaf: the plant is one unit
// high in its own space, the top moves most).
Shader "FS/PlantBark"
{
    Properties
    {
        _MainTex ("Bark", 2D) = "white" {}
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
        #pragma target 3.5
        #include "TackleCommon.cginc"
        sampler2D _MainTex;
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
            o.Bumped = tk_bump(n, IN.wp, l * _Relief);
            o.CoatNormal = n;
            float3 tint = UNITY_ACCESS_INSTANCED_PROP(Props, _Tint).rgb;
            o.Albedo = c.rgb * (dot(tint, 1) < 1e-4 ? 1 : tint);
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
