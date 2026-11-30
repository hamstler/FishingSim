// The photographed CC0 rocks on the slopes (tools/assets/rocks_export.py, Forest.RockModels): the scan's own colour and
// normal map, a per-stone tint (lighter or darker, a little warmer or cooler: no two alike), and moss on the faces
// that look up, thicker where the noise says the stone lies in the shade of the woods; drawn instanced.
Shader "FS/RockModel"
{
    Properties
    {
        _MainTex ("Albedo", 2D) = "white" {}
        _BumpMap ("Normal", 2D) = "bump" {}
        _Noise ("Noise", 2D) = "gray" {}
        _MossTint ("Moss", Color) = (0.2,0.29,0.09,1)
        _Moss ("Moss amount", Float) = 0.6
        _Gloss ("Smoothness", Float) = 0.18
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        CGPROGRAM
        #pragma surface surf Standard addshadow fullforwardshadows nolightmap nodynlightmap nodirlightmap nometa exclude_path:deferred exclude_path:prepass
        #pragma multi_compile_instancing
        #pragma target 3.5
        sampler2D _MainTex, _BumpMap, _Noise;
        float4 _MossTint;
        float _Moss, _Gloss;
        UNITY_INSTANCING_BUFFER_START(Props)
            UNITY_DEFINE_INSTANCED_PROP(float4, _Tint)
        UNITY_INSTANCING_BUFFER_END(Props)

        struct Input
        {
            float2 uv_MainTex;
            float3 worldPos;
            float3 worldNormal;
            INTERNAL_DATA
        };

        void surf(Input IN, inout SurfaceOutputStandard o)
        {
            float4 tint = UNITY_ACCESS_INSTANCED_PROP(Props, _Tint);
            // an instance without a tint set reads zero: white then
            if (dot(tint.rgb, tint.rgb) < 1e-4) tint = float4(1, 1, 1, 0);
            float3 c = tex2D(_MainTex, IN.uv_MainTex).rgb * tint.rgb;
            o.Normal = UnpackNormal(tex2D(_BumpMap, IN.uv_MainTex));
            float3 wn = WorldNormalVector(IN, o.Normal);
            float n1 = tex2D(_Noise, IN.worldPos.xz * 0.35).r;
            float n2 = tex2D(_Noise, IN.worldPos.xz * 2.1 + IN.worldPos.y * 0.7).r;
            float moss = smoothstep(0.35, 0.8, wn.y + (n1 - 0.5) * 0.6) * smoothstep(0.3, 0.6, n2 * 0.6 + n1 * 0.4) * _Moss * (0.6 + tint.a);
            c = lerp(c, _MossTint.rgb * (0.7 + 0.6 * n2) * dot(c, float3(0.3, 0.6, 0.1)) * 3.2, saturate(moss));
            o.Albedo = c;
            o.Smoothness = lerp(_Gloss, 0.08, saturate(moss));
            o.Metallic = 0;
        }
        ENDCG
    }
    FallBack "Diffuse"
}
