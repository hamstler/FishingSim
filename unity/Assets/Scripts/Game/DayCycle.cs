using FishingSim.Core;
using UnityEngine;
using System.Collections.Generic;
using UnityEngine.Rendering;
using UnityEngine.Rendering.HighDefinition;

namespace FishingSim.Game
{
    /// <summary>
    /// Time of day and weather: moves the sun and the moon, colours the sky, the ambient light, the fog and the water's
    /// reflection (Core/DayClock: the day 06-18 lasts 40 real minutes, the night 20). The weather changes every few hours.
    /// </summary>
    public sealed class DayCycle : MonoBehaviour
    {
        public float Hour { get; set; } = 7f;
        public Weather Weather { get; private set; } = Weather.Clear;
        public float TimeScale { get; set; } = 1f;

        /// <summary>The smoke's golden-hour trial: a floor under the day's automatic exposure (EV100; NaN: none).</summary>
        public static float EvFloorTest = float.NaN;

        /// <summary>The sun, sky and fog change in steps of 1/StepsPerHour hours (2 game minutes in play; the marketing
        /// director's timelapse takes use finer steps so the shadows glide).</summary>
        public static float StepsPerHour = 30f;

        /// <summary>The weather stays as set (the marketing director's takes: no random change mid-shot).</summary>
        public bool HoldWeather { get; set; }
        public Material? Water { get; set; }

        /// <summary>0 by day .. 1 at night (lamps, windows).</summary>
        public float Night { get; private set; }

        /// <summary>Wind strength 0..1 (calm sunny days to rainy gusts), drifting slowly.</summary>
        public float Wind { get; private set; } = 0.25f;

        /// <summary>Smoke (perfhd, frozen comparisons): the wind as given, at once.</summary>
        internal void SetWindForTest(float wind)
        {
            Wind = wind;
            Shader.SetGlobalFloat("_FoliageWind", Mathf.Clamp01(Wind + _rain * 0.25f));
        }
        /// <summary>The rain falling now, eased 0..1 (the sound follows it).</summary>
        public float Rain => _rain;
        /// <summary>A lightning flash (Sound: the thunder follows after the distance's delay).</summary>
        public event System.Action? Lightning;

        /// <summary>The moon's phase (0 new .. 0.5 full .. 1), set from the profile's clock.</summary>
        public float MoonPhase { get; set; } = 0.35f;

        /// <summary>Moonlight on the water: the moon's illumination at night through the clouds (WorldState.MoonLight).</summary>
        public float MoonLight => FishingSim.Core.Methods.Moon.Illumination(MoonPhase) * Night
            * (Weather == Weather.Rain ? 0.15f : Weather == Weather.Cloudy ? 0.45f : 1f);

        /// <summary>The water's murk, 0 clear .. 1 thick with silt (WorldState.Murk, Core/Methods/Turbidity): rain stirs it
        /// up, it settles with an 8 game hour half-life. Drawn by the water (WaterLook); the bite rules keep the map's
        /// own clarity.</summary>
        public float Murk { get; set; }

        /// <summary>Game hours that passed in the last frame.</summary>
        public float LastStepHours { get; private set; }

        private Light _sun = null!, _moon = null!;
        private VolumetricClouds.CloudPresets _cloudPreset = (VolumetricClouds.CloudPresets)(-1);
        private float _cloud = 0.35f, _rain, _wetness;
        private float _nextWeather = 3f;
        private bool _started => Time.timeSinceLevelLoad > 1f;
        private readonly SystemRng _rng = new();

        private void Awake()
        {
            // HDRP: the sky, its clouds, the fog and the exposure are the global Volume's (HdLook); the lake reflects
            // HDRP's sky and screen-space reflections (the Built-in FS/Sky and WaterSky's cubemap are gone)
            HdLook.Ensure();
            _sun = MakeLight("Sun", 1f, LightShadows.Soft);
            _moon = MakeLight("Moon", 0.15f, LightShadows.None);
            _moon.color = new Color(0.55f, 0.65f, 0.9f);
            RenderSettings.sun = _sun;
            Shader.SetGlobalFloat("_GradeStrength", 1f);
            Settings.Changed += Invalidate;
        }

        private void OnDestroy() => Settings.Changed -= Invalidate;

        /// <summary>The graphics options changed: the fog and the mist are worked out again.</summary>
        private void Invalidate() => _applied = (float.NaN, 0f, 0f);

