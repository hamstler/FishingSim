// The rod's own parts drawn without pictures (the Godot game's shaders/tackle.gdshader): the blank, the guides' frames
// and ceramic rings, the whippings and the line wound on the spool. Patterns in the part's object space, where the
// blank's (or the spool's) axis is +Y through x = z = 0, measured in metres; relief by the surface gradient.
//   _Mode 0 gloss lacquer over carbon, 1 matt carbon, 2 metallic flake under lacquer, 3 unsanded carbon (the spiral of
//   the curing tape), 4 varnished ash wood, 5 fibreglass, 6 woven 3K carbon under a satin coat, 7 polished metal,
//   8 silicon-carbide ring, 9 thread whipping under epoxy, 10 line wound on a spool (crossing turns)
Shader "FS/Tackle"
{
    Properties
    {
        _Color ("Colour", Color) = (0.05,0.05,0.06,1)
        _Color2 ("Tip / second colour", Color) = (1,0.4,0.05,1)
        _Mode ("Mode", Float) = 0
        _TipFrom ("Tip colour from object y", Float) = 1000
        _Smooth ("Smoothness", Range(0,1)) = 0.6
        _Metal ("Metallic", Range(0,1)) = 0
        _Coat ("Clear coat", Range(0,1)) = 1
        _Pitch ("Pattern pitch (m)", Float) = 0.0005
        _Braid ("Braided line", Float) = 0
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        CGPROGRAM
        #pragma surface surf Coat vertex:vert fullforwardshadows addshadow nolightmap nodynlightmap nodirlightmap nometa exclude_path:deferred exclude_path:prepass
        #pragma target 3.5
        #include "TackleCommon.cginc"
        fixed4 _Color, _Color2;
        float _Mode, _TipFrom, _Smooth, _Metal, _Coat, _Pitch, _Braid;
        struct Input { float3 op; float3 wp; float3 wn; float4 wt; };

        void vert(inout appdata_full v, out Input o)
        {
            UNITY_INITIALIZE_OUTPUT(Input, o);
            o.op = v.vertex.xyz;
            o.wp = mul(unity_ObjectToWorld, v.vertex).xyz;
            o.wn = UnityObjectToWorldNormal(v.normal);
            o.wt = float4(UnityObjectToWorldDir(v.tangent.xyz), v.tangent.w * unity_WorldTransformParams.w);
        }

        // a ridge profile: 1 on the stripe's middle, 0 between, smoothed by the pattern's screen size
        float stripe(float x, float width)
        {
            float d = abs(frac(x) - 0.5) * 2.0;
            float aa = max(fwidth(x) * 2.0, 1e-4);
            return smoothstep(width + aa, width - aa, 1.0 - d);
        }

        void surf(Input IN, inout SurfaceOutputCoat o)
        {
            float3 p = IN.op;
            float r = max(length(p.xz), 1e-5);
            float ang = atan2(p.z, p.x);
            float u = ang * r;                  // metres round the axis
            float v = p.y;                      // metres along it
            float3 col = _Color.rgb;
            if (p.y > _TipFrom)
                col = _Color2.rgb;
            float h = 0.0;                      // relief, metres
            float smooth = _Smooth, metal = _Metal, coat = _Coat, wrap = 0.0;
            float3 flakeTilt = 0;
            float fade = saturate(1.0 - fwidth(v) / 0.0006);     // patterns finer than the pixels fade out
            int mode = (int)round(_Mode);

            if (mode <= 2 || mode == 6)
            {
                // carbon under the finish: the prepreg's spiral wrap, faint
                float spiral = stripe((v + u * 0.18) / 0.0028, 0.18);
                h += spiral * 0.000012 * fade;
                col *= 1.0 + (spiral - 0.5) * 0.06 * fade;
            }
            if (mode == 0)
            {
                smooth = max(smooth, 0.45);
            }
            else if (mode == 1)
            {
                // matt: the blank's fine sanded grain, no coat
                float g = tk_noise(p * float3(1800, 120, 1800));
                h += g * 0.000006 * fade;
                col *= 0.96 + 0.08 * g;
                coat = 0.0;
            }
            else if (mode == 2)
            {
                // metallic flakes under the lacquer: each flake a small tilted mirror
                float3 cell = floor(p / 0.00022);
                float rnd = tk_hash13(cell);
                float3 t = tk_hash33(cell + 3.1) - 0.5;
                float on = step(0.55, rnd) * fade;
                flakeTilt = t * 0.9 * on;
                metal = lerp(metal, 0.7, on);
                col = lerp(col, col * 3.0 + 0.004, on * 0.6);       // the flakes take the lacquer's colour
                smooth = lerp(smooth, 0.66, on);
            }
            else if (mode == 3)
            {
                // unsanded: the curing tape left a raised spiral every ~2.5 mm, semi-gloss resin
                float s = stripe((v + u * 0.22) / 0.0025, 0.32);
                h += s * 0.00003 * fade;
                col *= 1.0 + (s - 0.5) * 0.18 * fade;
                smooth = lerp(0.32, 0.55, s);
                coat = 0.0;
            }
            else if (mode == 4)
            {
                // ash: long grain along the blank, wavy annual lines, pores; varnished
                float w = tk_fbm(float3(u * 160.0, v * 6.0, 0.0));
                float lines = stripe(u / 0.0011 + w * 3.0, 0.22);
                float pores = tk_noise(float3(u * 3000.0, v * 300.0, 1.0));
                col *= 0.86 + 0.22 * w - 0.12 * lines * fade - 0.06 * step(0.78, pores) * fade;
                h += (lines * 0.00002 + step(0.8, pores) * -0.00001) * fade;
                wrap = 0.3;
            }
            else if (mode == 5)
            {
                // fibreglass: glass fibres along the blank, the colour seen through the resin, a little translucent
                float f = tk_noise(float3(u * 2600.0, v * 40.0, 0.0));
                col *= 0.9 + 0.2 * f;
                h += f * 0.000006 * fade;
                wrap = 0.8;
            }
            else if (mode == 6)
            {
                // woven 3K: a 2x2 twill of tows 2.2 mm wide; a tow running round the blank and one running along it
                // catch the light differently, each tow rounded across
                float a = u / 0.0022, b = v / 0.0022;
                float ia = floor(a), ib = floor(b);
                float over = step(frac((ia + ib) * 0.25), 0.375);         // which tow lies on top in this square (2x2 twill)
                float across = over > 0.5 ? frac(b) : frac(a);
                float tow = sin(across * 3.14159);
                float tone = lerp(0.86, 1.14, over) * (0.95 + 0.05 * tow);
                col *= lerp(1.0, tone, fade);
                h += tow * 0.000006 * fade;
                coat = 0.7;
            }
            else if (mode == 7)
            {
                // the guides' frames: polished stainless or titanium, a faint polishing grain
                float g = tk_noise(p * float3(4000, 4000, 4000));
                h += g * 0.000002;
                metal = 1.0;
                coat = 0.0;
            }
            else if (mode == 8)
            {
                // SiC insert: dark glassy ceramic with a lighter, polished inner edge
                float edge = saturate(1.0 - (r - _Pitch) / 0.0006);
                col = lerp(col, col * 2.4 + 0.04, edge);
                smooth = 0.78;
                metal = 0.3;
                coat = 0.0;
            }
            else if (mode == 9)
            {
                // whipping: turns of thread round the blank (0.2 mm), under a thick, glossy epoxy
                float t = stripe(v / 0.00022, 0.6);
                col *= 0.82 + 0.3 * t;
                h += t * 0.00002 * fade;
                coat = 0.45;
            }
            else if (mode == 10)
            {
                // The oscillating spool lays turns at opposite angles on consecutive passes. Blend patches of the
                // exposed layers. Bundles of turns remain readable after the individual strands become sub-pixel.
                float pitch = max(_Pitch, 0.00006);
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
                col *= 0.96 + 0.44 * layRelief + 0.31 * threadRelief + 0.12 * _Braid * fibre * grainVisible;
                h += pitch * threadRelief * 0.33 + layPitch * layRelief * 0.082;
                smooth = saturate(lerp(0.43, 0.28, _Braid) + 0.14 * layRelief + 0.10 * threadRelief);
                coat = 0.0;
            }

            float3 n = normalize(IN.wn);
            float3 T = IN.wt.xyz - n * dot(IN.wt.xyz, n);
            T = dot(T, T) > 1e-8 ? normalize(T) : normalize(cross(n, abs(n.y) < 0.9 ? float3(0, 1, 0) : float3(1, 0, 0)));
            float3 B = cross(n, T) * (IN.wt.w < 0 ? -1.0 : 1.0);
            float3 wn = tk_bump(n, IN.wp, h);
            if (any(flakeTilt != 0))
                wn = normalize(wn + flakeTilt);
            o.Bumped = wn;
            o.CoatNormal = n;
            o.Albedo = saturate(col);
            o.Metallic = metal;
            o.Smoothness = smooth;
            o.Coat = coat;
            o.Wrap = wrap;
            o.Occlusion = 1;
            o.Alpha = 1;
        }
        ENDCG
    }
    FallBack "Diffuse"
}
