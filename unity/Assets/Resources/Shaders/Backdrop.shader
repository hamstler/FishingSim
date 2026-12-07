// The land beyond the map (Game/Backdrop): vertex colour x a world-space grain, Standard lighting, no shadows. Unity's
// fog would bury land 3-14 km away, so this draws its own haze with the distance past 1.2 km counted a twentieth.
Shader "FS/Backdrop"
{
    Properties
    {
        _Grain ("Grain texture", 2D) = "gray" {}
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        LOD 200
        CGPROGRAM
        #pragma surface surf Standard vertex:vert finalcolor:haze nofog noshadow nolightmap nodynlightmap nodirlightmap nometa exclude_path:deferred exclude_path:prepass
        #pragma target 3.0
        sampler2D _Grain;
        float _HFOn;
        struct Input { float4 color : COLOR; float3 worldPos; float3 worldNormal; };
        void vert(inout appdata_full v, out Input o)
        {
            UNITY_INITIALIZE_OUTPUT(Input, o);
        }
        void surf(Input IN, inout SurfaceOutputStandard o)
        {
            float3 p = IN.worldPos;
            float g = tex2D(_Grain, p.xz * 0.004).r * 0.45 + tex2D(_Grain, p.xz * 0.019 + 0.3).r * 0.3
                + tex2D(_Grain, p.xz * 0.09 + 0.7).r * 0.25;   // crowns and gaps in the far forest
            // steep faces show rock through the forest's colour
            float steep = saturate((0.78 - IN.worldNormal.y) * 3.0);
            float3 c = IN.color.rgb;
            float lum = dot(c, float3(0.3, 0.59, 0.11));
            // (snow keeps only to the gentler slopes: dark rock shows through it on the steep faces)
            c = lerp(c, lerp(c, float3(0.11, 0.105, 0.095), 0.7), steep * (lum < 0.3 ? 0.65 : 0.85));
            o.Albedo = c * (0.7 + 0.6 * g);
            o.Smoothness = 0.05;
            o.Metallic = 0;
        }
        void haze(Input IN, SurfaceOutputStandard o, inout fixed4 colour)
        {
            // Unity's haze, past 1.2 km counted a twentieth (as the water and the post effect's height fog count it, so
            // the far water and the land behind it fade alike), thinner up the slopes
            float d = distance(IN.worldPos, _WorldSpaceCameraPos);
            float seen = d < 1200 ? d : 1200 + (d - 1200) * 0.05;
            float lift = saturate(IN.worldPos.y / 1500.0);
            float f = (1 - exp(-unity_FogParams.y * 0.6931 * seen)) * (1 - 0.35 * lift);
            #ifdef UNITY_PASS_FORWARDADD
            colour.rgb *= 1 - f;
            #else
            colour.rgb = lerp(colour.rgb, unity_FogColor.rgb, f);
            #endif
        }
        ENDCG
    }
    FallBack "Diffuse"
}