        private Light MakeLight(string name, float intensity, LightShadows shadows)
        {
            var go = new GameObject(name);
            go.transform.SetParent(transform, false);
            var l = go.AddComponent<Light>();
            l.type = LightType.Directional;
            HdLook.Light(l);
            l.lightUnit = LightUnit.Lux;
            l.intensity = intensity;
            l.shadows = shadows;
            l.shadowStrength = 0.85f;
            l.shadowBias = 0.04f;
            l.shadowNormalBias = 0.3f;
            return l;
        }

        public DayPeriod Period =>
            Hour < 4.5f || Hour >= 21f ? DayPeriod.Night : Hour < 7f || Hour >= 18.5f ? DayPeriod.Twilight : DayPeriod.Day;

        /// <summary>Daylight on the water, 0 at night .. 1 bright midday (Core's method rules).</summary>
        public float Light => FishingSim.Core.Methods.Method.LightLevel(Hour, Weather);

        public void SetWeather(Weather w)
        {
            Weather = w;
            if (!_started)
                _cloud = w switch { Weather.Clear => 0.05f, Weather.Cloudy => 0.65f, _ => 1f };
        }

        /// <summary>The weather at once, without easing (clouds, rain, wetness and wind at their targets): screenshots.</summary>
        public void SetWeatherNow(Weather w)
        {
            Weather = w;
            _cloud = w switch { Weather.Clear => 0.05f, Weather.Cloudy => 0.65f, _ => 1f };
            _rain = w == Weather.Rain ? 1f : 0f;
            _wetness = _rain;
            Murk = w == Weather.Rain ? 0.5f : 0f;
            Wind = w switch { Weather.Clear => 0.2f, Weather.Cloudy => 0.45f, _ => 0.7f };
            Shader.SetGlobalFloat("_Wetness", _wetness);
            if (_rainRenderer != null)
                _rainRenderer.enabled = _rain > 0.02f;
            _applied = (float.NaN, 0f, 0f);
        }

        private void Update()
        {
            float dt = Time.deltaTime;
            float before = Hour;
            Hour = DayClock.Advance(Hour, dt, TimeScale);
            LastStepHours = Hour >= before ? Hour - before : Hour + 24f - before;
            Murk = FishingSim.Core.Methods.Turbidity.Step(Murk, LastStepHours, Weather);
            if (Hour < before)
                _nextWeather -= 24f;
            if (!HoldWeather && Hour >= _nextWeather)
            {
                float r = _rng.NextFloat();
                SetWeather(r < 0.5f ? Weather.Clear : r < 0.82f ? Weather.Cloudy : Weather.Rain);
                _nextWeather = Hour + 2f + _rng.NextFloat() * 4f;
            }
            // WorldState's targets, eased like SkyController
            float cloudTarget = Weather switch { Weather.Clear => 0.05f, Weather.Cloudy => 0.65f, _ => 1f };
            _cloud = Mathf.MoveTowards(_cloud, cloudTarget, 0.25f * dt);
            _rain = Mathf.MoveTowards(_rain, Weather == Weather.Rain ? 1f : 0f, 0.3f * dt);
            float windTarget = (Weather switch { Weather.Clear => 0.2f, Weather.Cloudy => 0.45f, _ => 0.7f }) + 0.15f * Mathf.Sin(Time.time * 0.05f);
            Wind = Mathf.MoveTowards(Wind, Mathf.Clamp01(windTarget), dt * 0.2f);
            _cloudTime += dt * (1f + Wind * 4f);
            Shader.SetGlobalFloat("_CloudDrift", _cloudTime);
            Waves.Push(dt);
            // the ground soaks in about two minutes of rain and dries in about ten (LakeBed.Wetness)
            _wetness = Mathf.MoveTowards(_wetness, Weather == Weather.Rain ? 1f : 0f, dt * (Weather == Weather.Rain ? 1f / 120f : 1f / 600f));
            Shader.SetGlobalFloat("_Wetness", _wetness);
            Shader.SetGlobalFloat("_FoliageWind", Mathf.Clamp01(Wind + _rain * 0.25f));
            Shader.SetGlobalFloat("_FoliageTime", Time.time);
            Storm(dt);
            HdLook.Tick();
            // the sun, sky and fog change in steps (2 game minutes or a noticeable change of the weather)
            var state = (Mathf.Floor(Hour * StepsPerHour) / StepsPerHour, Mathf.Round(_cloud * 50f) / 50f, Mathf.Round(_rain * 50f) / 50f);
            if (!state.Equals(_applied))
                Apply();
            else
                ExposureFloor();
            _rainMat?.SetFloat("_Shown", _rain > 0.02f ? Mathf.Clamp(_rain, 0.05f, 1f) : 0f);
            if (_rainRenderer != null)
                _rainRenderer.enabled = _rain > 0.02f;
            if (_rainRenderer != null && Camera.main != null)
                _rainRenderer.transform.position = Camera.main.transform.position;
        }

