// One step of the dynamic ripples (Game/WaterRipples): the 2D wave equation on a square of water round the camera,
// leapfrog in time (R = height now, G = height a step ago), damped, absorbed on the shore (the wave map's depth) and in a
// sponge along the square's edge. Disturbances (splashes, the float's dips, the lure, the boat's hull and oars, fish)
// push the water down as Gaussians. BA = the slope of the height, read by Water.shader for its normals.
Shader "Hidden/FS/RippleSim"
{
    Properties
    {
        _MainTex ("State", 2D) = "black" {}
    }
    SubShader
    {
        Cull Off ZWrite Off ZTest Always
        Pass
        {
            CGPROGRAM
            #pragma vertex vert_img
            #pragma fragment frag
            #pragma target 3.5
            #include "UnityCG.cginc"
            #include "Waves.cginc"

            sampler2D _MainTex;
            float4 _SimTexel;          // 1/res, res, metres per texel, -
            float2 _SimShift;          // this grid's uv in the last grid's uv: + shift
            float4 _SimRect;           // x0, z0, size of this grid
            float _Courant2, _Damp;
            float4 _Sources[24];       // world x, z, radius (m), depth (m)
            int _SourceCount;

            float4 state(float2 uv)
            {
                float4 s = tex2Dlod(_MainTex, float4(uv, 0, 0));
                return any(uv < 0.0) || any(uv > 1.0) ? 0 : s;
            }

            float4 frag(v2f_img i) : SV_Target
            {
                float2 uv = i.uv + _SimShift;
                float t = _SimTexel.x;
                float4 c = state(uv);
                float hl = state(uv - float2(t, 0)).r, hr = state(uv + float2(t, 0)).r;
                float hd = state(uv - float2(0, t)).r, hu = state(uv + float2(0, t)).r;
                float h = c.r, hp = c.g;
                float lap = hl + hr + hd + hu - 4.0 * h;
                float hn = (2.0 * h - hp + _Courant2 * lap) * _Damp;
                // a whisper of smoothing against the grid's own chequered noise
                hn = lerp(hn, 0.25 * (hl + hr + hd + hu), 0.004);
                float2 world = _SimRect.xy + i.uv * _SimRect.z;
                float push = 0.0;
                for (int k = 0; k < 24; k++)
                {
                    if (k >= _SourceCount) break;
                    float4 s = _Sources[k];
                    float2 d = (world - s.xy) / s.z;
                    push += s.w * exp(-dot(d, d) * 2.0);
                }
                // the shore and the square's edge drink the waves
                float depth = wave_site(world).x;
                float keep = smoothstep(0.0, 0.06, depth);
                float2 e = min(i.uv, 1.0 - i.uv);
                keep *= lerp(0.9, 1.0, smoothstep(0.0, 0.06, min(e.x, e.y)));
                hn = (hn - push) * keep;
                float now = (h - push) * keep;
                float2 slope = float2(hr - hl, hu - hd) / (2.0 * _SimTexel.z);
                return float4(hn, now, slope);
            }
            ENDCG
        }
    }
}
