// Tree trunks (shaders/bark.gdshader): photographed bark tinted so its average becomes the tree's bark colour, relief
// from its normal map, deep furrows darker.
Shader "FS/Bark"
{
    Properties
    {
        _MainTex ("Bark", 2D) = "gray" {}
        _BumpMap ("Normal", 2D) = "bump" {}
        _Mean ("Bark mean (linear)", Color) = (0.3,0.3,0.3,1)
        _Relief ("Relief", Float) = 1.2
        _Rough ("Roughness", Float) = 0.88
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        CGPROGRAM
        #pragma surface surf Standard vertex:vert addshadow fullforwardshadows nolightmap nodynlightmap nodirlightmap nometa exclude_path:deferred exclude_path:prepass
        #pragma multi_compile_instancing
        #pragma target 3.5
        sampler2D _MainTex, _BumpMap;
        float4 _Mean;
        float _Relief, _Rough, _FoliageWind, _FoliageTime, _TreeShadowReach;
        UNITY_INSTANCING_BUFFER_START(Props)
            UNITY_DEFINE_INSTANCED_PROP(float4, _Tint)
        UNITY_INSTANCING_BUFFER_END(Props)
        struct Input { float2 uv_MainTex; float3 worldPos; };
        void vert(inout appdata_full v) { UNITY_SETUP_INSTANCE_ID(v); }
        void surf(Input IN, inout SurfaceOutputStandard o)
        {
            float4 a = tex2D(_MainTex, IN.uv_MainTex);
            float3 n = tex2D(_BumpMap, IN.uv_MainTex).rgb;
            n = pow(n, 0.4545) * 2 - 1;
            float3 tint = UNITY_ACCESS_INSTANCED_PROP(Props, _Tint).rgb;
            float3 albedo = saturate(tint * a.rgb / max(_Mean.rgb, 0.01));
            // far trunks (the far LOD casts no shadows, so nothing shades them under the crowns) lit full by the sun
            // stood out as bright orange and white sticks along the far shore: like the crowns (Foliage), far bark goes
            // darker, greyer and flat, as trunks in the forest's shade are
            float dist = distance(IN.worldPos, _WorldSpaceCameraPos);
            float far = smoothstep(25.0, 160.0, dist);
            float grey = dot(albedo, float3(0.3, 0.59, 0.11));
            // past the reach of the crowns' shadows (Forest sets it; 0 without sun shadows) the trunks stood in full sun
            // from ~40 m on, bright orange pine and white birch sticks along the shore (Willowdrum, Inari): the canopy's
            // shade is put on them here, eased in before the reach so the shadowed trunks within it join smoothly
            float canopy = smoothstep(_TreeShadowReach * 0.7, _TreeShadowReach + 5.0, dist);
            float3 shaded = lerp(albedo, lerp(grey, albedo, 0.6) * 0.55, canopy);
            o.Albedo = lerp(shaded, lerp(grey, albedo, 0.5) * 0.4, far);
            o.Normal = normalize(float3(n.xy * _Relief * (1.0 - far), max(n.z, 0.3)));
            float lum = dot(a.rgb, float3(0.3, 0.59, 0.11)) / max(dot(_Mean.rgb, float3(0.3, 0.59, 0.11)), 0.01);
            o.Occlusion = lerp(0.5, 1.0, saturate(lum)) * (1.0 - 0.45 * far);
            o.Smoothness = (1.0 - _Rough) * (1.0 - far);
        }
        ENDCG
    }
    FallBack "Diffuse"
}
