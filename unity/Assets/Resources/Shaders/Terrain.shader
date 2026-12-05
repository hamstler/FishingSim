// The ground (shaders/terrain.gdshader of the Godot game, ported): seven photographed 2 m layers (meadow, forest
// floor, sand, path, lake bed, rock, snow; height in the albedo's alpha, the tilt in the normal map's RG) blended by
// the weights the mesh carries (UV = sand, path; UV2 = forest floor, lake bed; the meadow is the rest), rock on steep
// or high ground (triplanar), snow on the peaks; layers meet by height; no repeats: every corner of a triangle grid
// (~1.6 m) reads the photograph at its own random place and turn, the three readings blended by the ground's height,
// so neighbouring patches of ground never match (stochastic tiling, after Heitz and Neyret / Mikkelsen); the map's
// colours tint them, meadows get dry and lush patches; wet band and swash film at the water, the drift line, rain
// wetness, caustics on the bottom, and from afar a dark canopy over the forest floor and heath on the meadows.
Shader "FS/Terrain"
{
    Properties
    {
        _Noise ("Noise", 2D) = "gray" {}
        _Caustics ("Caustics", 2D) = "black" {}
        _Tile ("Tile (m)", Float) = 2
        _Bump ("Bump", Float) = 1
        _SnowLine ("Snow line", Float) = 26
        _RockLine ("Rock line", Float) = 10.5
        _DarkGrassTint ("Dark grass tint", Vector) = (1,1,1,0)
    }
    SubShader
    {
        Tags { "RenderType"="Opaque" }
        Cull Off
        CGPROGRAM
        #pragma surface surf Standard fullforwardshadows vertex:vert addshadow nolightmap nodynlightmap nodirlightmap nometa exclude_path:deferred exclude_path:prepass
        #pragma target 3.5
        #pragma require 2darray
        #include "Waves.cginc"

        UNITY_DECLARE_TEX2DARRAY(_GroundAlb);
        UNITY_DECLARE_TEX2DARRAY(_GroundNrm);
        sampler2D _Noise, _Caustics;
        float4 _LayerTint[7];
        float4 _ShoreMix; // gravel and leaf litter fractions of the sandy shore
        float _LayerRough[7];
        float4 _DarkGrassTint;
        float _Tile, _Bump, _Wetness, _SnowLine, _RockLine, _Daylight;
        float4 _Plaza;      // the village square: centre xz, radius (its stones laid in arcs round the centre)

        struct Input
        {
            float3 wpos;
            float3 wN;
            float3 wT;
            float4 wts;
            float cobble;   // the mesh's vertex colour alpha: the village's cobbled streets, door paths and square
        };

        void vert(inout appdata_full v, out Input o)
        {
            UNITY_INITIALIZE_OUTPUT(Input, o);
            o.wpos = mul(unity_ObjectToWorld, v.vertex).xyz;
            o.wN = UnityObjectToWorldNormal(v.normal);
            o.wT = UnityObjectToWorldDir(v.tangent.xyz);
            o.wts = float4(v.texcoord.xy, v.texcoord1.xy);
            o.cobble = v.color.a;
        }

        float2 turn(float2 p, float a)
        {
            float c = cos(a), s = sin(a);
            return float2(c * p.x - s * p.y, s * p.x + c * p.y);
        }

        float2 hash2(float2 p)
        {
            p = float2(dot(p, float2(127.1, 311.7)), dot(p, float2(269.5, 183.3)));
            return frac(sin(p) * 43758.5453);
        }

        // the stochastic tiling: the triangle-grid corners round this point, their weights, places and turns
        struct Hex
        {
            float3 w;           // weights of the three corners
            float2 uv[3];       // the photograph's place read for each corner
            float2 cs[3];       // each corner's turn (cos, sin)
            float2 dx, dy;      // the screen derivatives of the plain place
        };

        Hex MakeHex(float2 uv)
        {
            Hex h;
            h.dx = ddx(uv);
            h.dy = ddy(uv);
            // a triangle grid (skewed square cells split in two), about 0.8 photographs across a triangle
            float2 sk = mul(float2x2(1.0, 0.0, -0.57735027, 1.15470054), uv * 1.25);
            float2 base = floor(sk);
            float3 b = float3(frac(sk), 0);
            b.z = 1.0 - b.x - b.y;
            float2 v0, v1, v2;
            if (b.z > 0.0) { h.w = float3(b.z, b.y, b.x); v0 = base; v1 = base + float2(0, 1); v2 = base + float2(1, 0); }
            else { h.w = float3(-b.z, 1.0 - b.y, 1.0 - b.x); v0 = base + float2(1, 1); v1 = base + float2(1, 0); v2 = base + float2(0, 1); }
            float2 vs[3] = { v0, v1, v2 };
            [unroll] for (int k = 0; k < 3; k++)
            {
                float2 r = hash2(vs[k]);
                float a = r.x * 6.2831853;
                h.cs[k] = float2(cos(a), sin(a));
                float2 p = float2(h.cs[k].x * uv.x - h.cs[k].y * uv.y, h.cs[k].y * uv.x + h.cs[k].x * uv.y);
                h.uv[k] = p + hash2(vs[k] + 17.31) * 7.0;
            }
            // sharper corners: less of the soft triple mix, more of each patch's own picture
            h.w = pow(h.w, 3.0);
            h.w /= (h.w.x + h.w.y + h.w.z);
            return h;
        }

        float2 rot(float2 v, float2 cs) { return float2(cs.x * v.x - cs.y * v.y, cs.y * v.x + cs.x * v.y); }

        // the surface shader's analysis pass declares the arrays as plain samplers (no methods): sample them simply there
#if defined(SHADER_TARGET_SURFACE_ANALYSIS)
        float4 SampleA(float2 uv, float L, float2 dx, float2 dy) { return UNITY_SAMPLE_TEX2DARRAY(_GroundAlb, float3(uv, L)); }
        float4 SampleN(float2 uv, float L, float2 dx, float2 dy) { return UNITY_SAMPLE_TEX2DARRAY(_GroundNrm, float3(uv, L)); }
#else
        float4 SampleA(float2 uv, float L, float2 dx, float2 dy) { return _GroundAlb.SampleGrad(sampler_GroundAlb, float3(uv, L), dx, dy); }
        float4 SampleN(float2 uv, float L, float2 dx, float2 dy) { return _GroundNrm.SampleGrad(sampler_GroundNrm, float3(uv, L), dx, dy); }
#endif

        // ---- cobbles: one stone round a point. edge = metres to the stone's rim, offset = the point from the stone's
        // middle (world xz, m), id = the stone's random number
        void StreetStone(float2 p, out float edge, out float2 offset, out float id)
        {
            // rounded fieldstones ("kocie łby"): a jittered Voronoi of ~19 cm stones
            const float cell = 0.19;
            float2 q = p / cell;
            float2 b = floor(q);
            float d1 = 9.0, d2 = 9.0;
            float2 c1 = 0;
            [unroll] for (int y = -1; y <= 1; y++)
            [unroll] for (int x = -1; x <= 1; x++)
            {
                float2 g = b + float2(x, y);
                float2 c = g + 0.5 + (hash2(g) - 0.5) * 0.78;
                float d = distance(q, c);
                if (d < d1) { d2 = d1; d1 = d; c1 = c; }
                else if (d < d2) d2 = d;
            }
            edge = (d2 - d1) * 0.5 * cell;
            offset = (q - c1) * cell;
            id = hash2(c1 * 1.37 + 3.1).x;
        }

        void PlazaStone(float2 p, out float edge, out float2 offset, out float id)
        {
            // setts in rings round the square's middle (each ring offset by half a stone): a rosette, not a grid
            const float ring = 0.17;
            float2 q = p - _Plaza.xy;
            float r = max(length(q), 1e-3);
            float ri = floor(r / ring);
            float n = max(6.0, round(6.2831853 * (ri + 0.5) * ring / 0.2));
            float a = atan2(q.y, q.x) / 6.2831853 + 0.5;
            float u = a * n + frac(ri * 0.5);
            float ui = floor(u);
            float fu = frac(u) - 0.5, fr = frac(r / ring) - 0.5;
            float len = 6.2831853 * r / n;
            edge = min((0.5 - abs(fu)) * len, (0.5 - abs(fr)) * ring);
            float2 radial = q / r, tang = float2(-radial.y, radial.x);
            offset = radial * fr * ring + tang * fu * len;
            id = hash2(float2(ri, fmod(ui, n)) + 7.7).x;
        }

        // the cobbles' colour, tilt and roughness laid over the ground's own (the earth shows in the joints)
        void Cobbles(float2 p, float weight, float mid, float fine, inout float3 base, inout float3 tilt, inout float rough)
        {
            float edge, id; float2 offset;
            // hand-laid, not machine-cut: the pattern wanders a few centimetres
            float2 pw = p + (float2(tex2D(_Noise, p * 1.9).r, tex2D(_Noise, p * 1.9 + 0.5).r) - 0.5) * 0.07;
            float fromMiddle = distance(p, _Plaza.xy);
            float inPlaza = 1.0 - step(_Plaza.z - 0.55, fromMiddle);
            if (inPlaza > 0.5) PlazaStone(pw, edge, offset, id); else StreetStone(pw, edge, offset, id);
            // a kerb ring of long dark stones where the square's rosette meets the streets
            float kerb = 1.0 - smoothstep(0.1, 0.13, abs(fromMiddle - (_Plaza.z - 0.42)));
            if (kerb > 0.5)
            {
                float2 q = p - _Plaza.xy;
                float u = (atan2(q.y, q.x) / 6.2831853 + 0.5) * 6.2831853 * fromMiddle / 0.45;
                edge = min((0.5 - abs(frac(u) - 0.5)) * 0.45, (0.13 - abs(fromMiddle - (_Plaza.z - 0.42))));
                offset = 0;
                id = 0.07 + hash2(float2(floor(u), 1.3)).x * 0.05;
            }
            float fw = length(fwidth(p));
            float stone = smoothstep(0.01, 0.022 + fw, edge);
            float3 h3 = frac(float3(id, id * 7.13, id * 13.7));
            // linear colours (the sRGB greys of granite and field stone)
            float3 granite = lerp(float3(0.075, 0.074, 0.072), float3(0.16, 0.15, 0.135), h3.y);
            granite = lerp(granite, float3(0.17, 0.115, 0.085), step(0.8, h3.x));    // a warm reddish stone here and there
            granite = lerp(granite, float3(0.045, 0.046, 0.05), step(h3.x, 0.15));   // and a dark one
            float grain = tex2D(_Noise, p * 5.3 + id * 9.0).r * 0.45 + tex2D(_Noise, p * 17.0).r * 0.3 + 0.55;
            float rim = lerp(0.5, 1.0, smoothstep(0.0, 0.04, edge));                 // the rounded rim falls into shadow
            float worn = 1.0 + 0.15 * smoothstep(0.035, 0.09, edge);                  // polished crowns
            float3 stoneCol = granite * grain * worn * rim;
            float3 joint = base * 0.32;
            joint = lerp(joint, float3(0.022, 0.03, 0.012), smoothstep(0.55, 0.75, mid + fine * 0.2) * 0.6);   // moss in the joints
            float pattern = 1.0 - smoothstep(0.03, 0.09, fw);                        // far away: the mean, no shimmering
            float3 cob = lerp(joint, stoneCol, stone);
            cob = lerp(cob, lerp(joint, granite * 0.85, 0.8), 1.0 - pattern);
            // domed stones: the tilt grows towards the rim
            float rr = length(offset);
            float2 dome = offset / max(rr, 1e-4) * smoothstep(0.015, 0.09, rr) * 1.3 * pattern;
            base = lerp(base, cob, weight);
            tilt = lerp(tilt, float3(dome.x, 0, dome.y), weight);
            rough = lerp(rough, lerp(0.92, 0.72, stone), weight);
        }

        void surf(Input IN, inout SurfaceOutputStandard o)
        {
            float3 wpos = IN.wpos;
            float3 n = normalize(IN.wN);
            float macro = tex2D(_Noise, wpos.xz * 0.013).r;
            float mid = tex2D(_Noise, wpos.xz * 0.09 + float2(0.37, 0.11)).r;
            float fine = tex2D(_Noise, wpos.xz * 0.43 + float2(0.71, 0.29)).r;
            float slope = 1.0 - n.y;

            float4 g = saturate(IN.wts);
            float finer = tex2D(_Noise, wpos.xz * 1.7 + float2(0.13, 0.57)).r;
            float wander = fine * 0.55 + finer * 0.45 - 0.5;
            g += float4(wander, mid - 0.5 + (finer - 0.5) * 0.5, wander, wander) * g * (1.0 - g) * 4.5;
            g = saturate(g);
            float rock = max(smoothstep(0.30, 0.50, slope + (mid - 0.5) * 0.3),
                smoothstep(_RockLine, _RockLine + 5.5, wpos.y + (mid - 0.5) * 8.0) * smoothstep(0.35, 0.65, fine * 0.7 + mid * 0.5));
            float snow = smoothstep(_SnowLine - 1.0, _SnowLine + 5.0, wpos.y + (mid - 0.5) * 6.0) * (1.0 - smoothstep(0.3, 0.5, slope + (fine - 0.5) * 0.2));
            float w[7];
            w[0] = max(1.0 - g.x - g.y - g.z - g.w, 0.0);
            w[1] = g.z;
            w[2] = g.x;
            w[3] = g.y;
            w[4] = g.w;
            float2 shore = g.x * _ShoreMix.xy * lerp(0.68, 1.0, mid);
            w[2] -= shore.x + shore.y;
            w[4] += shore.x;
            w[1] += shore.y;
            [unroll] for (int a = 0; a < 5; a++) w[a] *= (1.0 - rock) * (1.0 - snow);
            w[5] = rock * (1.0 - snow);
            w[6] = snow;

            float2 uvA = wpos.xz / _Tile;
            float2 dAx = ddx(uvA), dAy = ddy(uvA);
            Hex hx = MakeHex(uvA);
            float3 hw[7];       // each layer's corner weights after its own height blend
            float3 tw = pow(abs(n), 4.0);
            tw /= (tw.x + tw.y + tw.z);
            float2 uvX = wpos.zy / _Tile, uvZ = wpos.xy / _Tile;
            float2 dXx = ddx(uvX), dXy = ddy(uvX), dZx = ddx(uvZ), dZy = ddy(uvZ);

            float4 alb[7];
            float s[7];
            float top = -1.0;
            // every element set before any is read (dx11 refused the partly initialised array)
            [unroll] for (int z = 0; z < 7; z++) { alb[z] = 0; s[z] = -1.0; hw[z] = float3(1, 0, 0); }
            [unroll] for (int i = 0; i < 7; i++)
            {
                if (w[i] < 0.002) continue;
                float L = i;
                if (i == 5)
                {
                    if (tw.y > 0.01) alb[i] += SampleA(uvA, L, dAx, dAy) * tw.y;
                    if (tw.x > 0.01) alb[i] += SampleA(uvX, L, dXx, dXy) * tw.x;
                    if (tw.z > 0.01) alb[i] += SampleA(uvZ, L, dZx, dZy) * tw.z;
                }
                else
                {
                    // the three corners' readings, blended by weight and the ground's own height (the higher stone or
                    // tuft wins at the seam, so no soft cross-fade shows the grid)
                    float4 c0 = SampleA(hx.uv[0], L, rot(hx.dx, hx.cs[0]), rot(hx.dy, hx.cs[0]));
                    float4 c1 = SampleA(hx.uv[1], L, rot(hx.dx, hx.cs[1]), rot(hx.dy, hx.cs[1]));
                    float4 c2 = SampleA(hx.uv[2], L, rot(hx.dx, hx.cs[2]), rot(hx.dy, hx.cs[2]));
                    float3 e = hx.w + float3(c0.a, c1.a, c2.a) * 0.6;
                    float3 q = max(e - max(e.x, max(e.y, e.z)) + 0.35, 0.0);
                    q /= (q.x + q.y + q.z);
                    hw[i] = q;
                    alb[i] = c0 * q.x + c1 * q.y + c2 * q.z;
                }
                s[i] = w[i] + alb[i].a * 0.45;
                top = max(top, s[i]);
            }

            float3 base = 0;
            float3 tilt = 0;
            float rough = 0, total = 0, hgt = 0;
            float3 grassTint = lerp(_LayerTint[0].rgb, _DarkGrassTint.rgb, smoothstep(2.0, 8.0, wpos.y));
            [unroll] for (int j = 0; j < 7; j++)
            {
                // Wet gravel, sand and silt share a wider blend than the dry terrain layers.
                float mixWidth = lerp(0.32, 0.16, smoothstep(0.3, 1.2, abs(wpos.y)));
                float b = max(s[j] - top + mixWidth, 0.0);
                if (b <= 0.0) continue;
                float L = j;
                float4 nm = 0;
                float3 t3 = 0;
                if (j == 5)
                {
                    if (tw.y > 0.01) { float4 q = SampleN(uvA, L, dAx, dAy); t3 += float3(q.r * 2 - 1, 0, q.g * 2 - 1) * tw.y; }
                    if (tw.x > 0.01) { float4 q = SampleN(uvX, L, dXx, dXy); t3 += float3(0, q.g * 2 - 1, q.r * 2 - 1) * tw.x; }
                    if (tw.z > 0.01) { float4 q = SampleN(uvZ, L, dZx, dZy); t3 += float3(q.r * 2 - 1, q.g * 2 - 1, 0) * tw.z; }
                }
                else
                {
                    // each corner's tilt turned back from its reading's turn into the world
                    float2 tsum = 0;
                    [unroll] for (int k = 0; k < 3; k++)
                    {
                        float wk = hw[j][k];
                        if (wk < 0.002) continue;
                        float4 q = SampleN(hx.uv[k], L, rot(hx.dx, hx.cs[k]), rot(hx.dy, hx.cs[k]));
                        tsum += rot(q.rg * 2.0 - 1.0, float2(hx.cs[k].x, -hx.cs[k].y)) * wk;
                    }
                    t3 = float3(tsum.x, 0, tsum.y);
                }
                float3 tint = j == 0 ? grassTint : _LayerTint[j].rgb;
                // the lake bed's pebbles also make the shore's gravel (_ShoreMix): above the waterline they keep the
                // photograph's own colours, not the dark underwater bed tint (dry shores and paths read as flat asphalt)
                if (j == 4) tint = lerp(tint, float3(1.05, 1.03, 1.0), smoothstep(0.12, 0.7, wpos.y));
                base += alb[j].rgb * tint * b;
                hgt += alb[j].a * b;
                tilt += t3 * b;
                rough += _LayerRough[j] * b;
                total += b;
            }
            total = max(total, 1e-4);
            base /= total;
            tilt /= total;
            rough /= total;
            hgt /= total;
            base *= lerp(0.8, 1.04, smoothstep(0.1, 0.75, hgt));

            float green = saturate(w[0] + w[1]);
            base *= lerp(0.86, 1.1, macro);
            base *= lerp(1.0, lerp(float3(1.06, 1.03, 0.86), float3(0.9, 1.0, 0.95), mid), green);
            float dry = smoothstep(0.52, 0.78, macro * 0.6 + fine * 0.25 + finer * 0.15) * w[0];
            float lush = smoothstep(0.55, 0.8, (1.0 - macro) * 0.55 + mid * 0.45) * w[0];
            base = lerp(base, base * float3(1.18, 1.02, 0.66), dry * 0.55);
            base = lerp(base, base * float3(0.78, 0.9, 0.74), lush * 0.5);
            float luma = dot(base, float3(0.299, 0.587, 0.114));
            base = lerp(base, luma, 0.22 * green);
            base *= lerp(1.0, float3(1.02, 0.95, 0.84), w[0]);
            float cobble = smoothstep(0.3, 0.7, IN.cobble + (fine - 0.5) * 0.35) * (1.0 - rock) * (1.0 - snow);
            if (cobble > 0.002)
                Cobbles(wpos.xz, cobble, mid, fine, base, tilt, rough);

            float height = wpos.y;
            float wet = 1.0 - smoothstep(-0.02, 0.38 + mid * 0.24, height + (fine - 0.5) * 0.16);
            base *= lerp(1.0, 0.6, wet);
            base = lerp(base, base * 0.3, saturate(-height / 7.0));
            rough = lerp(rough, 0.35, wet * smoothstep(-0.15, 0.05, height));
            float film = 0.0;
            if (abs(height) < 1.2)
            {
                float swell = water_height(wpos.xz);
                float above = height - swell;
                film = (1.0 - smoothstep(0.0, 0.08 + _WaterAmp * 0.6, above)) * smoothstep(-0.04, 0.0, above);
            }
            base *= 1.0 - 0.12 * film;
            rough = lerp(rough, 0.12, film);
            float driftAt = 0.16 + 0.05 * sin(wpos.x * 0.7 + mid * 6.0);
            float drift = smoothstep(0.035, 0.0, abs(height - driftAt)) * smoothstep(0.45, 0.65, finer) * (w[2] + w[4]);
            base = lerp(base, base * float3(0.42, 0.38, 0.32), saturate(drift) * 0.8);
            float rainWet = _Wetness * step(0.0, height) * (1.0 - snow);
            base *= 1.0 - 0.28 * rainWet;
            rough = lerp(rough, max(rough * 0.45, 0.2), rainWet);

            float3 pn = normalize(n + tilt * _Bump);
            // the world-space normal back into the mesh's tangent frame (the surface shader lights in that frame)
            float3 T = normalize(IN.wT - n * dot(IN.wT, n));
            float3 B = cross(n, T);
            o.Normal = normalize(float3(dot(pn, T), dot(pn, B), dot(pn, n)));

            if (height < -0.02)
            {
                float2 cuv = wpos.xz * 0.22;
                float c1 = tex2D(_Caustics, cuv + float2(_WaterTime * 0.03, _WaterTime * 0.02)).r;
                float c2 = tex2D(_Caustics, cuv * 1.3 - float2(_WaterTime * 0.025, _WaterTime * 0.035)).r;
                float caustic = smoothstep(0.55, 0.75, min(c1, c2)) * 0.8;
                o.Emission = float3(0.9, 1.0, 0.95) * caustic * exp(height * 0.6) * _Daylight * 0.35 * base;
            }

            float faraway = smoothstep(90.0, 280.0, distance(wpos, _WorldSpaceCameraPos));
            if (faraway > 0.0)
            {
                float cover = smoothstep(0.25, 0.65, macro * 0.55 + mid * 0.45);
                float3 canopy = lerp(float3(0.034, 0.055, 0.026), float3(0.07, 0.095, 0.04), mid * 0.7 + fine * 0.3);
                base = lerp(base, canopy, w[1] * faraway * lerp(0.65, 0.95, cover));
                float3 heath = lerp(float3(0.085, 0.095, 0.045), float3(0.15, 0.135, 0.075), macro * 0.6 + fine * 0.4);
                base = lerp(base, heath, w[0] * faraway * 0.6);
                float gully = smoothstep(0.55, 0.8, tex2D(_Noise, float2(wpos.x * 0.02, wpos.y * 0.004 + wpos.z * 0.02)).r);
                float3 stone = lerp(float3(0.16, 0.16, 0.15), float3(0.24, 0.235, 0.22), macro) * (1.0 - 0.45 * gully);
                base = lerp(base, stone, w[5] * faraway * 0.7);
                float scrub = smoothstep(0.5, 0.72, macro * 0.6 + fine * 0.4) * (1.0 - smoothstep(_RockLine + 4.0, _RockLine + 22.0, wpos.y));
                base = lerp(base, heath * 0.8, w[5] * faraway * scrub * 0.85);
                rough = lerp(rough, 0.95, faraway * (w[0] + w[1]));
            }

            o.Albedo = base;
            o.Smoothness = 1.0 - rough;
            o.Metallic = 0;
        }
        ENDCG
    }
    FallBack "Diffuse"
}