        private (float, float, float) _applied = (float.NaN, 0f, 0f);

        // the exposure band Apply worked out, the sun's elevation (sine) and its direction on the ground
        private float _evMinBase = -4f, _evMaxBase = 16f, _evEl = 1f;
        private Vector3 _evSunFlat = Vector3.forward;

        /// <summary>The camera the exposure's floor follows (null: Camera.main; the smoke's own cameras set it).</summary>
        public static Camera? ExposureCamera;

        /// <summary>
        /// A floor under the automatic exposure while the sun is low (Dostęp on the round of 0.22.3, the smoke golden:
        /// at 17.2 h the sunlit angler came out 2.7x as bright as at noon, EV 8.9 against 12-13, the meter reading the
        /// shaded land; at 18.6 h, the sun 9 deg under the horizon, the view towards the bright western sky was metered on
        /// the dark ground at the night band's floor, EV -2.8, and 75-80 % of the frame clipped white). Golden hour: up to
        /// EV 10.3 as the sun stands 12 deg up, none from 24 deg; dusk: looking towards where the sun went down the eye takes
        /// the sky's light (up to EV 2.8 at 9 deg down, less under clouds, none from 13 deg down), looking away the night
        /// band's own floor stays, so the side turned from the west is dark, not black. Set every frame (the camera turns);
        /// a volume parameter, no sky re-bake.
        /// </summary>
        private void ExposureFloor()
        {
            float el = _evEl, floor = float.NegativeInfinity;
            if (el > 0f && el < 0.4f)
                floor = Mathf.Lerp(6f, 10.3f, Mathf.InverseLerp(0f, 0.2f, el)) - 20f * Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(0.25f, 0.4f, el));
            else if (el <= 0f && el > -0.22f)
            {
                var cam = ExposureCamera != null && ExposureCamera.enabled ? ExposureCamera : Camera.main;
                float facing = 0.5f;
                if (cam != null)
                {
                    var f = cam.transform.forward;
                    f.y = 0f;
                    if (f.sqrMagnitude > 1e-6f)
                        facing = Vector3.Dot(f.normalized, _evSunFlat);
                }
                float towards = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(-0.2f, 0.7f, facing));
                float deep = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(-0.22f, -0.156f, el));
                float atEl = Mathf.Lerp(2.8f, 6f, Mathf.InverseLerp(-0.156f, 0f, el)) - 0.5f * _cloud;
                floor = Mathf.Lerp(_evMinBase, atEl, towards * deep);
            }
            if (!float.IsNaN(EvFloorTest) && el > -0.25f)
                floor = EvFloorTest;
            float min = Mathf.Max(_evMinBase, floor);
            HdLook.Exposure.limitMin.Override(min);
            HdLook.Exposure.limitMax.Override(Mathf.Max(_evMaxBase, min + 0.5f));
        }
        private float _cloudTime, _flash, _nextFlash = 20f;
        private Light? _lightning;
        private Material? _rainMat, _mistMat;
        private MeshRenderer? _rainRenderer, _mistRenderer;

        // ---------------------------------------------------------------- SkyController's formulas
        private static readonly (float Hour, Color Top, Color Horizon)[] Keys =
        {
            (0f, new Color(0.02f, 0.03f, 0.08f), new Color(0.05f, 0.07f, 0.15f)),
            (5f, new Color(0.04f, 0.06f, 0.16f), new Color(0.10f, 0.12f, 0.25f)),
            (6f, new Color(0.20f, 0.30f, 0.55f), new Color(0.90f, 0.55f, 0.40f)),
            (7.5f, new Color(0.30f, 0.52f, 0.85f), new Color(0.85f, 0.80f, 0.70f)),
            (12f, new Color(0.25f, 0.50f, 0.90f), new Color(0.70f, 0.82f, 0.95f)),
            (17f, new Color(0.30f, 0.50f, 0.85f), new Color(0.85f, 0.80f, 0.70f)),
            (19f, new Color(0.25f, 0.30f, 0.55f), new Color(0.95f, 0.52f, 0.32f)),
            (20.5f, new Color(0.06f, 0.08f, 0.20f), new Color(0.35f, 0.20f, 0.25f)),
            (22f, new Color(0.02f, 0.03f, 0.08f), new Color(0.05f, 0.07f, 0.15f)),
            (24f, new Color(0.02f, 0.03f, 0.08f), new Color(0.05f, 0.07f, 0.15f)),
        };

        private static (Color Top, Color Horizon) SampleSky(float hour)
        {
            for (int i = 0; i < Keys.Length - 1; i++)
                if (hour >= Keys[i].Hour && hour <= Keys[i + 1].Hour)
                {
                    float t = Mathf.InverseLerp(Keys[i].Hour, Keys[i + 1].Hour, hour);
                    return (Color.Lerp(Keys[i].Top, Keys[i + 1].Top, t), Color.Lerp(Keys[i].Horizon, Keys[i + 1].Horizon, t));
                }
            return (Keys[0].Top, Keys[0].Horizon);
        }

        public static Color SunColour(float elevation)
        {
            var horizon = new Color(1f, 0.42f, 0.18f);
            var golden = new Color(1f, 0.74f, 0.46f);
            var noon = new Color(1f, 0.97f, 0.92f);
            float e = Mathf.Clamp01(elevation);
            return e < 0.18f ? Color.Lerp(horizon, golden, e / 0.18f) : Color.Lerp(golden, noon, Mathf.Clamp01((e - 0.18f) / 0.35f));
        }

        public static float TwilightAt(float el) => Mathf.Clamp01((el + 0.18f) / 0.16f) * (1f - Mathf.Clamp01((el - 0.02f) / 0.1f));

        private static float Bump(float hour, float centre, float width)
        {
            float d = (hour - centre) / width;
            return Mathf.Exp(-d * d);
        }

        public static float MistAt(float hour, float wind, float rain) =>
            (Bump(hour, 6.5f, 1.2f) + 0.45f * Bump(hour, 19.3f, 0.9f)) * Mathf.Clamp01(1f - wind * 1.1f) * (1f - rain * 0.5f);

        /// <summary>Godot's light direction: rotation (-elevation, -30 deg, 0), shining along its -Z.</summary>
        private static Vector3 LightTravel(float elDeg, float yawDeg)
        {
            float e = elDeg * Mathf.Deg2Rad, y = yawDeg * Mathf.Deg2Rad;
            var f = new Vector3(0f, -Mathf.Sin(e), -Mathf.Cos(e));
            return new Vector3(f.x * Mathf.Cos(y) + f.z * Mathf.Sin(y), f.y, -f.x * Mathf.Sin(y) + f.z * Mathf.Cos(y));
        }

        private float _exposureHour = float.NaN;

        public void Apply()
        {
            float hour = Mathf.Floor(Hour * StepsPerHour) / StepsPerHour;
            // a jump of the clock (sleep, the smoke's times of day): the eye adapts at once
            // (its own last hour: SetWeatherNow clears _applied, and the smoke sets the weather before every view)
            if (!float.IsNaN(_exposureHour) && Mathf.Abs(Mathf.DeltaAngle(_exposureHour * 15f, hour * 15f)) > 0.25f * 15f)
                HdLook.SnapExposure();
            _exposureHour = hour;
            _applied = (hour, Mathf.Round(_cloud * 50f) / 50f, Mathf.Round(_rain * 50f) / 50f);
            float el = Mathf.Sin((hour - 6f) / 24f * Mathf.PI * 2f);
            float elDeg = Mathf.Asin(Mathf.Clamp(el, -1f, 1f)) * Mathf.Rad2Deg;
            float day = Mathf.Clamp01(el * 2.2f + 0.25f);
            Night = 1f - day;
            var (top, hor) = SampleSky(hour);
            var grey = new Color(0.55f, 0.58f, 0.62f) * Mathf.Lerp(0.12f, 1f, day);
            hor = Color.Lerp(hor, grey * 1.05f, _cloud * 0.85f);
            top = Color.Lerp(top, grey, _cloud * 0.8f);
            float night = Mathf.Clamp01(-el * 3f);
            float cover = Mathf.Clamp01(0.22f + _cloud * 0.78f);
            float twilight = TwilightAt(el) * (1f - _cloud * 0.7f);
            var sunTravel = LightTravel(Mathf.Max(elDeg, -4f), -30f);
            var sunDir = -sunTravel;
            var flat = LightTravel(0f, -30f);
            var sunColour = SunColour(el);

            // the Built-in game's sun strength (1.9 at a clear noon), still what the water's glow and the line's glint read
            float sunStrength = 1.9f * day * (1f - _cloud * 0.65f);
            // HDRP: the sun in lux, white: the physically based sky reddens and dims it through the air and hides it
            // under the horizon (twilight comes from the sky), the clouds' cover dims it here
            _sun.transform.rotation = Quaternion.LookRotation(sunTravel);
            _sun.color = Color.white;
            _sun.intensity = HdLook.SunLux * (1f - _cloud * 0.65f);
            _sun.enabled = el > -0.25f;
            _sun.shadows = _cloud < 0.75f && el > -0.02f ? LightShadows.Soft : LightShadows.None;
            // the moon opposite the sun, above the horizon (HDRP's sky hides a light below it; the Built-in game lit the
            // night mostly with its ambient colours, which HDRP does not use)
            _moon.transform.rotation = Quaternion.LookRotation(LightTravel(Mathf.Max(-elDeg, 12f), 150f));
            _moon.color = new Color(0.58f, 0.68f, 1f);
            float moonStrength = 0.5f * (0.3f + 0.8f * FishingSim.Core.Methods.Moon.Illumination(MoonPhase)) * Mathf.Clamp01(-el * 2.5f) * (1f - _cloud * 0.4f);   // (clouds scatter it rather than stop it)
            _moon.intensity = moonStrength * HdLook.MoonLuxPerUnit;
            _moon.enabled = moonStrength > 0.001f;

            // the clouds by the weather (a preset as the cover crosses a third / two thirds), the haze thicker in grey weather
            var preset = cover < 0.45f ? VolumetricClouds.CloudPresets.Sparse : cover < 0.8f ? VolumetricClouds.CloudPresets.Cloudy : VolumetricClouds.CloudPresets.Overcast;
            if (preset != _cloudPreset)
            {
                _cloudPreset = preset;
                HdLook.Clouds.cloudPreset = preset;
            }
            HdLook.Sky.aerosolDensity.Override(Mathf.Lerp(0.15f, 0.3f, _cloud) + 0.2f * _rain);
            // the night a little lighter (the user: one should see something), like the Built-in _SceneExposure
            HdLook.Exposure.compensation.Override(Mathf.Lerp(2.3f, 1.7f, day));   // the Built-in game's brightness (smoke frames' means)
            // the night's exposure held in a narrow band (HdLook.NightEvMin/Max), opening to the day's as the sun rises:
            // the eye stays adapted to the moonlight whichever way the angler looks; fully open until the sun is 1 degree
            // down (the sunset keeps its own exposure), the night's from 11.5 degrees down (nautical dusk)
            float bandDay = Mathf.SmoothStep(0f, 1f, Mathf.InverseLerp(-0.2f, -0.02f, el));
            // under clouds the band opens further (Codex on 0.22.1: a cloudy evening went from bright to nearly black in
            // five seconds standing still at 19:20: the moon dimmed by the cover and the clear night's floor held the eye)
            float evMin = Mathf.Lerp(HdLook.NightEvMin - HdLook.NightCloudEv * _cloud, -4f, bandDay);
            float evMax = Mathf.Lerp(HdLook.NightEvMax - HdLook.NightCloudEv * 0.8f * _cloud, 16f, bandDay);
            _evMinBase = evMin;
            _evMaxBase = evMax;
            _evEl = el;
            _evSunFlat = new Vector3(-sunTravel.x, 0f, -sunTravel.z).normalized;
            ExposureFloor();

            // ambient: a cool fixed colour mixed with the sky by day (AmbientLightSkyContribution)
            float golden = Mathf.Clamp01(1f - Mathf.Abs(el - 0.12f) / 0.16f) * (1f - _cloud * 0.8f);
            float energy = Mathf.Lerp(0.98f, 0.72f, day) * (1f - 0.18f * golden);   // nights a little lighter (the user: one should see something)
            var fixedAmb = Color.Lerp(new Color(0.36f, 0.45f, 0.66f), new Color(0.3f, 0.42f, 0.7f), golden);
            float skyShare = Mathf.Lerp(0.35f, 1f, day);
            var skyTop = Color.Lerp(top, grey, cover * 0.6f) * Mathf.Lerp(0.15f, 1f, day);
            var skyHor = hor * Mathf.Lerp(0.15f, 1f, day);
            // (the Built-in ambient and fog are kept for anything that still reads RenderSettings; HDRP lights from its sky)
            RenderSettings.ambientMode = AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = Color.Lerp(fixedAmb, skyTop, skyShare) * energy;
            RenderSettings.ambientEquatorColor = Color.Lerp(fixedAmb, skyHor, skyShare) * energy * 0.85f;
            RenderSettings.ambientGroundColor = Color.Lerp(fixedAmb * 0.5f, new Color(0.22f, 0.2f, 0.15f), skyShare) * energy * 0.6f;
            // the sky's reflection (the default reflection cubemap is the daytime sky, never re-captured): dimmed with the
            // daylight, else at night every glossy or grazing surface (leaves' edges, a lacquered blank) shone white
            RenderSettings.reflectionIntensity = Mathf.Lerp(0.06f, 1f, day * day) * (1f - 0.35f * _cloud);
            // light shafts: weak by day, strong at the golden hour, more in the morning mist (ShaftStrength x golden)
            Shader.SetGlobalFloat("_ShaftStrength", el > -0.02f ? (Mathf.Lerp(0.05f, 0.25f, Mathf.Clamp01(el * 3f)) + 0.6f * golden * (0.4f + 0.6f * MistAt(hour, Wind, _rain))) * (1f - _cloud * 0.8f) : 0f);
            Shader.SetGlobalFloat("_SceneExposure", Mathf.Lerp(2.5f, 1.05f, day) + 0.12f * golden);

            // fog: haze lit by the sky; denser with cloud, rain and the morning mist
            float mist = MistAt(hour, Wind, _rain);
            float hazeLight = Mathf.Clamp(day + 0.3f * twilight, 0.09f, 1f);
            float fogFactor = Settings.FogFactor;
            RenderSettings.fog = fogFactor > 0f;
            RenderSettings.fogMode = FogMode.Exponential;
            // (Godot: density 0.0016 with aerial perspective 0.75, which blends the far land towards the sky's darker blue
            // above the horizon, not its pale band: the mountains kept their brown slopes. Faded to the pale horizon here
            // they went bleached beige, so the clear-day haze is thinner and a deeper blue-grey.)
            // (thinner under a grey sky than it was: the loading pictures' overcast lakes show their far shores and hills)
            float density = (Mathf.Lerp(0.0009f, 0.0015f, _cloud) + _rain * 0.006f + 0.0006f * mist) * fogFactor;
            bool heightFog = Settings.VolumetricFog && fogFactor > 0f;
            // with the height fog the flat haze keeps only the far aerial look; the rest lies low over the water and in
            // the hollows (PostFx: exponential height fog, the sun scattered forwards through it)
            RenderSettings.fogDensity = heightFog ? density * 0.25f : density;
            var haze = Color.Lerp(Color.Lerp(hor, new Color(0.42f, 0.53f, 0.63f), 0.55f), sunColour * 0.85f, 0.2f * golden);
            RenderSettings.fogColor = Color.Lerp(haze * 0.82f, haze, _cloud) * hazeLight;
            // under a grey sky the haze is a neutral grey (the blue haze stood apart from the grey sky above the hills)
            float fogGrey = RenderSettings.fogColor.grayscale;
            RenderSettings.fogColor = Color.Lerp(RenderSettings.fogColor, new Color(fogGrey * 0.98f, fogGrey, fogGrey * 1.03f), Mathf.Clamp01(_cloud * 1.1f - 0.2f) * 0.8f);

            // HDRP's fog: the same density as a mean free path, the morning mist as a low ceiling (the "height fog"
            // option is HDRP's volumetric fog)
            HdLook.Fog.enabled.Override(fogFactor > 0f);
            // the Built-in height fog's thick low layer (0.022 x mist at the water) as HDRP's fog near the ground, thinning
            // upwards over a few metres while the mist lasts (the far haze then mostly from the sky's aerosols)
            float ground = density + 0.011f * mist * fogFactor;
            HdLook.Fog.meanFreePath.Override(1f / Mathf.Max(ground, 1e-5f));
            HdLook.Fog.maximumHeight.Override(Mathf.Lerp(150f, 10f, Mathf.Sqrt(mist)));
            Shader.SetGlobalColor("_FSFogColor", RenderSettings.fogColor.linear);
            Shader.SetGlobalFloat("_HFOn", heightFog ? 1f : 0f);
            if (heightFog)
            {
                // density at the water level (y 0) and how fast it thins upwards: the morning mist is a thick low layer
                Shader.SetGlobalVector("_HFParams", new Vector4(density * 0.5f + 0.022f * mist * fogFactor, Mathf.Lerp(0.04f, 0.32f, mist), 0f, 0f));
                Shader.SetGlobalColor("_HFColor", RenderSettings.fogColor.linear);
                float sunScatter = el > -0.05f ? (0.035f + 0.05f * mist + 0.04f * golden) * (1f - _cloud * 0.75f) * (1f - _rain * 0.6f) : 0f;
                Shader.SetGlobalColor("_HFSun", sunColour.linear * sunStrength * sunScatter);
            }

            // mist banks (dawn mist glows with the low sun; at dusk it goes blue-grey)
            if (_mistMat != null && _mistRenderer != null)
            {
                float shown = Mathf.Round(mist * 40f) / 40f;
                _mistRenderer.enabled = shown > 0.02f && fogFactor > 0f;
                _mistMat.SetFloat("_Density", shown * 0.9f);
                _mistMat.SetColor("_MistColor", Color.Lerp(SunColour(Mathf.Clamp01(el)), new Color(0.75f, 0.8f, 0.86f), 0.6f) * Mathf.Clamp(0.18f + el * 2.2f, 0.18f, 0.85f));
            }

            // the post's warm grade fades under a grey sky (it turned overcast beige); the sky's horizon melts into the
            // fog's colour, thin on clear days, high and full under cloud and in rain (the far hills fade into it)
            Shader.SetGlobalFloat("_GradeStrength", Mathf.Lerp(1f, 0.3f, Mathf.Clamp01(_cloud * 1.2f - 0.15f)));
            Shader.SetGlobalFloat("_SkyFogBlend", Mathf.Lerp(0.35f, 1f, Mathf.Clamp01(_cloud * 1.3f - 0.2f)));
            Shader.SetGlobalFloat("_SkyFogHeight", Mathf.Lerp(0.08f, 0.4f, _cloud) + 0.2f * _rain);
            Shader.SetGlobalColor("_SkyTop", Color.Lerp(top, grey, cover * 0.6f) * Mathf.Lerp(0.15f, 1f, day));
            Shader.SetGlobalColor("_SkyHorizon", hor * hazeLight);
            Shader.SetGlobalVector("_SunDirection", sunDir);
            Shader.SetGlobalColor("_SunTint", sunColour * sunStrength);
            Shader.SetGlobalColor("_FSSunLight", sunColour.linear * sunStrength);
            Shader.SetGlobalFloat("_Daylight", Mathf.Clamp01(day * (1f - _cloud * 0.5f)));
            Waves.Wind = Mathf.Clamp01(Wind + _rain * 0.25f);
            if (Water != null)
            {
                Water.SetFloat("_Wind", Waves.Wind);
                Water.SetFloat("_Rain", _rain);
            }
        }

        /// <summary>A storm (rain > 0.7, wind > 0.6): lightning every 15-60 s, two quick pulses of a cold light.</summary>
        private void Storm(float dt)
        {
            bool storm = _rain > 0.7f && Wind > 0.6f;
            if (storm)
            {
                _nextFlash -= dt;
                if (_nextFlash <= 0f)
                {
                    _flash = 0.45f;
                    Lightning?.Invoke();
                    _nextFlash = 15f + _rng.NextFloat() * 45f;
                }
            }
            if (_flash > 0f || (_lightning != null && _lightning.intensity > 0f))
            {
                if (_lightning == null)
                {
                    _lightning = MakeLight("Lightning", 0f, LightShadows.None);
                    HdLook.Light(_lightning).interactsWithSky = false;
                    _lightning.color = new Color(0.82f, 0.86f, 1f);
                    _lightning.transform.rotation = Quaternion.Euler(70f, 30f, 0f);
                }
                _flash = Mathf.Max(0f, _flash - dt);
                float t = 0.45f - _flash;
                float pulse = t < 0.08f ? 1f : t < 0.16f ? 0.15f : t < 0.26f ? 0.8f : Mathf.Max(0f, 1f - (t - 0.26f) * 5f) * 0.5f;
                _lightning.intensity = _flash > 0f ? 3.5f * pulse * HdLook.SunLux / 1.9f * 0.3f : 0f;
            }
        }

        /// <summary>
        /// The rain and the mist banks drawn whatever the weather (the loading screen's warm-up render: their shaders
        /// are made before play), then back as the weather has them.
        /// </summary>
        public void ShowEffects(bool on)
        {
            if (_rainRenderer != null)
            {
                _rainRenderer.enabled = on || _rain > 0.02f;
                _rainMat?.SetFloat("_Shown", on ? Mathf.Max(_rain, 0.25f) : _rain > 0.02f ? Mathf.Clamp(_rain, 0.05f, 1f) : 0f);
            }
            if (_mistRenderer != null && on)
                _mistRenderer.enabled = true;
            if (!on)
                _applied = (float.NaN, 0f, 0f);
        }

        /// <summary>Rain (16000 thin streaks) and the mist banks over the map; made once.</summary>
        public void BuildEffects(Lake lake)
        {
            if (_rainRenderer == null)
            {
                const int drops = 16000;
                var v = new Vector3[drops * 4];
                var uv = new Vector2[drops * 4];
                var uv2 = new Vector4[drops * 4];
                var tri = new int[drops * 6];
                var rng = new System.Random(77);
                Vector2[] corners = { new(-0.5f, -0.5f), new(0.5f, -0.5f), new(0.5f, 0.5f), new(-0.5f, 0.5f) };
                for (int i = 0; i < drops; i++)
                {
                    var place = new Vector4((float)rng.NextDouble(), (float)rng.NextDouble(), (float)rng.NextDouble(), (float)rng.NextDouble());
                    for (int c = 0; c < 4; c++)
                    {
                        uv[i * 4 + c] = corners[c];
                        uv2[i * 4 + c] = place;
                    }
                    tri[i * 6] = i * 4; tri[i * 6 + 1] = i * 4 + 1; tri[i * 6 + 2] = i * 4 + 2;
                    tri[i * 6 + 3] = i * 4; tri[i * 6 + 4] = i * 4 + 2; tri[i * 6 + 5] = i * 4 + 3;
                }
                var mesh = new Mesh { name = "Rain", indexFormat = IndexFormat.UInt32 };
                mesh.vertices = v;
                mesh.uv = uv;
                mesh.SetUVs(1, uv2);
                mesh.triangles = tri;
                mesh.bounds = new Bounds(Vector3.zero, new Vector3(1e5f, 1e5f, 1e5f));
                var go = new GameObject("Rain");
                go.transform.SetParent(transform, false);
                go.AddComponent<MeshFilter>().sharedMesh = mesh;
                _rainRenderer = go.AddComponent<MeshRenderer>();
                _rainRenderer.shadowCastingMode = ShadowCastingMode.Off;
                _rainRenderer.receiveShadows = false;
                _rainMat = HdLook.Ready(new Material(Shader.Find("FS/Rain")) { name = "Rain" });
                _rainRenderer.sharedMaterial = _rainMat;
                _rainRenderer.enabled = false;
            }
            if (_mistRenderer == null)
            {
                var v = new List<Vector3>();
                var uv2 = new List<Vector2>();
                var tri = new List<int>();
                for (int i = 0; i < 5; i++)
                {
                    float y = 0.1f + i * 0.32f;
                    int s = v.Count;
                    v.Add(new Vector3(-.5f, y, -.5f)); v.Add(new Vector3(.5f, y, -.5f));
                    v.Add(new Vector3(.5f, y, .5f)); v.Add(new Vector3(-.5f, y, .5f));
                    for (int c = 0; c < 4; c++)
                        uv2.Add(new Vector2(i / 4f, 0f));
                    tri.AddRange(new[] { s, s + 2, s + 1, s, s + 3, s + 2 });
                }
                var mesh = new Mesh { name = "MistBanks" };
                mesh.SetVertices(v);
                mesh.SetUVs(1, uv2);
                mesh.SetTriangles(tri, 0);
                mesh.RecalculateBounds();
                var go = new GameObject("MistBanks");
                go.transform.SetParent(transform, false);
                go.AddComponent<MeshFilter>().sharedMesh = mesh;
                _mistRenderer = go.AddComponent<MeshRenderer>();
                _mistRenderer.shadowCastingMode = ShadowCastingMode.Off;
                _mistRenderer.receiveShadows = false;
                _mistMat = HdLook.Ready(new Material(Shader.Find("FS/Mist")) { name = "Mist" });
                _mistMat.SetTexture("_Noise", ProcTextures.NoiseField);
                _mistRenderer.sharedMaterial = _mistMat;
                _mistRenderer.enabled = false;
            }
            var mist = _mistRenderer.transform;
            mist.localPosition = new Vector3((lake.XMin + lake.XMax) / 2f, 0f, (lake.ZMin + lake.ZMax) / 2f);
            mist.localScale = new Vector3(lake.Width + 120f, 1f, lake.Length + 120f);
            _applied = (float.NaN, 0f, 0f);
        }
    }
}
