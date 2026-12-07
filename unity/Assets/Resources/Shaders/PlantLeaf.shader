// The leaves of the user's Meshy plant set (tools/assets/plants_export.py): a card per leaf (or crossed cards per needle
// spray) cut out of the leaf's own picture; vertex colours: R tint, G a phase, A the height on the leaf (flutter).
// Flowers and fruit sit on the picture's white corner and take their vertex colour. The plant is one unit high in
// its own space (the forest scales it): it sways with the global foliage wind, more towards the top, and every leaf
// flutters on its own phase; light shines through the leaves from behind; far away a little darker and greyer.
Shader "FS/PlantLeaf"
{
    Properties
    {
        _MainTex ("Leaf picture", 2D) = "white" {}
        _Translucency ("Translucency", Color) = (0.55,0.65,0.25,1)
        _Cutoff ("Alpha cut-off", Range(0,1)) = 0.45
        _Photo ("Photographed leaves (2x2 cells in the left half)", Float) = 0
    }
    SubShader
    {
        Tags { "RenderType"="TransparentCutout" "Queue"="AlphaTest" }
        Cull Off
        // smooth leaf edges with MSAA (the cut-out's edge becomes coverage: no stair-stepped, pixelated rims);
        // without MSAA the alpha is ignored and the cut stays where it was
        AlphaToMask On
        CGPROGRAM
        #pragma surface surf Leaf vertex:vert keepalpha addshadow fullforwardshadows nolightmap nodynlightmap nodirlightmap nometa exclude_path:deferred exclude_path:prepass
        #pragma multi_compile_instancing
        #pragma target 3.5
        #include "UnityPBSLighting.cginc"
        sampler2D _MainTex;
        float4 _Translucency;
        float _Cutoff, _Photo, _FoliageWind, _FoliageTime;
        UNITY_INSTANCING_BUFFER_START(Props)
            UNITY_DEFINE_INSTANCED_PROP(float4, _Tint)
        UNITY_INSTANCING_BUFFER_END(Props)

        struct Input { float2 uv_MainTex; float4 color : COLOR; float3 worldPos; float face : VFACE; };
        struct SurfaceOutputLeaf
        {
            fixed3 Albedo; fixed3 Normal; half3 Emission; half Metallic; half Smoothness; half Occlusion; fixed Alpha;
            half3 Backlight;
        };

        void vert(inout appdata_full v)
        {
            UNITY_SETUP_INSTANCE_ID(v);
            float3 origin = mul(unity_ObjectToWorld, float4(0, 0, 0, 1)).xyz;
            float phase = origin.x * 0.31 + origin.z * 0.27;
            float h = saturate(v.vertex.y);
            float gust = 0.6 + 0.4 * sin(_FoliageTime * 0.35 + phase * 0.2);
            // the whole crown sways (in the plant's own units: one = its height)
            float2 sway = float2(sin(_FoliageTime * 1.1 + phase), cos(_FoliageTime * 0.9 + phase * 1.3)) * 0.012 * h * h * _FoliageWind * gust;
            // each leaf flutters about its stalk: its tip more than its foot
            float leafPhase = v.color.g * 6.2832;
            float f = sin(_FoliageTime * 9.0 + leafPhase) * 0.0035 * v.color.a * (0.4 + _FoliageWind);
            v.vertex.xz += sway + float2(f, -f * 0.6);
            v.vertex.y += f * 0.5;
        }

        half4 LightingLeaf(SurfaceOutputLeaf s, half3 viewDir, UnityGI gi)
        {
            SurfaceOutputStandard st;
            st.Albedo = s.Albedo; st.Normal = s.Normal; st.Emission = s.Emission; st.Metallic = s.Metallic;
            st.Smoothness = s.Smoothness; st.Occlusion = s.Occlusion; st.Alpha = s.Alpha;
            half4 c = LightingStandard(st, viewDir, gi);
            c.rgb += s.Backlight * gi.light.color * saturate(dot(-s.Normal, gi.light.dir));
            return c;
        }

        void LightingLeaf_GI(SurfaceOutputLeaf s, UnityGIInput data, inout UnityGI gi)
        {
            SurfaceOutputStandard st;
            st.Albedo = s.Albedo; st.Normal = s.Normal; st.Emission = s.Emission; st.Metallic = s.Metallic;
            st.Smoothness = s.Smoothness; st.Occlusion = s.Occlusion; st.Alpha = s.Alpha;
            LightingStandard_GI(st, data, gi);
        }

        void surf(Input IN, inout SurfaceOutputLeaf o)
        {
            float2 uv = IN.uv_MainTex;
            // photographed leaves (tools/assets/leaf_atlases.py): the left half holds four leaves in 2x2 cells, each
            // card shows the one its random phase picks (the same over the whole card, so the derivatives hold)
            float pick = frac(IN.color.g * 7.31 + 0.13);
            if (_Photo > 0.5 && uv.x < 0.5)
            {
                float k = floor(pick * 4.0);
                float2 cell = float2(fmod(k, 2.0), floor(k * 0.5));
                uv = float2((cell.x + uv.x * 2.0) * 0.25, (cell.y + uv.y) * 0.5);
            }
            float4 leaf = tex2D(_MainTex, uv);
            float dist = distance(IN.worldPos, _WorldSpaceCameraPos);
            float cut = lerp(_Cutoff, 0.15, smoothstep(20.0, 90.0, dist));
            #ifdef UNITY_PASS_SHADOWCASTER
            clip(leaf.a - cut);
            float coverage = 1.0;
            #else
            // the alpha sharpened to about one pixel across the cut: alpha-to-coverage turns it into a soft edge
            float coverage = (leaf.a - cut) / max(fwidth(leaf.a), 1e-4) + 0.5;
            clip(coverage);
            #endif
            bool fruit = IN.uv_MainTex.x > 0.99 && IN.uv_MainTex.y > 0.97;
            float3 tint = UNITY_ACCESS_INSTANCED_PROP(Props, _Tint).rgb;
            tint = dot(tint, 1) < 1e-4 ? 1 : tint;          // not set (a lone renderer): white
            float3 albedo = fruit ? IN.color.rgb : leaf.rgb * lerp(0.85, 1.12, IN.color.r) * tint;
            // the set's leaf colours are bright spring greens: a little deeper and calmer, like the rest of the forest
            if (!fruit)
            {
                float g0 = dot(albedo, float3(0.3, 0.59, 0.11));
                albedo = lerp(g0.xxx, albedo, 0.82) * 0.8;
                // every leaf a little apart: lighter or darker, greener or yellower (sun and shade leaves, ages)
                float v1 = frac(IN.color.g * 91.7), v2 = frac(IN.color.g * 37.3 + 0.5), v3 = frac(IN.color.g * 53.9 + 0.21);
                // light sun leaves to dark shade leaves (wider than before: crowns read as one flat green)
                albedo *= lerp(0.7, 1.18, v1 * v1 * (3.0 - 2.0 * v1)) * float3(lerp(0.92, 1.08, v2), 1.0, lerp(1.06, 0.88, v2));
                // a few leaves turning: ~9 % yellowed, ~3 % reddish-brown, the rest stays green
                float yellow = smoothstep(0.91, 0.97, v3);
                float red = smoothstep(0.97, 0.995, v3);
                float l = dot(albedo, float3(0.3, 0.59, 0.11));
                albedo = lerp(albedo, l * float3(1.45, 1.25, 0.42), yellow * lerp(0.55, 0.9, v2));
                albedo = lerp(albedo, l * float3(1.7, 0.78, 0.38), red * 0.85);
            }
            float far = smoothstep(30.0, 200.0, dist);
            float grey = dot(albedo, float3(0.3, 0.59, 0.11));
            albedo = lerp(albedo, lerp(grey, albedo, 0.7) * 0.7, far);
            o.Albedo = albedo;
            o.Normal = float3(0, 0, IN.face < 0 ? -1 : 1);
            // the leaf's foot (deep in the crown) a little darker than its tip
            o.Occlusion = fruit ? 1.0 : lerp(0.75, 1.0, IN.color.a);
            o.Backlight = fruit ? 0 : _Translucency.rgb * tint * 0.55 * (1.0 - 0.7 * far);
            o.Smoothness = 0.35;
            o.Metallic = 0;
            o.Alpha = saturate(coverage);
        }
        ENDCG
    }
}
