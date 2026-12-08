// Under the lake (Game/WaterLook.UnderwaterPass, an HDRP custom pass before the post-processing, on only while the camera
// is below the water): the light along each ray through the water is absorbed per colour (the map's extinction, the
// murk) and replaced by the water's own scattered colour, brighter looking up towards the surface and darker the
// deeper the eye is. The surface itself is drawn by the water's back faces (FSWater.hlsl wa_below: Snell window, total
// internal reflection); the depth copy holds only the opaque scene, so a ray going up ends at the water's rest plane.
Shader "Hidden/FS/Underwater"
{
    HLSLINCLUDE

    #pragma vertex Vert
    #pragma target 4.5
    #pragma only_renderers d3d11 playstation xboxone xboxseries vulkan metal switch switch2

    #include "Packages/com.unity.render-pipelines.high-definition/Runtime/RenderPipeline/RenderPass/CustomPass/CustomPassCommon.hlsl"

    float4 _UWBody;         // the water's scattered colour (linear, normalised hue)
    float4 _UWExtinction;   // absorption per metre (rgb)
    float4 _UWParams;       // camera height (absolute), water level, light (0..1 daylight), wave time
    TEXTURE2D(_UWCaustics); SAMPLER(sampler_UWCaustics);
    TEXTURE2D_X(_UWSource);  // the camera colour copied by WaterLook.UnderwaterPass

    float4 FullScreenPass(Varyings varyings) : SV_Target
    {
        UNITY_SETUP_STEREO_EYE_INDEX_POST_VERTEX(varyings);
        float depth = LoadCameraDepth(varyings.positionCS.xy);
        PositionInputs posInput = GetPositionInput(varyings.positionCS.xy, _ScreenSize.zw, depth, UNITY_MATRIX_I_VP, UNITY_MATRIX_V);
        float3 V = GetWorldSpaceNormalizeViewDir(posInput.positionWS);
        float3 dir = -V;
        float sceneDist = depth <= 0.0 ? 1e5 : length(posInput.positionWS);
        float camY = _UWParams.x, level = _UWParams.y, light = _UWParams.z;
        float below = max(level - camY, 0.0);
        float dist = sceneDist;
        if (dir.y > 1e-4)
            dist = min(dist, below / dir.y);
        // a gentle wobble of the image (the water's slow motion in front of the eye)
        float2 uv = posInput.positionNDC;
        float t = _UWParams.w;
        float2 wob = float2(sin(uv.y * 23.0 + t * 1.7), cos(uv.x * 19.0 + t * 1.3)) * 0.0018;
        float3 color = SAMPLE_TEXTURE2D_X_LOD(_UWSource, s_linear_clamp_sampler, saturate(uv + wob) * _RTHandleScale.xy, 0).rgb;
        float3 ext = _UWExtinction.rgb;
        float3 T = exp(-dist * ext);
        // the scattered light: from the sky above, dimmer with the eye's depth and looking down
        float3 sunk = exp(-below * ext * 0.6);
        float up = saturate(dir.y * 0.5 + 0.5);
        float3 inscatter = _UWBody.rgb * (0.012 + 0.2 * light) * lerp(0.35, 1.6, up * up) * sunk;
        // faint shafts of light hanging down from the surface (the caustic pattern seen edge-on)
        float2 shaftUv = float2(atan2(dir.x, dir.z) * 3.0, 0.0) + t * 0.01;
        float shafts = SAMPLE_TEXTURE2D_LOD(_UWCaustics, sampler_UWCaustics, float2(shaftUv.x, t * 0.004), 0).r;
        inscatter *= 1.0 + 0.5 * light * smoothstep(0.45, 0.8, shafts) * saturate(dir.y + 0.3);
        color = color * T + inscatter * (1.0 - T);
        return float4(color, 1.0);
    }

    ENDHLSL

    SubShader
    {
        Tags{ "RenderPipeline" = "HDRenderPipeline" }
        Pass
        {
            Name "Underwater"
            ZWrite Off
            ZTest Always
            Blend Off
            Cull Off

            HLSLPROGRAM
                #pragma fragment FullScreenPass
            ENDHLSL
        }
    }
    Fallback Off
}
