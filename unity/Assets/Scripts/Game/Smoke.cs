using System.Linq;
using System;
using System.Collections;
using System.Collections.Generic;
using System.Text;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// An automated check run by CI on the Linux build (FISHSIM_SMOKE=1): waits for the map, looks at a frame (mean
    /// colour, share of magenta = a shader that failed), fishes a few times through the real code (cast, bite, strike,
    /// reel until the fight ends) and prints SMOKE lines, a small JPEG of the frame in base64, then quits (exit 0 on
    /// success, 1 on failure).
    /// </summary>
    public sealed partial class Smoke : MonoBehaviour
    {
        public Func<bool> Ready { get; set; } = () => false;
        public Action EnterPlay { get; set; } = () => { };
        public Action<int> InventoryForShot { get; set; } = _ => { };
        public Action<int> LoadMap { get; set; } = _ => { };
        public int Locations { get; set; }
        public Fishing Rod { get; set; } = null!;
        public Player Player { get; set; } = null!;
        public DayCycle Day { get; set; } = null!;
        public Boat Boat { get; set; } = null!;
        /// <summary>Opens (true) or closes the F1 card (the view3 part's photo of it).</summary>
        public Action<bool> Help { get; set; } = _ => { };

        public static bool Enabled => Environment.GetEnvironmentVariable("FISHSIM_SMOKE") == "1";

        /// <summary>FISHSIM_SMOKE_DIR=folder: every shot is also saved there as a full-size PNG (local test runs).</summary>
        internal static void SaveFull(Texture2D shot, string name)
        {
            string? dir = Environment.GetEnvironmentVariable("FISHSIM_SMOKE_DIR");
            if (string.IsNullOrEmpty(dir))
                return;
            try
            {
                System.IO.Directory.CreateDirectory(dir);
                System.IO.File.WriteAllBytes(System.IO.Path.Combine(dir, name + ".png"), shot.EncodeToPNG());
                Debug.Log($"SMOKE PNG {System.IO.Path.Combine(dir, name + ".png")}");
            }
            catch (Exception e)
            {
                Debug.Log($"SMOKE PNG failed: {e.Message}");
            }
        }

        /// <summary>How long the run may take (a part that reloads the map several times raises it).</summary>
        private static float WatchdogSeconds = 900f;

        /// <summary>A watchdog: an exception inside the coroutine stops it silently, and the game must still quit.</summary>
        private void Update()
        {
            if (Time.realtimeSinceStartup > WatchdogSeconds)
            {
                Debug.Log($"SMOKE FAIL: still running after {WatchdogSeconds:0} s (the test coroutine stopped?)");
                Application.Quit(1);
            }
        }

        /// <summary>FISHSIM_SMOKE_ONLY: the parts to run (comma separated), null = the full run.</summary>
        private static readonly string[]? Only = Environment.GetEnvironmentVariable("FISHSIM_SMOKE_ONLY") is { Length: > 0 } only
            ? only.Split(new[] { ',', ' ' }, StringSplitOptions.RemoveEmptyEntries)
            : null;

        /// <summary>
        /// Before view3 and anglers in a run of several parts: the rod back to idle in the angler's hands, no smoke
        /// input held, the player's own view (the gear parts before them left the rod mid-cast, in third person).
        /// </summary>
        private IEnumerator ResetForPart()
        {
            Rod.SmokeReel = false;
            Rod.SmokeCharge = false;
            Rod.SmokeLift = false;
            Rod.SmokeNoBites = false;
            Rod.Reset();
            Player.SetThirdPerson(false);
            Player.Place(Player.World.Lake.StartPoint, 180f);
            for (int i = 0; i < 30; i++)
                yield return null;
            Debug.Log($"SMOKE part reset: rod {Rod.State}, tackle ready {Rod.SmokeTackleReady}, third person {Player.ThirdPerson}");
        }

        private IEnumerator Start()
        {
            float started = Time.realtimeSinceStartup;
            // software rendering on CI is slow: lowest quality and a short view keep the frames coming
            // (on a real graphics card: FISHSIM_SMOKE_QUALITY=0..4 and FISHSIM_SMOKE_VIEW=0..2)
            Settings.Quality = int.TryParse(Environment.GetEnvironmentVariable("FISHSIM_SMOKE_QUALITY"), out int q) ? Mathf.Clamp(q, 0, Settings.MaxQuality) : 0;
            Settings.View = int.TryParse(Environment.GetEnvironmentVariable("FISHSIM_SMOKE_VIEW"), out int v) ? Mathf.Clamp(v, 0, 2) : 0;
            Settings.Apply(Player.Camera);
            Debug.Log($"SMOKE app {Application.companyName} / {Application.productName} {Application.version}, data {Application.persistentDataPath}, gpu {SystemInfo.graphicsDeviceName} ({SystemInfo.graphicsDeviceType})");
            bool ok = true;
            // FISHSIM_SMOKE_LOAD_S: seconds the map may take to load (240 by default)
            float loadLimit = float.TryParse(Environment.GetEnvironmentVariable("FISHSIM_SMOKE_LOAD_S"), out float ls) ? Mathf.Max(30f, ls) : 240f;
            while (!Ready())
            {
                if (Time.realtimeSinceStartup - started > loadLimit)
                {
                    Debug.Log($"SMOKE FAIL: the map did not load in {loadLimit:0} s");
                    Application.Quit(1);
                    yield break;
                }
                yield return null;
            }
            Debug.Log($"SMOKE map loaded in {Time.realtimeSinceStartup - started:0.0} s");
            // FISHSIM_SMOKE_ONLY=trees,plants,...: only the parts the work at hand needs (the full run takes ~10 min and
            // forces High quality for its interface shots); the requested quality and view are kept
            if (Only != null)
            {
                EnterPlay();
                foreach (var part in Only)
                {
                    Debug.Log($"SMOKE part {part}");
                    switch (part)
                    {
                        case "trees": yield return TreeShots(); break;
                        case "vegetation": yield return VegetationShots(); break;
                        case "plants": yield return PlantShots(); break;
                        case "landing": yield return LandingChecks(); break;
                        case "reeds": yield return ReedShots(); break;
                        case "hamlet": yield return VillageShots(benchmark:true); break;
                        case "facades": yield return VillageShots(true); break;
                        case "village": yield return VillageShots(); break;
                        case "fish": yield return FishShots(); break;
                        case "lakefish": yield return LakeFishShots(); break;
                        case "tackle": yield return TackleShots(); break;
                        case "reelgaps": yield return ReelGapShots(); break;
                        case "catch": yield return CatchShots(); break;
                        case "hands": yield return HandShots(true); break;
                        case "retrieve": yield return RetrieveShots(); break;
                        case "ground": yield return GroundShots(); break;
                        case "horizon": yield return Horizon(); break;
                        case "boatsfar": yield return BoatsAndFar(); break;
                        case "water": yield return WaterShots(); break;
                        case "waterfix": yield return WaterFix(); break;
                        case "legs": yield return ResetForPart(); yield return LegsReview(); break;
                        case "leftcast": yield return ResetForPart(); yield return LeftCastReview(); break;
                        case "golden": yield return ResetForPart(); yield return GoldenReview(); break;
                        case "light": yield return LightShots(); break;
                        case "night": yield return NightShots(); break;
                        case "perf": yield return PerfBreakdown(); break;
                        case "perfhd": yield return PerfHd(); break;
                        case "fisheries": yield return Fisheries(); break;
                        case "pictures": yield return Pictures(); break;
                        case "terrain": yield return TerrainShots(); break;
                        case "inventory": yield return InventoryShots(); break;
                        case "quality": yield return QualityShots(); break;
                        case "sound": yield return SoundCheck(); break;
                        case "rig": yield return RigShots(); break;
                        case "hooks": yield return HookShots(); break;
                        case "angler": yield return AnglerShots(); break;
                        case "view3": yield return ResetForPart(); yield return ViewShots(); break;
                        case "framing": yield return FramingShots(); break;
                        case "anglers": yield return ResetForPart(); yield return SessionAnglers(); break;
                        case "gear": yield return GearCheck(); break;
                        case "rests": yield return RestShots(); break;
                        case "assembly": yield return AssemblyReview(); break;
                        case "gearcast": yield return GearCast(); break;
                        case "lures": yield return LureCheck(); break;
                        case "hud": yield return HudCheck(); _partFailed |= _hudFailed; break;
                        default:
                            Debug.LogError($"SMOKE FAIL: unknown part {part} (trees, vegetation, plants, reeds, village, fish, lakefish, tackle, hands, retrieve, ground, horizon, perf, fisheries, pictures, inventory, quality, light, night, terrain, sound, rig, hooks, angler, view3, framing, anglers, gear, gearcast, lures, hud, waterfix, legs, leftcast, golden, perfhd)");
                            ok = false;
                            break;
                    }
                }
                ok &= !_partFailed;
                Debug.Log(ok ? $"SMOKE OK (only {string.Join(", ", Only)})" : "SMOKE FAIL");
                Application.Quit(ok ? 0 : 1);
                yield break;
            }
            if (Environment.GetEnvironmentVariable("FISHSIM_SMOKE_TACKLE_FIT") == "1")
            {
                yield return TackleFit();
                yield break;
            }
            if (Environment.GetEnvironmentVariable("FISHSIM_SMOKE_GRIP") == "1")
            {
                yield return GripTurn();
                yield break;
            }
            if (Environment.GetEnvironmentVariable("FISHSIM_SMOKE_LINE") == "1")
            {
                yield return LineBalance();
                yield break;
            }
            if (Environment.GetEnvironmentVariable("FISHSIM_SMOKE_CHART") == "1")
            {
                yield return ChartShots();
                yield break;
            }
            if (Environment.GetEnvironmentVariable("FISHSIM_SMOKE_HABITAT") == "1")
            {
                yield return Habitats();
                yield break;
            }
            if (Environment.GetEnvironmentVariable("FISHSIM_SMOKE_FISHERIES") == "1")
            {
                yield return Fisheries();
                yield break;
            }
            if (Environment.GetEnvironmentVariable("FISHSIM_SMOKE_BELLCLIFF") == "1")
            {
                var lake = Player.World.Lake;
                // Bellcliff is Lake Bled 1:1 (tools/terrain/real_lake.py, docs/terrain/jezioro.md): the castle's cliff,
                // the church island, the shallows off the pier and the western basin's 30.6 m
                float cliff = lake.NaturalHeight(619f, 298f);
                float island = lake.NaturalHeight(-175f, -527f);
                float shallows = lake.DepthAt(0f, -10f);
                float trench = lake.DepthAt(-654f, -476f);
                bool terrainOk = lake.HasBakedTerrain && lake.IsWalkable(0f, 4.5f)
                    && GameObject.Find("Landmark chapel") != null && GameObject.Find("Landmark tower") != null
                    && island > 2f && cliff > 16f && shallows is > 0.3f and < 8f && trench > 25f;
                Debug.Log($"BELLCLIFF baked={lake.HasBakedTerrain}, island={island:F2}m, cliff={cliff:F2}m, shallows={shallows:F2}m, trench={trench:F2}m");
                if (!terrainOk)
                {
                    Debug.LogError("BELLCLIFF terrain validation failed");
                    Application.Quit(1);
                    yield break;
                }
                Settings.Quality = 3;
                Settings.Apply(Player.Camera);
                Day.SetWeatherNow(Core.Weather.Clear);
                Day.Hour = 10.4f;
                Day.Apply();
                GameRoot.HideHud = true;
                Rod.ShowRod(false);
                foreach (var (name, at, yaw, pitch) in new (string, Vector3, float, float)[]
                {
                    ("bellcliff_pier", new Vector3(0f, WorldView.PierDeck, -2.8f), 186f, 1f),
                    ("bellcliff_island", new Vector3(0f, WorldView.PierDeck, -2.8f), 198f, -1f),
                    ("bellcliff_castle", new Vector3(0f, WorldView.PierDeck, -2.8f), 64f, -9f),
                    ("bellcliff_shore", new Vector3(3.2f, lake.HeightAt(3.2f, 3.7f), 3.7f), 185f, 1f),
                })
                {
                    Player.Place(at, yaw);
                    Player.Look(yaw, pitch);
                    for (int frame = 0; frame < 16; frame++)
                        yield return null;
                    yield return new WaitForEndOfFrame();
                    var shot = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(shot, name);
                    Destroy(shot);
                }
                GameRoot.HideHud = false;
                Rod.ShowRod(true);
                Player.Place(Player.World.Lake.StartPoint, 180f);
            }
            if (Environment.GetEnvironmentVariable("FISHSIM_SMOKE_PICTURES") == "1")
            {
                yield return Pictures();
                Application.Quit(0);
                yield break;
            }
            if (Environment.GetEnvironmentVariable("FISHSIM_SMOKE_HORIZON") == "1")
            {
                yield return Horizon();
                Debug.Log("SMOKE OK (horizon)");
                Application.Quit(0);
                yield break;
            }
            if (Environment.GetEnvironmentVariable("FISHSIM_SMOKE_PERF") == "1")
            {
                EnterPlay();
                yield return PerfBreakdown();
                Debug.Log("SMOKE OK (perf)");
                Application.Quit(0);
                yield break;
            }
            if (Environment.GetEnvironmentVariable("FISHSIM_SMOKE_GROUND") == "1")
            {
                if (!GroundLayers.Ready(GroundLayers.SizeForQuality))
                {
                    Debug.LogError($"SMOKE FAIL: ground textures {GroundLayers.SizeForQuality} did not load");
                    Application.Quit(1);
                    yield break;
                }
                EnterPlay();
                yield return GroundShots();
                Debug.Log($"SMOKE OK (ground textures {GroundLayers.SizeForQuality})");
                Application.Quit(0);
                yield break;
            }
            if (Environment.GetEnvironmentVariable("FISHSIM_SMOKE_VILLAGE") == "1")
            {
                EnterPlay();
                yield return VillageShots();
                Debug.Log("SMOKE OK (village)");
                Application.Quit(0);
                yield break;
            }
            if (Environment.GetEnvironmentVariable("FISHSIM_SMOKE_RETRIEVE") == "1")
            {
                EnterPlay();
                yield return RetrieveShots();
                Application.Quit(0);
                yield break;
            }
            if (Environment.GetEnvironmentVariable("FISHSIM_SMOKE_PLANTS") == "1")
            {
                yield return PlantShots();
                Application.Quit(0);
                yield break;
            }
            if (Environment.GetEnvironmentVariable("FISHSIM_SMOKE_FISH") == "1")
            {
                yield return FishShots();
                Application.Quit(0);
                yield break;
            }
            if (Environment.GetEnvironmentVariable("FISHSIM_SMOKE_TACKLE") == "1")
            {
                yield return TackleShots();
                Application.Quit(0);
                yield break;
            }
            if (RippleSmoke.Enabled)
            {
                EnterPlay();
                yield return RippleSmoke.Run(Rod, Player, Day, Boat);
                Application.Quit(0);
                yield break;
            }
            // the interface: the login screen, the loading screen, the fisheries' panel, the play view
            Settings.Quality = 3;
            Settings.Apply(Player.Camera);
            for (int i = 0; i < 30; i++)
                yield return null;
            foreach (var (shot, show) in new (string, Action<bool>)[]
                     {
                         ("gui_login", on => GameRoot.ShowLoginForShot = on),
                         ("gui_loading", on => GameRoot.ShowLoadingForShot = on),
                         ("gui_travel", on => GameRoot.ShowTravelForShot = on),
                         ("gui_map", on => GameRoot.ShowMapForShot = on),
                         ("gui_journal", on => GameRoot.ShowJournalForShot = on),
                         ("gui_career", on => GameRoot.ShowCareerForShot = on),
                         ("gui_settings_graphics", on => GameRoot.SettingsShotTab = on ? 0 : -1),
                         ("gui_settings_lighting", on => GameRoot.SettingsShotTab = on ? 1 : -1),
                         ("gui_settings_effects", on => GameRoot.SettingsShotTab = on ? 2 : -1),
                         ("gui_play", _ => { }),
                     })
            {
                show(true);
                if (GameRoot.ShowJournalForShot)
                    yield return new WaitForSecondsRealtime(1.5f);
                for (int i = 0; i < 3; i++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                var g = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(g, shot);
                Destroy(g);
                show(false);
            }
            EnterPlay();
            yield return TreeShots();
            foreach (var (tab, shot) in new[] { (0, "gui_inventory"), (1, "gui_inventory_reel"), (2, "gui_inventory_list") })
            {
                InventoryForShot(tab);
                for (int i = 0; i < 5; i++)   // HDRP: the preview draws a change over a few frames (TacklePreview)
                    yield return null;
                yield return new WaitForEndOfFrame();
                var inventory = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(inventory, shot);
                Destroy(inventory);
            }
            InventoryForShot(-1);
            // the shop browsed from afar (prices only) and at its counter (the buy button live)
            // (and the reels: Codex on 0.22.1 saw a placeholder picture for the Kaminari Raiden 3000)
            foreach (var (counter, shotName, shopTab) in new[] { (false, "gui_shop_browse", 0), (true, "gui_shop_counter", 0), (false, "gui_shop_reels", 1) })
            {
                GameRoot.ShopAtCounterForShot = counter;
                GameRoot.ShopShotTab = shopTab;
                for (int i = 0; i < 3; i++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                var sh = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(sh, shotName);
                Destroy(sh);
            }
            GameRoot.ShopShotTab = -1;
            GameRoot.ShopAtCounterForShot = false;
            if (HandsOnly)
            {
                Settings.Quality = 3;
                Settings.Apply(Player.Camera);
                Day.SetWeatherNow(Core.Weather.Clear);
                for (int tab = 0; tab < 2; tab++)
                {
                    GameRoot.ShopShotTab = tab;
                    for (int i = 0; i < 3; i++)
                        yield return null;
                    yield return new WaitForEndOfFrame();
                    var sh = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(sh, tab == 0 ? "gui_shop_rods" : "gui_shop_reels");
                    Destroy(sh);
                }
                GameRoot.ShopShotTab = -1;
                yield return HandShots(true);
                Debug.Log("SMOKE OK (hands only)");
                Application.Quit(0);
                yield break;
            }
            var views = new (float Hour, string Name, Vector3 At, float Yaw)[]
            {
                (12f, "pier", Player.World.Lake.StartPoint, 180f),
                (12f, "village", new Vector3(-2f, 0f, 9f), 0f),
                (7f, "dawn", Player.World.Lake.StartPoint, 180f),
                (7f, "dawn_flatfog", Player.World.Lake.StartPoint, 180f),
                (17.3f, "golden_a", Player.World.Lake.StartPoint, 180f),
                (17.3f, "golden_b", Player.World.Lake.StartPoint, 60f),
                (20.5f, "night", new Vector3(-2f, 0f, 9f), 0f),
            };
            foreach (var (hour, name, at0, yaw) in views)
            {
                // the same dawn without the height fog (the flat haze only), to compare
                Settings.VolumetricFog = name != "dawn_flatfog";
                Day.SetWeatherNow(Core.Weather.Clear);
                Settings.Apply(Player.Camera);
                var at = at0;
                if (at.y == 0f)
                    at.y = Player.World.Lake.HeightAt(at.x, at.z);
                Player.Place(at, yaw);
                Day.Hour = hour;
                Day.Apply();
                for (int i = 0; i < 20; i++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                var shot = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(shot, name);
                var px = shot.GetPixels32();
                long r = 0, g = 0, b = 0;
                int magenta = 0;
                foreach (var p in px)
                {
                    r += p.r; g += p.g; b += p.b;
                    if (p.r > 200 && p.g < 60 && p.b > 200)
                        magenta++;
                }
                float share = magenta / (float)px.Length;
                Debug.Log($"SMOKE frame {name} {hour:0.0} h {shot.width}x{shot.height}: mean {r / px.Length},{g / px.Length},{b / px.Length}, magenta {share:P1}");
                if (share > 0.01f)
                    ok = false;
                var small = Downscale(shot, 320, 180);
                Debug.Log($"SMOKE JPEG {name} {Convert.ToBase64String(small.EncodeToJPG(70))}");
                Destroy(shot);
                Destroy(small);
            }
            yield return HandShots(false);
            // rain over the lake
            Player.Place(Player.World.Lake.StartPoint, 180f);
            Day.SetWeather(Core.Weather.Rain);
            Day.Hour = 15f;
            for (int i = 0; i < 30; i++)
                yield return null;
            Day.Apply();
            yield return new WaitForEndOfFrame();
            {
                var shot = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(shot, "rain");
                var small = Downscale(shot, 320, 180);
                Debug.Log($"SMOKE JPEG rain {Convert.ToBase64String(small.EncodeToJPG(70))}");
                Destroy(shot);
                Destroy(small);
            }
            // clear at once: easing out of the rain took seconds, so the menu views still had rain and overcast
            Day.SetWeatherNow(Core.Weather.Clear);
            // the Godot menu pictures' views (screenshot mode 0, FISHSIM_SCENIC=1, FISHSIM_CAM_LIFT=7, yaw 30, pitch -6,
            // High quality): the same place and hour, to compare side by side with assets/menu/<map>_10/_17.webp
            int quality = Settings.Quality;
            Settings.Quality = 3;
            Settings.Apply(Player.Camera);
            GameRoot.HideHud = true;
            // no rod, hands or arms in these pictures
            var hidden = new System.Collections.Generic.List<Renderer>();
            foreach (var r in Player.Camera.GetComponentsInChildren<Renderer>())
                if (r.enabled) { r.enabled = false; hidden.Add(r); }
            if (GameObject.Find("AnglerArms") is { } arms)
                foreach (var r in arms.GetComponentsInChildren<Renderer>())
                    if (r.enabled) { r.enabled = false; hidden.Add(r); }
            // nor the fishing line (it hangs in the world, not under the camera)
            foreach (var r in UnityEngine.Object.FindObjectsByType<LineRenderer>(FindObjectsSortMode.None))
                if (r.enabled) { r.enabled = false; hidden.Add(r); }
            foreach (var l in UnityEngine.Object.FindObjectsByType<LineRibbon>(FindObjectsSortMode.None))
                if (l.GetComponent<Renderer>() is { enabled: true } r) { r.enabled = false; hidden.Add(r); }
            foreach (var (hour, name) in new[] { (10f, "menu10"), (17f, "menu17") })
            {
                Player.Place(new Vector3(0f, WorldView.PierDeck + 7f, -3.5f), 210f);
                Player.Look(210f, 6f);
                Day.Hour = hour;
                Day.Apply();
                for (int i = 0; i < 30; i++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                var shot = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(shot, name);
                Debug.Log($"SMOKE JPEG {name} {Convert.ToBase64String(shot.EncodeToJPG(85))}");
                Destroy(shot);
            }
            // FISHSIM_SMOKE_WATER=1: the water shader's debug views of the 10 h menu view (1 thickness/10 m,
            // 2 refracted picture, 3 Fresnel, 4 scene depth/50 m), saved as water1..water4
            if (Environment.GetEnvironmentVariable("FISHSIM_SMOKE_WATER") == "1")
            {
                Day.Hour = 10f;
                Day.Apply();
                for (int mode = 1; mode <= 4; mode++)
                {
                    Shader.SetGlobalFloat("_WaterDebug", mode);
                    for (int i = 0; i < 5; i++)
                        yield return null;
                    yield return new WaitForEndOfFrame();
                    var shot = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(shot, "water" + mode);
                    Destroy(shot);
                }
                Shader.SetGlobalFloat("_WaterDebug", 0f);
            }
            GameRoot.HideHud = false;
            foreach (var r in hidden)
                r.enabled = true;
            Settings.Quality = quality;
            Settings.Apply(Player.Camera);
            Debug.Log($"SMOKE people: {UnityEngine.Object.FindObjectsByType<Person>(FindObjectsSortMode.None).Length}, anims loaded {ModelLibrary.Has("characters/anims_male")}, arms {GameObject.Find("AnglerArms") != null}");
            Debug.Log($"SMOKE models: fish {ModelLibrary.Has("fish/okon")}, building {ModelLibrary.Has("buildings/dom_mur_pruski")}, rod {ModelLibrary.Has("rods/float_ostoja")}, reel {ModelLibrary.Has("reels/small_hokuto")}");
            // the village's heavy models slow software rendering down: hide it for the fishing part
            if (GameObject.Find("Village") is { } village)
                village.SetActive(false);
            if (GameObject.Find("People") is { } people)
                people.SetActive(false);
            Player.Place(Player.World.Lake.StartPoint, 180f);
            Day.Hour = 12f;
            int landed = 0;
            for (int n = 0; n < 2; n++)
            {
                if (!Rod.SmokeTackleReady)
                {
                    Debug.Log($"SMOKE cast {n}: tackle lost in the previous fight, no more casts");
                    break;
                }
                var target = Player.transform.position + Player.transform.forward * (12f + n * 4f);
                Rod.SmokeCast(target);
                Rod.SmokeBiteNow();
                float t = 0f;
                while (Rod.State != RodState.Bite && t < 60f)
                {
                    if (Rod.State == RodState.Waiting)
                        Rod.SmokeBiteNow();
                    t += Time.unscaledDeltaTime;
                    yield return null;
                }
                if (Rod.State != RodState.Bite)
                {
                    Debug.Log($"SMOKE cast {n}: no bite ({Rod.State})");
                    Rod.Reset();
                    continue;
                }
                string species = Rod.Species?.SpeciesName ?? "?";
                float weight = Rod.Weight;
                Rod.SmokeStrike();
                Rod.SmokeReel = true;
                t = 0f;
                float nextLog = 0f;
                string after = species;
                float afterWeight = weight;
                while (Rod.State == RodState.Fight && t < 90f)
                {
                    if (Rod.Species?.SpeciesName is { } now)
                    {
                        after = now;
                        afterWeight = Rod.Weight;
                    }
                    if (t >= nextLog && Rod.Fight is { } fl)
                    {
                        nextLog += 5f;
                        Debug.Log($"SMOKE fight {t:0} s: out {fl.LineOut:0.0} m, distance {fl.Distance:0.0} m, tension {fl.Tension:0.00} kg (peak {fl.PeakPull:0.00}), stamina {fl.Stamina:0.00}, running {fl.Running}, slipping {fl.Slipping}, slack {fl.LineSlack}, reel {fl.ReelRate:0.00} m/s, reeling {Rod.Reeling}");
                    }
                    t += Time.unscaledDeltaTime;
                    yield return null;
                }
                Rod.SmokeReel = false;
                Debug.Log($"SMOKE cast {n}: {species} {weight:0.000} kg, fight {t:0.0} s -> {Rod.State}" + (after != species ? $" (taken by a predator: {after} {afterWeight:0.000} kg)" : ""));
                if (Rod.State == RodState.Landed)
                {
                    landed++;
                    yield return new WaitForEndOfFrame();
                    var done = Rod.Decide(false);
                    Debug.Log($"SMOKE career: level {Rod.Profile.Level}, {Rod.Profile.Xp} XP, competences {string.Join(", ", done.ConvertAll(c => c.Id + "+" + c.Xp))}");
                }
                else
                    Rod.Reset();
                yield return null;
            }
            Debug.Log($"SMOKE predators: presence {Rod.SmokePredatorPresence:0.00}, a hooked prey fish is taken at {Core.Methods.PreyAttack.ChancePerSecond(Rod.SmokePredatorPresence) * 100f:0.00} % a second");
            Debug.Log($"SMOKE landed {landed} of 2, fps {1f / Mathf.Max(Time.smoothDeltaTime, 0.0001f):0}");
            // the line's own physics: at rest after a cast, and in the middle of a fast swing of the rod (it must lag
            // and bow, not swing round as a rigid stick)
            if (Rod.SmokeTackleReady)
            {
                Player.Place(Player.World.Lake.StartPoint, 180f);
                Player.Look(180f, 8f);
                Rod.SmokeCast(Player.transform.position + Player.transform.forward * 12f);
                float tw = 0f;
                while (Rod.State != RodState.Waiting && tw < 20f)
                {
                    tw += Time.unscaledDeltaTime;
                    yield return null;
                }
                for (int i = 0; i < 90; i++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                var still = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(still, "line_still");
                Destroy(still);
                Debug.Log($"SMOKE spool: {Rod.ReelItem?.DisplayName}, capacity {Rod.SpoolCapacityNow:0} m of this line, {Rod.SpoolLeft:0.0} m left after the cast");
                // the float close up: a camera half a metre off it, just above the water
                {
                    var fl = GameObject.Find("FloatModel");
                    var cam = Player.Camera;
                    var keep = (cam.transform.position, cam.transform.rotation);
                    if (fl != null)
                    {
                        var fp = fl.transform.position;
                        cam.transform.position = fp + new Vector3(0.45f, 0.12f, 0.25f);
                        cam.transform.LookAt(fp + Vector3.up * 0.03f);
                        yield return new WaitForEndOfFrame();
                        var fs = ScreenCapture.CaptureScreenshotAsTexture();
                        SaveFull(fs, "float_close");
                        Destroy(fs);
                        cam.transform.SetPositionAndRotation(keep.Item1, keep.Item2);
                    }
                    Debug.Log($"SMOKE float model {(fl != null ? "shown" : "missing")}");
                }
                for (int i = 1; i <= 5; i++)
                {
                    Player.Look(180f + i * 9f, 8f - i * 2f);
                    yield return null;
                }
                yield return new WaitForEndOfFrame();
                var swing = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(swing, "line_swing");
                Destroy(swing);
                Player.Look(180f, 8f);
                Rod.Reset();
                yield return null;
            }
            // the boat close up from the pier (its floor and thwarts inside the hull)
            if (UnityEngine.Object.FindFirstObjectByType<Boat>() is { } boat)
            {
                var bp = boat.transform.position;
                var eye = new Vector3(bp.x - 1.6f, WorldView.PierDeck, bp.z + 1.2f);
                float yaw = Mathf.Atan2(bp.x - eye.x, bp.z - eye.z) * Mathf.Rad2Deg;
                Player.Place(eye, yaw);
                Player.Look(yaw, 38f);
                Rod.ShowRod(false);
                for (int i = 0; i < 20; i++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                var bs = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(bs, "boat");
                Destroy(bs);
                Rod.ShowRod(true);
            }
            yield return WaterShots();
            // the water kept out of the boat and the lake's mirror (before / after shots, the cost)
            yield return WaterFix();
            ok &= _waterFixOk;
            // the angler's gear at the pier's end (keepnet into the water, landing net, rod pod)
            {
                Player.Place(new Vector3(-0.3f, WorldView.PierDeck, 0.8f), 165f);
                Player.Look(165f, 28f);
                Rod.ShowRod(false);
                for (int i = 0; i < 20; i++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                var gs = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(gs, "pier_gear");
                Destroy(gs);
                Rod.ShowRod(true);
                Debug.Log($"SMOKE meshy gear: {string.Join(", ", System.Array.ConvertAll(GameRoot.MeshyGear, id => id + (ModelLibrary.Has(id) ? " ok" : " MISSING")))}");
            }
            // the interface package of 0.23: keys, the cast bar, the tackle icons, the minimap, the HUD's layout (Smoke.Hud.cs)
            yield return HudCheck();
            if (_hudFailed)
                Debug.Log("SMOKE FAIL: the HUD checks (SMOKE FAIL hud lines above)");
            ok &= !_hudFailed;
            Debug.Log(ok ? "SMOKE OK" : "SMOKE FAIL: magenta pixels (a shader failed)");
            Application.Quit(ok ? 0 : 1);
        }

        /// <summary>
        /// Check that each fishery loads its terrain and has dry access to the pier and water for the boat and casts.
        /// </summary>
        private IEnumerator Fisheries()
        {
            Settings.Quality = 3;
            Settings.View = 2;
            Settings.Apply(Player.Camera);
            for (int index = 0; index < Locations; index++)
            {
                if (index > 0)
                {
                    LoadMap(index);
                    yield return null;
                }
                float started = Time.realtimeSinceStartup;
                while (!Ready() && Time.realtimeSinceStartup - started < 90f)
                    yield return null;
                var lake = Player.World.Lake;
                string id = System.IO.Path.GetFileNameWithoutExtension(lake.Location.ResourcePath);
                float mooring = lake.DepthAt(Boat.Mooring.x, Boat.Mooring.z - 2f);
                if (!Ready() || id != System.IO.Path.GetFileNameWithoutExtension(Lake.LocationPaths[index])
                    || !lake.HasBakedTerrain || (index > 0 && !lake.HasAuthoredHabitats)
                    || !lake.IsWalkable(lake.StartPoint.x, lake.StartPoint.z) || lake.StartPoint.y < 0.1f
                    || mooring < 0.55f)
                {
                    Debug.LogError($"SMOKE fisheries failed on {index} ({id}), mooring {mooring:F2} m");
                    Application.Quit(1);
                    yield break;
                }
                Day.SetWeatherNow(Core.Weather.Clear);
                Day.Hour = 17.33f;
                Day.Apply();
                GameRoot.HideHud = true;
                Rod.ShowRod(false);
                // the evening first (17:20, low sun), then the morning shots below at 10:00
                Player.Place(new Vector3(0f, WorldView.PierDeck, -2f), 180f);
                Player.Look(180f, 1f);
                for (int frame = 0; frame < 24; frame++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                var eve = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(eve, id + "_1720_fpp");
                Destroy(eve);
                if (TryShoreView(lake, out var evBank, out float evYaw))
                {
                    Player.Place(evBank, evYaw);
                    Player.Look(evYaw, 9f);
                    for (int frame = 0; frame < 32; frame++)
                        yield return null;
                    yield return new WaitForEndOfFrame();
                    eve = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(eve, id + "_1720_bank");
                    Destroy(eve);
                }
                Day.Hour = 10f;
                Day.Apply();
                Player.Place(new Vector3(0f, WorldView.PierDeck, -2f), 180f);
                Player.Look(180f, 1f);
                for (int frame = 0; frame < 24; frame++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                var shot = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(shot, id + "_fpp");
                Destroy(shot);
                GameRoot.HideHud = false;
                GameRoot.ShowMapForShot = true;
                yield return null;
                yield return new WaitForEndOfFrame();
                shot = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(shot, id + "_map");
                Destroy(shot);
                GameRoot.ShowMapForShot = false;
                if (!TryShoreView(lake, out var bank, out float yaw))
                {
                    Debug.LogError($"SMOKE fisheries failed on {id}: no accessible viewpoint on the dry bank");
                    Application.Quit(1);
                    yield break;
                }
                GameRoot.HideHud = true;
                Player.Place(bank, yaw);
                Player.Look(yaw, 9f);
                for (int frame = 0; frame < 32; frame++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                shot = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(shot, id + "_bank");
                Destroy(shot);
                GameRoot.HideHud = false;
                Debug.Log($"SMOKE fishery {id} ready, mooring {mooring:F2} m");
            }
            Debug.Log($"SMOKE OK ({Locations} fisheries)");
            Application.Quit(0);
        }

        /// <summary>
        /// Stage 2 (docs/WSPOLPRACA.md): where the fish hold. On Tihany (zatoka), Rotoiti (gory) and Inari (pojezierze)
        /// five spots are picked from the chart (the thickest weed bed, sunken wood, the steepest drop-off, the deepest
        /// water, a bare shallow flat) and two game hours (8-10 h, clear) of waiting with a worm are summed up from the
        /// bite clock's mean wait, by float (1.2 m) and on the bottom. Gates: on every map the best spot gets at least
        /// twice the bites of the worst (either method); on Rotoiti the bottom beats the float, on Tihany the float wins.
        /// </summary>
        private IEnumerator Habitats()
        {
            var maps = new (int Index, string Name)[] { (2, "Tihany"), (3, "Rotoiti"), (7, "Inari"), (0, "Bellcliff"), (1, "Twinbasin"),
                (4, "Willowdrum"), (5, "Lowbank"), (6, "Limestone"), (8, "Caldera"), (9, "Gravelbend") };
            bool ok = true;
            Rod.Profile.Bait = "worm";
            Rod.FloatDepth = 1.2f;
            var report = new StringBuilder();
            foreach (var (index, name) in maps)
            {
                LoadMap(index);
                yield return null;
                float started = Time.realtimeSinceStartup;
                while (!Ready() && Time.realtimeSinceStartup - started < 120f)
                    yield return null;
                for (int frame = 0; frame < 10; frame++)
                    yield return null;
                var lake = Player.World.Lake;
                Day.SetWeatherNow(Core.Weather.Clear);
                var spots = HabitatSpots(lake);
                float[] floatBites = new float[spots.Count], bottomBites = new float[spots.Count];
                for (float hour = 8f; hour < 10f - 1e-3f; hour += 0.1f)
                {
                    Day.Hour = hour + 0.05f;
                    // 0.1 game hours = 20 real seconds (day 06-18 lasts 40 minutes)
                    for (int i = 0; i < spots.Count; i++)
                    {
                        floatBites[i] += 20f / Rod.SmokeBiteWait(spots[i].At, Core.Methods.FishingMethod.Float).Wait;
                        bottomBites[i] += 20f / Rod.SmokeBiteWait(spots[i].At, Core.Methods.FishingMethod.Bottom).Wait;
                    }
                }
                Day.Hour = 9f;
                float floatSum = 0f, bottomSum = 0f;
                for (int i = 0; i < spots.Count; i++)
                {
                    var s = spots[i];
                    var (cover, edge) = Rod.StructureAt(s.At.x, s.At.z);
                    var (_, attrF) = Rod.SmokeBiteWait(s.At, Core.Methods.FishingMethod.Float);
                    var (_, attrB) = Rod.SmokeBiteWait(s.At, Core.Methods.FishingMethod.Bottom);
                    string line = $"SMOKE habitat {name} {s.Kind,-6} ({s.At.x:0},{s.At.z:0}) depth {lake.DepthAt(s.At.x, s.At.z):0.0} m, "
                                  + $"cover {cover:0.00}, edge {edge:0.00}: float {floatBites[i]:0.0} bites (attr {attrF:0.000}), "
                                  + $"bottom {bottomBites[i]:0.0} (attr {attrB:0.000})";
                    Debug.Log(line);
                    report.AppendLine(line);
                    string top = $"SMOKE habitat   float: {Rod.SmokeTopSpecies(s.At, Core.Methods.FishingMethod.Float)} | bottom: {Rod.SmokeTopSpecies(s.At, Core.Methods.FishingMethod.Bottom)}";
                    Debug.Log(top);
                    report.AppendLine(top);
                    floatSum += floatBites[i];
                    bottomSum += bottomBites[i];
                }
                // spinning (measured, not gated): the bait part of the mean wait before stage 2 and now
                foreach (string lure in new[] { "l_spinner_round_8_tygrysia_fluo", "l_spoon_classic_8_okoniowa", "l_wobbler_shad_12_pstrag", "l_softbait_ripper_5_motor_oil" })
                {
                    Rod.Profile.Bait = lure;
                    var parts = new StringBuilder();
                    float oldSum = 0f, newSum = 0f;
                    foreach (var s in spots)
                    {
                        var (was, now, attr) = Rod.SmokeSpinWaits(s.At);
                        parts.Append($" {s.Kind} {was:0}->{now:0} s ({attr:0.000});");
                        oldSum += 1f / was;
                        newSum += 1f / now;
                    }
                    string spin = $"SMOKE habitat {name} spin {lure}: mean wait over the spots {spots.Count / oldSum:0} -> {spots.Count / newSum:0} s;{parts}";
                    Debug.Log(spin);
                    report.AppendLine(spin);
                }
                Rod.Profile.Bait = "worm";
                float spread = Spread(floatBites), spreadB = Spread(bottomBites);
                bool spreadOk = spots.Count >= 4 && Mathf.Max(spread, spreadB) >= 2f;
                bool methodOk = name switch { "Rotoiti" => bottomSum > floatSum, "Tihany" => floatSum > bottomSum, _ => true };
                string verdict = $"SMOKE habitat {name}: {spots.Count} spots, best/worst float x{spread:0.00}, bottom x{spreadB:0.00}, "
                                 + $"float {floatSum:0} vs bottom {bottomSum:0} bites, ok {spreadOk && methodOk}";
                Debug.Log(verdict);
                report.AppendLine(verdict);
                ok &= spreadOk && methodOk;
            }
            string? dir = Environment.GetEnvironmentVariable("FISHSIM_SMOKE_DIR");
            if (!string.IsNullOrEmpty(dir))
            {
                System.IO.Directory.CreateDirectory(dir);
                System.IO.File.WriteAllText(System.IO.Path.Combine(dir, "habitat.txt"), report.ToString());
            }
            Debug.Log(ok ? "SMOKE OK (habitat)" : "SMOKE FAIL (habitat)");
            Application.Quit(ok ? 0 : 1);
        }

        /// <summary>
        /// The map (M) with its cursor over the weed bed nearest the pier and over a drop-off (the readout under the map),
        /// then the echo sounder aboard the boat drawn from open water over that weed bed (FISHSIM_SMOKE_CHART=1), on
        /// Bellcliff and Tihany.
        /// </summary>
        private IEnumerator ChartShots()
        {
            foreach (var (index, name) in new[] { (0, "Bellcliff"), (2, "Tihany") })
            {
                if (index > 0)
                {
                    LoadMap(index);
                    yield return null;
                }
                float started = Time.realtimeSinceStartup;
                while (!Ready() && Time.realtimeSinceStartup - started < 120f)
                    yield return null;
                for (int frame = 0; frame < 30; frame++)
                    yield return null;
                var lake = Player.World.Lake;
                Day.SetWeatherNow(Core.Weather.Clear);
                Day.Hour = 10f;
                Day.Apply();
                var bed = Forest.WeedBeds.OrderBy(b => b.X * b.X + b.Z * b.Z).FirstOrDefault();
                Vector2 edge = default;
                float bestEdge = 0f;
                for (float x = -150f; x <= 150f; x += 2f)
                    for (float z = -150f; z <= 150f; z += 2f)
                    {
                        float depth = lake.DepthAt(x, z);
                        if (depth < 1f || depth > 10f) continue;
                        float e = Rod.StructureAt(x, z).Edge - 0.002f * Mathf.Sqrt(x * x + z * z);
                        if (e > bestEdge) { bestEdge = e; edge = new Vector2(x, z); }
                    }
                GameRoot.ShowMapForShot = true;
                foreach (var (what, at) in new[] { ("weed", new Vector2(bed.X, bed.Z)), ("edge", edge) })
                {
                    GameRoot.ChartHoverForShot = at;
                    for (int frame = 0; frame < 4; frame++)
                        yield return null;
                    yield return new WaitForEndOfFrame();
                    var shot = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(shot, $"chart_{name}_{what}");
                    Destroy(shot);
                }
                GameRoot.ShowMapForShot = false;
                GameRoot.ChartHoverForShot = null;
                // aboard: row (by hand) from 25 m off the bed in the open over its middle, 6 s
                Rod.Profile.Owned.Add("echosonda");
                Rod.ShowRod(false);
                Boat.Board();
                Player.Riding = Boat;
                var target = new Vector3(bed.X, 0f, bed.Z);
                var away = new Vector2(bed.X, bed.Z).normalized;
                var from = target + new Vector3(away.x, 0f, away.y) * (bed.Radius + 25f);
                if (lake.DepthAt(from.x, from.z) < 0.6f)
                    from = target - new Vector3(away.x, 0f, away.y) * (bed.Radius + 25f);
                float t0 = Time.time;
                while (Time.time - t0 < 7f)
                {
                    float k = Mathf.Clamp01((Time.time - t0) / 6f);
                    Boat.transform.position = Vector3.Lerp(from, target, k);
                    yield return null;
                }
                yield return new WaitForEndOfFrame();
                var echo = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(echo, $"echo_{name}");
                Destroy(echo);
                Player.Riding = null;
                Boat.ResetToMooring();
                Player.Place(new Vector3(0f, WorldView.PierDeck, -2f), 180f);
                Debug.Log($"SMOKE chart {name}: weed bed ({bed.X:0},{bed.Z:0}) r {bed.Radius:0}, drop-off ({edge.x:0},{edge.y:0})");
            }
            Debug.Log("SMOKE OK (chart)");
            Application.Quit(0);
        }

        private static float Spread(float[] bites)
        {
            float best = 0f, worst = float.MaxValue;
            foreach (float b in bites)
            {
                best = Mathf.Max(best, b);
                worst = Mathf.Min(worst, b);
            }
            return worst > 1e-3f ? best / worst : 99f;
        }

        /// <summary>Five kinds of water on the map's chart (a kind the map lacks is left out).</summary>
        private System.Collections.Generic.List<(string Kind, Vector3 At)> HabitatSpots(Lake lake)
        {
            (float Score, Vector3 At) weed = (0f, default), wood = (0f, default), edge = (0f, default),
                deep = (0f, default), flat = (-9f, default);
            for (float x = lake.XMin; x <= lake.XMax; x += 2f)
                for (float z = lake.ZMin; z <= lake.ZMax; z += 2f)
                {
                    float depth = lake.DepthAt(x, z);
                    // within a cast from the bank (45 m), inside the playable map
                    if (depth < 0.6f || lake.PlayDistance(x, z) > -2f || lake.InsideMetres(x, z) > 45f)
                        continue;
                    var at = new Vector3(x, 0f, z);
                    float weeds = 0f, sunk = 0f;
                    foreach (var (bx, bz, r) in Forest.WeedBeds)
                        weeds = Mathf.Max(weeds, Core.Methods.Structure.CoverAt(new[] { new Core.Methods.WeedBed(bx, bz, r) }, x, z));
                    foreach (var (wx, wz, r) in Forest.SunkenWood)
                        sunk = Mathf.Max(sunk, Core.Methods.Structure.WoodAt(new[] { new Core.Methods.SunkenWood(wx, wz, r) }, x, z));
                    var (_, e) = Rod.StructureAt(x, z);
                    float cover = Mathf.Max(weeds, sunk);
                    if (weeds - 0.01f * depth > weed.Score) weed = (weeds - 0.01f * depth, at);
                    if (sunk > wood.Score) wood = (sunk, at);
                    if (cover < 0.05f && depth is > 1f and < 10f && e + 0.01f * depth > edge.Score) edge = (e + 0.01f * depth, at);
                    if (cover < 0.01f && depth is > 0.8f and < 1.6f && -e > flat.Score) flat = (-e, at);
                }
            // the deepest reachable water at least 30 m from the drop-off spot (a second pass, once that is known)
            for (float x = lake.XMin; x <= lake.XMax; x += 2f)
                for (float z = lake.ZMin; z <= lake.ZMax; z += 2f)
                {
                    float depth = lake.DepthAt(x, z);
                    var at = new Vector3(x, 0f, z);
                    if (depth < 0.6f || depth >= 10f || depth <= deep.Score || lake.PlayDistance(x, z) > -2f
                        || lake.InsideMetres(x, z) > 45f || (at - edge.At).sqrMagnitude < 900f)
                        continue;
                    var (c, _) = Rod.StructureAt(x, z);
                    if (c < 0.05f)
                        deep = (depth, at);
                }
            var spots = new System.Collections.Generic.List<(string, Vector3)>();
            if (weed.Score > 0.5f) spots.Add(("weed", weed.At));
            if (wood.Score > 0.5f) spots.Add(("wood", wood.At));
            if (edge.Score > 0f) spots.Add(("edge", edge.At));
            if (deep.Score > 0f) spots.Add(("deep", deep.At));
            if (flat.Score > -9f) spots.Add(("flat", flat.At));
            return spots;
        }

        private IEnumerator TackleFit()
        {
            EnterPlay();
            // the items' own models in the hand: their lengths, seats and spools are what this checks
            AnglerMotion.ItemModels = true;
            Player.Place(new Vector3(0f, WorldView.PierDeck, -2f), 180f);
            Player.Look(180f, 1f);
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Hour = 10.4f;
            Day.Apply();
            bool ok = true;
            float shortTip = 0f;
            var close = new GameObject("Spool close-up").AddComponent<Camera>();
            close.enabled = false;
            close.depth = Player.Camera.depth + 1f;
            close.cullingMask = Player.Camera.cullingMask;
            close.nearClipPlane = 0.01f;
            close.fieldOfView = 36f;
            close.allowHDR = true;
            close.depthTextureMode = DepthTextureMode.Depth;
            close.gameObject.AddComponent<PostFx>();
            var cases = new[]
            {
                ("s_hikari_180", "mlynek1000", "g_plecionka_012_pomaranczowa_fluo", 1.8f),
                ("s_hikari_220", "mlynek1000", "g_plecionka_010_zielona", 2.2f),
                ("s_sztorm_600", "mlynek1000", "g_plecionka_010_zolta_fluo", 6f),
                ("s_sztorm_600", "r_fjordline_fjell_1500", "g_zylka_018_zolta_fluo", 6f),
                ("s_sztorm_600", "r_hokuto_kaiten_3000hs", "g_plecionka_010_zielona", 6f),
                ("s_sztorm_600", "fjordline_freespool6000", "g_plecionka_012_pomaranczowa_fluo", 6f),
                ("s_sztorm_600", "r_kaminari_longcast5000", "g_plecionka_010_zolta_fluo", 6f),
                ("s_sztorm_600", "beben_sumowy", "g_plecionka_010_zielona", 6f),
            };
            // the Meshy handles (the factory rods: FISHSIM_SMOKE_ONLY=gear)
            var handles = Tackle.Rods.Where(rod => rod.Model.StartsWith("rods/", StringComparison.Ordinal) && rod.Length > 0f)
                .GroupBy(rod => rod.Model).Select(group => group.First())
                .Select(rod => (rod.ItemId, "mlynek1000", "g_plecionka_012_pomaranczowa_fluo", rod.Length));
            foreach (var (rod, reel, line, length) in cases.Concat(handles).Distinct())
            {
                Rod.Profile.Rod = rod;
                Rod.Profile.Reel = reel;
                Rod.Profile.Line = line;
                Rod.ApplyTackle();
                float end = Time.realtimeSinceStartup + 20f;
                while ((Rod.ShownRodId == "" || Rod.ShownReelId == "") && Time.realtimeSinceStartup < end)
                    yield return null;
                Day.SetWeatherNow(Core.Weather.Clear);
                Day.Apply();
                for (int i = 0; i < 12; i++)
                    yield return null;
                var tip = Player.Camera.WorldToViewportPoint(Rod.Frame!.TransformPoint(Rod.TipRestLocal));
                if (rod == "s_hikari_180")
                    shortTip = tip.y;
                bool visibleFit = rod switch
                {
                    "s_hikari_220" => tip.y > shortTip + 0.009f,
                    "s_sztorm_600" => tip.y > shortTip + 0.035f,
                    _ => true,
                };
                Rod.SmokeReelPose(Mathf.PI * 0.5f, false);
                float seatGap = Vector3.Distance(Rod.SmokeReelSeat.position, Rod.SmokeReelFoot);
                Rod.SmokeReelPose(0f, false);
                seatGap = Mathf.Max(seatGap, Vector3.Distance(Rod.SmokeReelSeat.position, Rod.SmokeReelFoot));
                bool fits = Rod.ShownRodId != "" && Rod.ShownReelId != "" && Rod.SmokeTackleReady
                    && Mathf.Abs(Rod.SmokeRodLength - length) < 0.002f && Rod.SmokeLineMatchesSpool && visibleFit && seatGap < 0.0002f;
                ok &= fits;
                Debug.Log($"SMOKE tackle fit {rod} {reel} {line}: {Rod.SmokeRodLength:0.00} m, tip y {tip.y:0.000}, colour match {Rod.SmokeLineMatchesSpool}, seat gap {seatGap * 1000f:0.00} mm, ok {fits}");
                yield return new WaitForEndOfFrame();
                var shot = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(shot, rod + "_" + reel);
                Destroy(shot);
                if (reel == "mlynek1000" || length == 6f)
                {
                    var frame = Rod.Frame!;
                    Vector3 target = Rod.SmokeSpoolCentre;
                    Vector3 from = target - frame.right * 0.29f + frame.up * 0.07f - frame.forward * 0.03f;
                    close.transform.SetPositionAndRotation(from, Quaternion.LookRotation(target - from, Player.Camera.transform.up));
                    close.enabled = true;
                    yield return null;
                    yield return new WaitForEndOfFrame();
                    shot = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(shot, "spool_" + rod + "_" + reel);
                    Destroy(shot);
                    target = Rod.SmokeReelSeat.position;
                    from = target - frame.right * 0.24f + frame.up * 0.022f - frame.forward * 0.060f;
                    close.transform.SetPositionAndRotation(from, Quaternion.LookRotation(target - from, Player.Camera.transform.up));
                    yield return null;
                    yield return new WaitForEndOfFrame();
                    shot = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(shot, "seat_" + rod + "_" + reel);
                    Destroy(shot);
                    close.enabled = false;
                    yield return null;
                }
            }
            Destroy(close.gameObject);
            // by default the factory pair is in the hand whatever is equipped, and the items still fish (the same limit)
            if (AnglerMotion.FactoryGear)
                foreach (var (rod, reel, line) in new[]
                {
                    ("s_hikari_180", "mlynek1000", "g_plecionka_012_pomaranczowa_fluo"),
                    ("s_sztorm_600", "beben_sumowy", "g_zylka_018_zolta_fluo"),
                })
                {
                    Rod.Profile.Rod = rod;
                    Rod.Profile.Reel = reel;
                    Rod.Profile.Line = line;
                    AnglerMotion.ItemModels = true;
                    Rod.ApplyTackle();
                    float itemLimit = Rod.EffectiveLimit;
                    AnglerMotion.ItemModels = false;
                    Rod.ApplyTackle();
                    float end = Time.realtimeSinceStartup + 30f;
                    while ((Rod.ShownRodId != AnglerMotion.FactoryRodId || Rod.ShownReelId != AnglerMotion.FactoryReelId)
                           && Time.realtimeSinceStartup < end)
                    {
                        Rod.ApplyTackle();
                        yield return null;
                    }
                    for (int i = 0; i < 12; i++)
                        yield return null;
                    Rod.SmokeReelPose(Mathf.PI * 0.5f, false);
                    float seatGap = Vector3.Distance(Rod.SmokeReelSeat.position, Rod.SmokeReelFoot);
                    Rod.SmokeReelPose(0f, false);
                    seatGap = Mathf.Max(seatGap, Vector3.Distance(Rod.SmokeReelSeat.position, Rod.SmokeReelFoot));
                    bool items = Rod.SmokeTackleReady && Mathf.Abs(Rod.EffectiveLimit - itemLimit) < 0.0001f;
                    bool pair = Rod.ShownRodId == AnglerMotion.FactoryRodId && Rod.ShownReelId == AnglerMotion.FactoryReelId
                        && Mathf.Abs(Rod.SmokeRodLength - 2.70f) < 0.01f && seatGap < 0.0005f && Rod.SmokeLineMatchesSpool;
                    ok &= items && pair;
                    Debug.Log($"SMOKE tackle factory pair with {rod} {reel} {line}: shown {Rod.ShownRodId} + {Rod.ShownReelId}, "
                              + $"{Rod.SmokeRodLength:0.000} m, seat gap {seatGap * 1000f:0.00} mm, colour match {Rod.SmokeLineMatchesSpool}, "
                              + $"limit {Rod.EffectiveLimit:0.00} kg (items' {itemLimit:0.00}), ok {items && pair}");
                    yield return new WaitForEndOfFrame();
                    var shot = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(shot, "factory_pair_" + rod + "_" + reel);
                    Destroy(shot);
                }
            Debug.Log(ok ? "SMOKE OK (tackle fit)" : "SMOKE FAIL (tackle fit)");
            Application.Quit(ok ? 0 : 1);
        }

        /// <summary>
        /// FISHSIM_SMOKE_GRIP=1 (stage 1's grip gate): twelve shots from the angler's eyes, the crank turned 30 degrees
        /// between them; the left hand must stay within 5 mm of its place on the knob and the knob in view.
        /// </summary>
        private IEnumerator GripTurn()
        {
            EnterPlay();
            float since = Time.realtimeSinceStartup;
            while ((!ModelLibrary.Has("rods/float_ostoja") || !ModelLibrary.Has("reels/small_hokuto") || GameObject.Find("AnglerArms") == null)
                   && Time.realtimeSinceStartup - since < 90f)
                yield return null;
            if (GameObject.Find("Village") is { } village)
                village.SetActive(false);
            if (GameObject.Find("People") is { } people)
                people.SetActive(false);
            Rod.ApplyTackle();
            Player.Place(Player.World.Lake.StartPoint, 180f);
            Player.Look(180f, 22f);
            Day.Hour = 12f;
            Day.Apply();
            for (int i = 0; i < 30; i++)
                yield return null;
            var arms = GameObject.Find("AnglerArms")?.GetComponent<GripArms>();
            bool ok = arms != null;
            if (arms == null)
                Debug.Log("SMOKE FAIL grip: no GripArms on AnglerArms");
            // the shots from the angler's eyes looking down at the reel (in play the reel sits at the screen's bottom edge)
            var eyes = new GameObject("GripEyes").AddComponent<Camera>();
            eyes.depth = Player.Camera.depth + 1f;
            eyes.cullingMask = Player.Camera.cullingMask;
            eyes.nearClipPlane = 0.01f;
            eyes.fieldOfView = 45f;
            eyes.allowHDR = true;
            eyes.depthTextureMode |= DepthTextureMode.Depth;
            eyes.gameObject.AddComponent<PostFx>();
            float worst = 0f, drift = 0f;
            Vector3? knobInHand0 = null;
            var leftHand = arms != null ? arms.LeftHand : null;
            for (int step = 0; step < 12 && arms != null; step++)
            {
                float angle = step * 30f * Mathf.Deg2Rad;
                Rod.SmokeReelPose(angle, false);
                var eye = Player.Camera.transform.position;
                var at = Rod.SmokeReelSeat.position;
                eyes.transform.SetPositionAndRotation(eye, Quaternion.LookRotation(at - eye, Player.Camera.transform.up));
                for (int i = 0; i < 4; i++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                float gap = arms.LeftKnobGap;
                // the knob's place in the left hand: it must not wander as the crank goes round
                var knobInHand = leftHand != null ? leftHand.InverseTransformPoint(Rod.GripLeft.position) : Vector3.zero;
                knobInHand0 ??= knobInHand;
                float moved = Vector3.Distance(knobInHand, knobInHand0.Value) * (leftHand != null ? leftHand.lossyScale.x : 1f);
                var view = eyes.WorldToViewportPoint(Rod.GripLeft.position);
                bool seen = view.z > 0f && view.x is > 0f and < 1f && view.y is > 0f and < 1f;
                bool fits = gap >= 0f && gap <= 0.005f && moved <= 0.005f && seen;
                ok &= fits;
                worst = Mathf.Max(worst, gap);
                drift = Mathf.Max(drift, moved);
                var shot = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(shot, $"grip_crank_{step * 30:000}");
                Destroy(shot);
                Debug.Log($"SMOKE grip crank {step * 30,3} deg: wrist {gap * 1000f:0.0} mm off its place, knob moved {moved * 1000f:0.0} mm in the hand, knob in view {seen}, ok {fits}");
            }
            Destroy(eyes.gameObject);
            if (arms != null)
                Debug.Log($"SMOKE grip arms: {arms.Report()}");
            Rod.SmokeReelPose(0f, false);
            string summary = $"grip, wrist worst {worst * 1000f:0.0} mm, knob moved in the hand at most {drift * 1000f:0.0} mm";
            Debug.Log(ok ? $"SMOKE OK ({summary})" : $"SMOKE FAIL ({summary})");
            Application.Quit(ok ? 0 : 1);
        }

        /// <summary>
        /// FISHSIM_SMOKE_LINE=1 (stage 1's gates): the line's balance (a cast to 30 m drawn back in at 30, 60 and 120
        /// frames a second: the metres the crank wound equal the line that came in, within 1 %, and the retrieve takes the
        /// same game time at every rate) and the spool's capacity (the formula against the table of typical spools within
        /// 10 %, every shop reel with every shop line: a size from the name and a plausible number of metres).
        /// </summary>
        private IEnumerator LineBalance()
        {
            EnterPlay();
            bool ok = true;
            // capacity: the doc's table (reel size, line mm, metres)
            foreach (var (size, d, metres) in new (float, float, float)[]
            {
                (1000f, 0.16f, 305f), (1000f, 0.25f, 125f), (1000f, 0.30f, 87f), (1000f, 0.35f, 64f),
                (2500f, 0.16f, 480f), (2500f, 0.25f, 195f), (2500f, 0.30f, 137f), (2500f, 0.35f, 100f),
                (4000f, 0.16f, 715f), (4000f, 0.25f, 290f), (4000f, 0.30f, 205f), (4000f, 0.35f, 150f),
                (5000f, 0.16f, 970f), (5000f, 0.25f, 395f), (5000f, 0.30f, 275f), (5000f, 0.35f, 200f),
            })
            {
                float got = Core.Physics.SpoolCapacity.Metres(size, d);
                bool fits = Mathf.Abs(got - metres) <= metres * 0.1f;
                ok &= fits;
                if (!fits)
                    Debug.Log($"SMOKE FAIL capacity {size:0} / {d:0.00} mm: {got:0} m, table {metres:0} m");
            }
            int pairs = 0;
            foreach (var reel in Tackle.Reels)
            {
                float size = Core.Physics.SpoolCapacity.SizeFromName(reel.DisplayName, reel.LineCapacity);
                bool named = System.Text.RegularExpressions.Regex.IsMatch(reel.DisplayName ?? "", @"\d{3,5}");
                float thin = float.MaxValue, thick = 0f;
                foreach (var line in Tackle.Lines)
                {
                    float m = Fishing.CapacityFor(reel, line.Diameter);
                    thin = Mathf.Min(thin, m);
                    thick = Mathf.Max(thick, m);
                    pairs++;
                    // every pair holds enough for a long cast (a thin braid on a big spool may hold kilometres: the
                    // spool's volume, real anglers back it with mono), and the volume holds: metres x d^2 is the same
                    // for every line on this reel
                    float volume = m * line.Diameter * line.Diameter;
                    float expected = Core.Physics.SpoolCapacity.Metres(size, 0.25f) * 0.0625f;
                    if (m < 40f || Mathf.Abs(volume - expected) > expected * 0.02f)
                    {
                        ok = false;
                        Debug.Log($"SMOKE FAIL capacity {reel.ItemId} + {line.ItemId} ({line.Diameter:0.000} mm): {m:0} m");
                    }
                }
                if (!named)
                {
                    ok = false;
                    Debug.Log($"SMOKE FAIL capacity {reel.ItemId}: no size in the name");
                }
                Debug.Log($"SMOKE capacity {reel.ItemId} \"{reel.DisplayName}\": size {size:0}{(named ? "" : " (not in the name)")}, {thin:0}..{thick:0} m");
            }
            Debug.Log($"SMOKE capacity: {pairs} reel + line pairs");
            // the spool's lip: a cast that runs the spool low loses distance, a short one off a full spool does not
            {
                float cap = Rod.SpoolCapacityNow;
                float short10 = Rod.SpoolLipFactor(10f), half = Rod.SpoolLipFactor(cap * 0.5f), most = Rod.SpoolLipFactor(cap * 0.95f);
                bool fits = short10 > 0.995f && half < short10 && most < half && most > 0.7f;
                ok &= fits;
                Debug.Log($"SMOKE spool lip ({cap:0} m): 10 m cast x{short10:0.000}, half the spool x{half:0.000}, 95 % x{most:0.000}, ok {fits}");
            }
            ok &= DragGates();
            if (Environment.GetEnvironmentVariable("FISHSIM_SMOKE_FIGHTS") == "1")
                FightDurations();

            // balance: the same cast at three frame rates
            if (GameObject.Find("Village") is { } village)
                village.SetActive(false);
            if (GameObject.Find("People") is { } people)
                people.SetActive(false);
            Day.Hour = 12f;
            QualitySettings.vSyncCount = 0;
            float firstTime = -1f;
            foreach (int fps in new[] { 30, 60, 120 })
            {
                Time.captureDeltaTime = 1f / fps;
                Rod.Reset();
                Player.Place(Player.World.Lake.StartPoint, 180f);
                Player.Look(180f, 4f);
                for (int i = 0; i < 10; i++)
                    yield return null;
                Rod.SmokeNoBites = true;
                Rod.SmokeCast(Player.transform.position + Player.transform.forward * 30f);
                for (int i = 0; i < fps; i++)
                    yield return null;
                if (Rod.State != RodState.Waiting)
                {
                    ok = false;
                    Debug.Log($"SMOKE FAIL line {fps} fps: not waiting after the cast ({Rod.State})");
                    continue;
                }
                float start = Rod.SmokeLineLength, last = start, spoolLeft = Rod.SpoolLeft, capacity = Rod.SpoolCapacityNow;
                Rod.SmokeWound = 0;
                Rod.SmokePaid = 0;
                double woundAtLast = 0, paidAtLast = 0;
                Rod.SmokeNoBites = true;
                Rod.SmokeReel = true;
                float t = 0f;
                while (Rod.State == RodState.Waiting && t < 120f)
                {
                    last = Rod.SmokeLineLength;
                    woundAtLast = Rod.SmokeWound;
                    paidAtLast = Rod.SmokePaid;
                    t += Time.deltaTime;
                    yield return null;
                }
                Rod.SmokeReel = false;
                Rod.SmokeNoBites = false;
                float came = start - last;
                // the balance: what the crank wound less what the spool gave without it (waves, the tip's sway) is what
                // came in; the line given without the crank stays small
                float error = came > 0.01f ? Mathf.Abs((float)(woundAtLast - paidAtLast) - came) / came : 1f;
                bool fits = error < 0.01f && paidAtLast < came * 0.03f && Rod.State != RodState.Waiting && Mathf.Abs(capacity - spoolLeft - start) < 0.05f;
                if (firstTime < 0f)
                    firstTime = t;
                else
                    fits &= Mathf.Abs(t - firstTime) <= firstTime * 0.03f;
                ok &= fits;
                Debug.Log($"SMOKE line {fps} fps: line {start:0.00} -> {last:0.00} m, wound {woundAtLast:0.00} m, given without the crank {paidAtLast:0.000} m, error {error * 100f:0.00} %, retrieve {t:0.00} s (game), spool {capacity:0} m, left {spoolLeft:0.0} m, {Rod.State}, ok {fits}");
                Rod.Reset();
            }
            // the drag in a real fight: a strong fish against a light drag turns the spool and clicks at the line's speed
            Time.captureDeltaTime = 1f / 60f;
            Rod.Reset();
            Player.Place(Player.World.Lake.StartPoint, 180f);
            for (int i = 0; i < 10; i++)
                yield return null;
            Rod.SmokeCast(Player.transform.position + Player.transform.forward * 15f);
            Rod.SmokeBiteNow();
            float wait = 0f;
            while (Rod.State != RodState.Bite && wait < 30f)
            {
                if (Rod.State == RodState.Waiting)
                    Rod.SmokeBiteNow();
                wait += Time.deltaTime;
                yield return null;
            }
            if (Rod.State == RodState.Bite)
            {
                float oldDrag = Rod.DragSetting;
                Rod.DragSetting = 0.1f;
                Rod.SmokeStrike();
                float turnStart = Rod.SmokeSpoolTurn, expected = 0f, clicks = 0f, frames = 0f, paid = 0f;
                for (float tt = 0f; tt < 3f && Rod.State == RodState.Fight && Rod.Fight is { } fight; tt += Time.deltaTime)
                {
                    fight.Unbreakable = true;
                    fight.SteadyPull = 4f;
                    yield return null;
                    if (Rod.Fight is { } f2)
                    {
                        expected += f2.PayOut * Time.deltaTime / Mathf.Max(Rod.SpoolRadiusNow, 0.005f);
                        paid += f2.PayOut * Time.deltaTime;
                        if (f2.PayOut > 0f)
                        {
                            clicks += Rod.DragClicks;
                            frames++;
                        }
                    }
                }
                float turned = Rod.SmokeSpoolTurn - turnStart;
                bool spun = paid > 0.5f && Mathf.Abs(turned - expected) <= expected * 0.05f && frames > 0f && clicks / frames > 1f;
                ok &= spun;
                Debug.Log($"SMOKE drag spool: paid out {paid:0.00} m, spool turned {turned / (2f * Mathf.PI):0.0} turns (expected {expected / (2f * Mathf.PI):0.0}), radius {Rod.SpoolRadiusNow * 1000f:0.0} mm, clicks {(frames > 0f ? clicks / frames : 0f):0}/s, ok {spun}");
                Rod.DragSetting = oldDrag;
                Rod.Reset();
            }
            else
            {
                ok = false;
                Debug.Log($"SMOKE FAIL drag spool: no bite ({Rod.State})");
            }
            Time.captureDeltaTime = 0f;
            Debug.Log(ok ? "SMOKE OK (line)" : "SMOKE FAIL (line)");
            Application.Quit(ok ? 0 : 1);
        }

        /// <summary>
        /// Stage 1's drag and spool gates on the fight model alone: drag set to 1 kg, a fish pulling 1.2 kg takes line and
        /// one pulling 0.8 kg does not; a fish that takes the whole spool snaps the line at the core (never more line out
        /// than the spool holds); the retrieve slows with the wound radius rho(l); the drag's ratchet clicks at the rate the
        /// spool turns (two tempos written as WAV files to FISHSIM_SMOKE_DIR, their period measured).
        /// </summary>
        private static bool DragGates()
        {
            bool ok = true;
            var fish = new Core.FishProfile(PeakPull: 1.5f, SizeRatio: 0.5f, Aggression: 0.5f, StaminaDrain: 1f, RunLengthMult: 1f,
                BurstMult: 1.5f, BurstRate: 1f, BurstSpeed: 1.2f, CruiseSpeed: 0.42f, TurnRate: 1.5f, Agility: 3f);
            const float dt = 1f / 60f;
            foreach (float pull in new[] { 1.2f, 0.8f })
            {
                var gear = new Core.FightGear(DragMax: 2f, EffectiveLimit: 10f, RodShock: 0.3f, ReelSpeed: 1f, MaxLine: 300f);
                var model = new Core.FightModel(fish, gear, new Core.SystemRng(), 20f, 0f, 0.5f) { Unbreakable = true, SteadyPull = pull };
                float start = model.LineOut, most = start;
                for (float t = 0f; t < 20f; t += dt)
                {
                    model.Step(dt, 0.5f, false);
                    most = Mathf.Max(most, model.LineOut);
                }
                float given = most - start;
                bool fits = pull > 1f ? given > 0.5f : given < 0.01f;
                ok &= fits;
                Debug.Log($"SMOKE drag 1.0 kg, fish pulls {pull:0.0} kg: line given {given:0.00} m in 20 s, ok {fits}");
            }
            {
                var gear = new Core.FightGear(DragMax: 2f, EffectiveLimit: 10f, RodShock: 0.3f, ReelSpeed: 1f, MaxLine: 40f);
                var model = new Core.FightModel(fish, gear, new Core.SystemRng(), 20f, 0f, 0.5f) { Unbreakable = true, SteadyPull = 3f };
                var outcome = Core.FightOutcome.Ongoing;
                float most = 0f, t = 0f;
                for (; t < 300f && outcome == Core.FightOutcome.Ongoing; t += dt)
                {
                    outcome = model.Step(dt, 0.5f, false);
                    most = Mathf.Max(most, model.LineOut);
                }
                bool fits = outcome == Core.FightOutcome.SpooledOut && most <= 40f + 1e-3f;
                ok &= fits;
                Debug.Log($"SMOKE core break: {outcome} after {t:0.0} s, most line out {most:0.00} of 40 m, ok {fits}");
            }
            {
                float c = Core.Physics.SpoolCapacity.CoreRatio(2500f);
                var gear = new Core.FightGear(2f, 10f, 0.3f, 1f, 300f, c);
                var full = new Core.FightModel(fish, gear, new Core.SystemRng(), 4f, 0f, 0.5f);
                var low = new Core.FightModel(fish, gear, new Core.SystemRng(), 290f, 0f, 0.5f);
                float wantFull = Mathf.Sqrt(c * c + (1f - 4f / 300f) * (1f - c * c));
                float wantLow = Mathf.Sqrt(c * c + (1f - 290f / 300f) * (1f - c * c));
                bool fits = Mathf.Abs(full.ReelRate - wantFull) < 0.01f && Mathf.Abs(low.ReelRate - wantLow) < 0.01f && low.ReelRate < full.ReelRate * 0.75f;
                ok &= fits;
                Debug.Log($"SMOKE retrieve rho(l): 2500 core {c:0.00}, full spool {full.ReelRate:0.000} m/s, 10 m left {low.ReelRate:0.000} m/s of 1, ok {fits}");
            }
            string? dir = Environment.GetEnvironmentVariable("FISHSIM_SMOKE_DIR");
            foreach (float payOut in new[] { 0.3f, 2f })
            {
                const int rate = 22050;
                float radius = 0.02f;
                float clicks = payOut / (2f * Mathf.PI * radius) * Fishing.DragTeeth;
                var synth = new Core.Audio.Synth(rate);
                synth.Levels = new Core.Audio.AmbientLevels { Drag = 1f, DragRate = clicks };
                var buffer = new float[rate * 2];
                synth.Generate(buffer);
                // the period: the autocorrelation's highest peak between half and twice the expected lag
                // (the shortest lag within 10 % of the highest: a multiple of the period correlates as well)
                int expect = Mathf.RoundToInt(rate / clicks), best = 0;
                var sums = new double[expect * 2 + 1];
                double top = double.MinValue;
                for (int lag = expect / 2; lag <= expect * 2; lag++)
                {
                    double sum = 0;
                    for (int i = rate / 4; i + lag < buffer.Length; i++)
                        sum += buffer[i] * buffer[i + lag];
                    sums[lag] = sum;
                    top = Math.Max(top, sum);
                }
                for (int lag = expect / 2 + 1; lag < expect * 2 && best == 0; lag++)
                    if (sums[lag] >= 0.9 * top && sums[lag] >= sums[lag - 1] && sums[lag] >= sums[lag + 1])
                        best = lag;
                float measured = best > 0 ? rate / (float)best : 0f;
                bool fits = Mathf.Abs(measured - clicks) <= clicks * 0.1f;
                ok &= fits;
                Debug.Log($"SMOKE drag sound {payOut:0.0} m/s: {clicks:0} clicks/s expected, {measured:0} measured, ok {fits}");
                if (!string.IsNullOrEmpty(dir))
                    WriteWav(System.IO.Path.Combine(dir, $"drag_{payOut:0.0}ms.wav".Replace(',', '.')), buffer, rate);
            }
            return ok;
        }

        /// <summary>
        /// FISHSIM_SMOKE_FIGHTS=1: the fight model alone with the starter kit (Hokuto Sora 1000, drag 55 %, reeling all the
        /// time, unbreakable), every species at four weights from its smallest up, 20 fights each: how long a fight lasts
        /// (median, 90th percentile, longest) and the longest one's course.
        /// </summary>
        private static void FightDurations()
        {
            var reel = Tackle.Reel("mlynek1000")!;
            const float dt = 1f / 60f, drag = 0.55f;
            var gear = new Core.FightGear(reel.DragMax, 2.7f, 0.3f, reel.ReelSpeed, 306f, Core.Physics.SpoolCapacity.CoreRatio(1000f));
            Debug.Log($"SMOKE fights: reel {reel.ItemId} drag max {reel.DragMax:0.00} kg at {drag:P0}, speed {reel.ReelSpeed:0.00} m/s");
            int seed = 1;
            foreach (var sp in Tackle.AllSpecies)
            {
                foreach (float share in new[] { 0f, 0.05f, 0.15f, 0.4f })
                {
                    float weight = Mathf.Lerp(sp.MinWeight, sp.MaxWeight, share);
                    var times = new System.Collections.Generic.List<float>();
                    string worst = "";
                    float longest = -1f;
                    for (int n = 0; n < 20; n++)
                    {
                        var trace = new StringBuilder();
                        var model = new Core.FightModel(Core.FishProfile.From(sp, weight), gear, new Core.SystemRng(seed++), 15f, 0f, drag) { Unbreakable = true };
                        var outcome = Core.FightOutcome.Ongoing;
                        float t = 0f, nextLog = 0f;
                        for (; t < 240f && outcome == Core.FightOutcome.Ongoing; t += dt)
                        {
                            if (t >= nextLog)
                            {
                                nextLog += 10f;
                                trace.Append($" | {t:0}s out {model.LineOut:0.0} st {model.Stamina:0.00} T {model.Tension:0.00} {(model.Running ? "run" : "rest")}{(model.Slipping ? " slip" : "")}");
                            }
                            outcome = model.Step(dt, drag, true);
                        }
                        times.Add(t);
                        if (t > longest)
                        {
                            longest = t;
                            worst = $"{outcome}{trace}";
                        }
                    }
                    times.Sort();
                    float median = times[times.Count / 2], p90 = times[(int)(times.Count * 0.9f)];
                    var profile = Core.FishProfile.From(sp, weight);
                    Debug.Log($"SMOKE fights {sp.SpeciesName} {weight:0.000} kg (pull {profile.PeakPull:0.00} kg, burst {profile.BurstSpeed:0.00} m/s): median {median:0} s, p90 {p90:0} s, longest {longest:0} s" + (longest > 60f ? $" ; longest: {worst}" : ""));
                }
            }
        }

        private static void WriteWav(string path, float[] samples, int rate)
        {
            System.IO.Directory.CreateDirectory(System.IO.Path.GetDirectoryName(path)!);
            using var w = new System.IO.BinaryWriter(System.IO.File.Create(path));
            w.Write(Encoding.ASCII.GetBytes("RIFF"));
            w.Write(36 + samples.Length * 2);
            w.Write(Encoding.ASCII.GetBytes("WAVEfmt "));
            w.Write(16);
            w.Write((short)1);
            w.Write((short)1);
            w.Write(rate);
            w.Write(rate * 2);
            w.Write((short)2);
            w.Write((short)16);
            w.Write(Encoding.ASCII.GetBytes("data"));
            w.Write(samples.Length * 2);
            foreach (float x in samples)
                w.Write((short)Mathf.Clamp(x * 32767f, -32768f, 32767f));
        }

        private bool TryShoreView(Lake lake, out Vector3 bank, out float yaw)
        {
            bank = default;
            yaw = 0f;
            float best = float.NegativeInfinity;
            // Look for a dry point close to the village, clear of models and the pier itself.
            for (int x = -55; x <= 55; x++)
                for (int z = -20; z <= 10; z++)
                {
                    if (Mathf.Abs(x) < 8 || lake.Built(x, z, 1.5f) || !lake.IsWalkable(x, z))
                        continue;
                    float shoreDistance = -lake.InsideMetres(x, z);
                    float y = lake.HeightAt(x, z);
                    if (shoreDistance is < 1.5f or > 5f || y is < 0.12f or > 1.75f)
                        continue;
                    var point = new Vector3(x, y, z);
                    if (Player.Solids.Any(s => (s.At - point).sqrMagnitude < (s.Radius + 1.4f) * (s.Radius + 1.4f)))
                        continue;
                    // Aim on a diagonal across the water so the near shoreline stays in frame.
                    float heading = x < 0 ? 148f : 212f;
                    var forward = Quaternion.Euler(0f, heading, 0f) * Vector3.forward;
                    float water = lake.DepthAt(x + forward.x * 10f, z + forward.z * 10f);
                    if (water < 0.45f)
                        continue;
                    float slope = Mathf.Abs(lake.HeightAt(x + 1f, z) - y) + Mathf.Abs(lake.HeightAt(x, z + 1f) - y);
                    float score = -Mathf.Abs(shoreDistance - 2.8f) - slope - 0.013f * Mathf.Abs(x)
                        + 0.6f * Mathf.Max(0f, lake.WetlandAt(x, z));
                    if (score <= best)
                        continue;
                    (best, bank, yaw) = (score, point, heading);
                }
            return !float.IsNegativeInfinity(best);
        }

        /// <summary>Render the menu pictures at 17:20 and 10:00, 7 m above each pier.</summary>
        private IEnumerator Pictures()
        {
            string dir = System.IO.Path.Combine(Environment.GetEnvironmentVariable("FISHSIM_SMOKE_DIR") ?? ".", "menu");
            System.IO.Directory.CreateDirectory(dir);
            Settings.Quality = 4;
            Settings.View = 2;
            Settings.Apply(Player.Camera);
            // FISHSIM_PICTURE_ONLY=gory,zapora: only these maps; FISHSIM_PICTURE_DEBUG=1 adds shots without the height
            // fog and without any fog (to tell the haze from the water's reflection)
            var only = Environment.GetEnvironmentVariable("FISHSIM_PICTURE_ONLY")?.Split(',');
            bool debugFog = Environment.GetEnvironmentVariable("FISHSIM_PICTURE_DEBUG") == "1";
            for (int index = 0; index < Locations; index++)
            {
                if (only != null && Array.IndexOf(only, System.IO.Path.GetFileNameWithoutExtension(Lake.LocationPaths[index])) < 0)
                    continue;
                if (index > 0 || only != null)
                {
                    LoadMap(index);
                    yield return null;
                }
                float t0 = Time.realtimeSinceStartup;
                while (!Ready() && Time.realtimeSinceStartup - t0 < 300f)
                    yield return null;
                string id = System.IO.Path.GetFileNameWithoutExtension(Player.World.Lake.Location.ResourcePath);
                // like the loading screen's picture: from the bank where the angler starts, at eye height, the way the
                // start view looks (Lake.ViewYaw)
                var lake = Player.World.Lake;
                var start = lake.ViewPoint;
                var towards = new Vector2(Mathf.Sin(lake.ViewYaw * Mathf.Deg2Rad), Mathf.Cos(lake.ViewYaw * Mathf.Deg2Rad));
                if (float.TryParse(Environment.GetEnvironmentVariable("FISHSIM_PICTURE_YAW_" + id.ToUpperInvariant()), System.Globalization.NumberStyles.Float, System.Globalization.CultureInfo.InvariantCulture, out float forced))
                    towards = new Vector2(Mathf.Sin(forced * Mathf.Deg2Rad), Mathf.Cos(forced * Mathf.Deg2Rad));
                float yaw = Mathf.Atan2(towards.x, towards.y) * Mathf.Rad2Deg;
                Debug.Log($"SMOKE picture {id}: start {start}, yaw {yaw:0}");
                // the sky of the map's loading picture
                Day.SetWeatherNow(id is "gory" or "jezioro" or "pojezierze" or "wyrobisko" ? Core.Weather.Clear : Core.Weather.Cloudy);
                GameRoot.HideHud = true;
                Rod.ShowRod(false);
                bool overview = Environment.GetEnvironmentVariable("FISHSIM_PICTURE_OVERVIEW") == "1";
                foreach (var (hour, suffix, lift, pitch) in overview
                    ? new[] { (10f, "10", 0f, -3f), (12f, "over", 140f, 32f) }
                    : new[] { (16.6f, "17", 0f, -3f), (10f, "10", 0f, -3f) })
                {
                    var eye = start + Vector3.up * (1.7f + lift) - new Vector3(towards.x, 0f, towards.y) * (lift * 0.9f);
                    Player.Place(eye - Vector3.up * (Player.Eye.y - Player.transform.position.y), yaw);
                    Player.Look(yaw, pitch);
                    Player.enabled = false;   // its walking would pull the camera down to the ground
                    Day.Hour = hour;
                    Day.Apply();
                    for (int i = 0; i < 40; i++)
                        yield return null;
                    yield return new WaitForEndOfFrame();
                    var shot = ScreenCapture.CaptureScreenshotAsTexture();
                    string file = System.IO.Path.Combine(dir, $"{id}_{suffix}.jpg");
                    System.IO.File.WriteAllBytes(file, shot.EncodeToJPG(90));
                    Debug.Log($"SMOKE picture {file} {shot.width}x{shot.height}");
                    Destroy(shot);
                    if (debugFog && suffix == "10")
                        foreach (var (tag, vol, fog) in new[] { ("nohf", false, 2), ("nofog", false, 0) })
                        {
                            Settings.VolumetricFog = vol;
                            Settings.Fog = fog;
                            Settings.Apply(Player.Camera);
                            Day.Apply();
                            for (int i = 0; i < 20; i++)
                                yield return null;
                            yield return new WaitForEndOfFrame();
                            var dbg = ScreenCapture.CaptureScreenshotAsTexture();
                            System.IO.File.WriteAllBytes(System.IO.Path.Combine(dir, $"{id}_{tag}.jpg"), dbg.EncodeToJPG(90));
                            Destroy(dbg);
                            Settings.VolumetricFog = true;
                            Settings.Fog = 2;
                            Settings.Apply(Player.Camera);
                            Day.Apply();
                        }
                    Player.enabled = true;
                }
                GameRoot.HideHud = false;
                Rod.ShowRod(true);
            }
        }

        /// <summary>FISHSIM_SMOKE_HANDS=1: only the hands on the rod (while their grips are being fitted).</summary>
        public static bool HandsOnly => Environment.GetEnvironmentVariable("FISHSIM_SMOKE_HANDS") == "1";

        /// <summary>
        /// FISHSIM_SMOKE_TACKLE=1: every rod and reel model in a studio high above the map (its own layer, camera and
        /// lights, a plain grey backdrop, no fog), as the model's own textures look (no series tint): a rod whole, its
        /// handle with the reel seat and its tip; a reel from the front-left, the crank side and behind. Saved as
        /// tackle_rod_&lt;name&gt;_full / _handle / _tip and tackle_reel_&lt;name&gt;_front / _side / _back.
        /// </summary>
        /// <summary>
        /// FISHSIM_SMOKE_FISH=1: a few species in the studio (layer 30, own camera and lights): from the side and from above
        /// at three moments of the tail beat (FS/Fish's swimming wave), and the flank close up (the scales' detail).
        /// </summary>
        /// <summary>
        /// The landed fish held up before the camera in the world's light (stage 5, HDRP fish materials): fresh from the
        /// water (catch_&lt;id&gt;_wet), its skin dried by four minutes in the air (_dry), and against a low sun (_backlit:
        /// the fins let the light through).
        /// </summary>
        private IEnumerator CatchShots()
        {
            (string Name, string Id, float Kg)[] fish = { ("Okoń", "okon", 0.4f), ("Szczupak", "szczupak", 2.5f), ("Karp", "karp", 3f), ("Pstrąg potokowy", "pstrag_potokowy", 0.8f) };
            var ids = new System.Collections.Generic.List<string>();
            foreach (var f in fish) ids.Add("fish/" + f.Id);
            yield return ModelLibrary.Preload(ids);
            GameRoot.HideHud = true;
            Day.SetWeatherNow(Core.Weather.Clear);
            // a camera close to the held fish, on the angler's side, for the close-ups of its skin
            var close = new GameObject("CatchClose").AddComponent<Camera>();
            close.enabled = false;
            close.depth = Player.Camera.depth + 1f;
            close.cullingMask = Player.Camera.cullingMask;
            close.nearClipPlane = 0.01f;
            close.fieldOfView = 30f;
            close.allowHDR = true;
            close.depthTextureMode |= DepthTextureMode.Depth;
            close.gameObject.AddComponent<PostFx>();
            IEnumerator Snap(string name)
            {
                close.enabled = false;
                for (int i = 0; i < 4; i++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                var shot = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(shot, name);
                Destroy(shot);
                if (Rod.SmokeFishModel is not { } model)
                    yield break;
                var bounds = new Bounds(model.position, Vector3.zero);
                foreach (var r in model.GetComponentsInChildren<Renderer>())
                    bounds.Encapsulate(r.bounds);
                // from beyond the fish, looking back at the angler: nothing (arms, rod) between the camera and the fish
                var eye = Player.Camera.transform.position;
                var toEye = eye - bounds.center;
                toEye.y = 0f;
                var from = bounds.center + (-toEye.normalized + Vector3.up * 0.2f).normalized * Mathf.Max(bounds.size.magnitude * 1.25f, 0.4f);
                close.enabled = true;
                HdLook.SnapExposure(12);
                for (int i = 0; i < 12; i++)
                {
                    close.transform.SetPositionAndRotation(from, Quaternion.LookRotation(bounds.center - from, Vector3.up));
                    yield return null;
                }
                yield return new WaitForEndOfFrame();
                shot = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(shot, name + "_close");
                Destroy(shot);
                close.enabled = false;
            }
            // the reel and the blank in the angler's hand, from close by (the tackle studio's turning shots smear in HDRP)
            IEnumerator GearCloseUps()
            {
                Rod.Reset();
                for (int i = 0; i < 20; i++)
                    yield return null;
                var seat = Rod.SmokeReelSeat;
                var reel = new Bounds(seat.position, Vector3.zero);
                foreach (var r in seat.GetComponentsInChildren<Renderer>())
                    reel.Encapsulate(r.bounds);
                var view = Player.Camera.transform;
                var tip = Rod.Frame != null ? Rod.Frame.TransformPoint(Rod.TipRestLocal) : seat.position + view.forward;
                var blank = Vector3.Lerp(seat.position, tip, 0.1f);
                var shots = new (string Name, Vector3 At, Vector3 From, float Distance)[]
                {
                    ("gear_reel_left", reel.center, -view.right + view.up * 0.3f - view.forward * 0.25f, reel.size.magnitude * 1.7f),
                    ("gear_reel_right", reel.center, view.right + view.up * 0.35f - view.forward * 0.2f, reel.size.magnitude * 1.7f),
                    ("gear_reel_low", reel.center, -view.up * 0.8f - view.forward * 0.6f - view.right * 0.3f, reel.size.magnitude * 1.7f),
                    ("gear_blank", blank, -view.right * 0.9f + view.up * 0.4f, 0.32f),
                };
                foreach (var (name, at, dir, distance) in shots)
                {
                    var from = at + dir.normalized * Mathf.Max(distance, 0.12f);
                    close.enabled = true;
                    HdLook.SnapExposure(12);
                    for (int i = 0; i < 12; i++)
                    {
                        close.transform.SetPositionAndRotation(from, Quaternion.LookRotation(at - from, view.up));
                        yield return null;
                    }
                    yield return new WaitForEndOfFrame();
                    var shot = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(shot, name);
                    Destroy(shot);
                }
                close.enabled = false;
                Debug.Log($"SMOKE gear close-ups: reel {reel.size.magnitude:0.000} m");
            }
            foreach (float hour in new[] { 12f, 18.2f })
            {
                Day.Hour = hour;
                Day.Apply();
                Player.Place(Player.World.Lake.StartPoint, 180f);
                float yaw = 180f;
                if (hour > 15f)
                {
                    // face the low sun, so it shines through the held fish's fins
                    var sun = Shader.GetGlobalVector("_SunDirection");
                    yaw = Mathf.Atan2(sun.x, sun.z) * Mathf.Rad2Deg;
                }
                Player.Look(yaw, 4f);
                if (hour < 15f)
                    yield return GearCloseUps();
                foreach (var (name, id, kg) in fish)
                {
                    Rod.Reset();
                    yield return null;
                    Rod.SmokeCast(Player.transform.position + Player.transform.forward * 10f);
                    Rod.SmokeHook(name, kg);
                    yield return null;
                    Rod.SmokeLand();
                    Rod.SmokeAirSeconds = 0f;
                    for (float t = 0f; t < 1.2f; t += Time.unscaledDeltaTime)
                        yield return null;
                    if (Rod.State != RodState.Landed)
                    {
                        Debug.Log($"SMOKE catch {id}: not landed ({Rod.State})");
                        continue;
                    }
                    if (hour < 15f)
                    {
                        yield return Snap($"catch_{id}_wet");
                        Rod.SmokeAirSeconds = 240f;
                        yield return Snap($"catch_{id}_dry");
                        Rod.SmokeAirSeconds = 0f;
                    }
                    else
                        yield return Snap($"catch_{id}_backlit");
                    Debug.Log($"SMOKE catch {id}: shots taken at {hour:0.0} h");
                    Rod.Decide(false);
                    yield return null;
                }
            }
            Destroy(close.gameObject);
            GameRoot.HideHud = false;
        }

        private IEnumerator FishShots()
        {
            string[] species = { "okon", "szczupak", "karp", "leszcz", "pstrag_potokowy", "sum" };
            var ids = new System.Collections.Generic.List<string>();
            foreach (var sp in species) ids.Add("fish/" + sp);
            yield return ModelLibrary.Preload(ids);
            const int layer = 30;
            var root = new GameObject("FishStudio").transform;
            root.position = new Vector3(0f, 400f, 0f);
            var cam = new GameObject("StudioCamera").AddComponent<Camera>();
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = new Color(0.5f, 0.55f, 0.58f);
            cam.cullingMask = 1 << layer;
            cam.nearClipPlane = 0.005f;
            cam.fieldOfView = 30f;
            cam.enabled = false;
            foreach (var (angles, intensity) in new[] { (new Vector3(40f, -30f, 0f), 1.2f), (new Vector3(15f, 160f, 0f), 0.5f) })
            {
                var l = new GameObject("StudioLight").AddComponent<Light>();
                l.type = LightType.Directional;
                l.cullingMask = 1 << layer;
                l.intensity = intensity;
                l.transform.rotation = Quaternion.Euler(angles);
            }
            var rt = new RenderTexture(1600, 900, 24, RenderTextureFormat.ARGB32) { antiAliasing = 8 };
            cam.targetTexture = rt;
            HdLook.Studio(cam);
            var shot = new Texture2D(1600, 900, TextureFormat.RGB24, false);
            bool fog = RenderSettings.fog;
            RenderSettings.fog = false;
            void Snap(string name, Vector3 from, Vector3 at)
            {
                cam.transform.position = from;
                cam.transform.LookAt(at);
                HdLook.StudioRender(cam);
                RenderTexture.active = rt;
                shot.ReadPixels(new Rect(0, 0, 1600, 900), 0, 0);
                shot.Apply(false);
                RenderTexture.active = null;
                SaveFull(shot, name);
            }
            foreach (var sp in species)
            {
                var fish = ModelLibrary.Fish(sp);
                if (fish == null)
                {
                    Debug.Log($"SMOKE fish {sp}: no model");
                    continue;
                }
                fish.transform.SetParent(root, false);
                foreach (var t in fish.GetComponentsInChildren<Transform>(true))
                    t.gameObject.layer = layer;
                var swim = fish.GetComponent<FishSwim>();
                swim.Frequency = 0f;
                swim.Amplitude = 0.08f;
                var c = root.position;
                for (int k = 0; k < 3; k++)
                {
                    swim.SetPhase(k * 2.1f);
                    yield return null;
                    Snap($"fish_{sp}_top{k}", c + new Vector3(0f, 1.9f, 0.01f), c);
                    if (k == 0)
                        Snap($"fish_{sp}_side", c + new Vector3(1.9f, 0.15f, 0f), c);
                }
                swim.Amplitude = 0f;
                yield return null;
                Snap($"fish_{sp}_flank", c + new Vector3(0.45f, 0.06f, 0.02f), c + new Vector3(0f, 0.02f, 0.02f));
                Debug.Log($"SMOKE fish {sp}: shots taken");
                Destroy(fish);
                yield return null;
            }
            RenderSettings.fog = fog;
            Destroy(shot);
            rt.Release();
        }

        /// <summary>The forest's showcase trees (one of each kind) from about 7 m at noon: tree_&lt;kind&gt;.png and the same
        /// view with only the Meshy plant models (tree_&lt;kind&gt;_models.png).</summary>
        private IEnumerator TreeShots()
        {
            if (FindFirstObjectByType<Forest>() is { } forest && forest.ShowcaseTrees.Count > 0)
            {
                Day.SetWeatherNow(Core.Weather.Clear);
                Day.Hour = 12f;
                Day.Apply();
                GameRoot.HideHud = true;
                Rod.ShowRod(false);
                foreach (var (kind, tree) in forest.ShowcaseTrees)
                {
                    var offset = new Vector3(4f, 0f, 4f);
                    float bestClearance = float.NegativeInfinity;
                    for (int direction = 0; direction < 12; direction++)
                    {
                        float angle = direction * Mathf.PI / 6f;
                        var candidate = new Vector3(Mathf.Cos(angle), 0f, Mathf.Sin(angle)) * 7f;
                        if (Player.World.Lake.DepthAt(tree.x + candidate.x, tree.z + candidate.z) > .4f)
                            continue;
                        float clearance = 20f;
                        foreach (var (at, radius) in Player.World.Solids)
                        {
                            var relative = new Vector3(at.x - tree.x, 0f, at.z - tree.z);
                            if (relative.sqrMagnitude < .2f)
                                continue;
                            float t = Mathf.Clamp(Vector3.Dot(relative, candidate) / candidate.sqrMagnitude, .14f, 1f);
                            clearance = Mathf.Min(clearance, (relative - t * candidate).magnitude - radius);
                        }
                        if (clearance > bestClearance)
                        {
                            offset = candidate;
                            bestClearance = clearance;
                        }
                    }
                    var point = tree + offset;
                    point.y = Mathf.Max(0f, Player.World.Lake.HeightAt(point.x, point.z));
                    float yaw = Mathf.Atan2(-offset.x, -offset.z) * Mathf.Rad2Deg;
                    Player.Place(point, yaw);
                    Player.Look(yaw, -13f);
                    for (int i = 0; i < 12; i++)
                        yield return null;
                    yield return new WaitForEndOfFrame();
                    var shot = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(shot, "tree_" + kind);
                    Debug.Log($"SMOKE tree {kind} at {tree}: close-model batches drawn {Forest.CloseDrawn}");
                    Forest.CloseDrawn = 0;
                    // the same view with only the plant models (the built trees hidden)
                    Forest.OnlyModels = true;
                    for (int i = 0; i < 3; i++)
                        yield return null;
                    yield return new WaitForEndOfFrame();
                    var only = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(only, "tree_" + kind + "_models");
                    Destroy(only);
                    Forest.OnlyModels = false;
                    Destroy(shot);
                    // under the crown: 3.5 m off, looking up into the leaves (their picture, edges and density)
                    var near = tree + offset * 0.5f;
                    near.y = Mathf.Max(0f, Player.World.Lake.HeightAt(near.x, near.z));
                    Player.Place(near, yaw);
                    Player.Look(yaw, -28f);
                    for (int i = 0; i < 8; i++)
                        yield return null;
                    yield return new WaitForEndOfFrame();
                    var crown = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(crown, "tree_" + kind + "_crown");
                    Destroy(crown);
                }
                Rod.ShowRod(true);
                GameRoot.HideHud = false;
                Player.Place(Player.World.Lake.StartPoint, 180f);
            }
        }

        /// <summary>
        /// Stage 4b (vegetation on HDRP): a broad-leaved tree against the low sun (the light through the leaves,
        /// veg_backlit_*), the same tree with the sun behind the camera (veg_frontlit_*), and the meadow at the angler's
        /// feet at noon and at golden hour (veg_meadow_*: the grass's density, normals and wind).
        /// </summary>
        private IEnumerator VegetationShots()
        {
            var forest = FindFirstObjectByType<Forest>();
            // High: the smoke starts on Ultra Low (Plants 0 = no meadow grass at all)
            int quality = Settings.Quality;
            Settings.Quality = 3;
            Settings.Apply(Player.Camera);
            GameRoot.HideHud = true;
            Rod.ShowRod(false);
            Day.SetWeatherNow(Core.Weather.Clear);
            foreach (var (label, hour) in new[] { ("golden", 18.4f), ("noon", 13f) })
            {
                Day.Hour = hour;
                Day.Apply();
                yield return null;
                Day.SetWeatherNow(Core.Weather.Clear);
                var sun = RenderSettings.sun;
                var toward = sun != null ? -sun.transform.forward : Vector3.forward;   // from the scene to the sun
                var flat = new Vector3(toward.x, 0f, toward.z);
                flat = flat.sqrMagnitude > 1e-4f ? flat.normalized : Vector3.forward;
                if (forest != null)
                    foreach (var kind in new[] { "oak", "birch" })
                    {
                        if (!forest.ShowcaseTrees.TryGetValue(kind, out var tree))
                            continue;
                        foreach (var (view, side) in new[] { ("backlit", -1f), ("frontlit", 1f) })
                        {
                            // 9 m from the trunk on the side away from the sun (looking into it) or towards it
                            var point = tree + flat * (9f * side);
                            point.y = Mathf.Max(0f, Player.World.Lake.HeightAt(point.x, point.z));
                            var look = tree - point;
                            float yaw = Mathf.Atan2(look.x, look.z) * Mathf.Rad2Deg;
                            Player.Place(point, yaw);
                            Player.Look(yaw, -18f);
                            for (int i = 0; i < 12; i++)
                                yield return null;
                            yield return new WaitForEndOfFrame();
                            var shot = ScreenCapture.CaptureScreenshotAsTexture();
                            SaveFull(shot, $"veg_{view}_{kind}_{label}");
                            Destroy(shot);
                        }
                    }
                // the meadow from the start towards the land, low over the grass
                var start = Player.World.Lake.StartPoint;
                float landYaw = 0f, best = float.NegativeInfinity;
                for (int d = 0; d < 16; d++)
                {
                    float a = d * Mathf.PI / 8f;
                    var p = start + new Vector3(Mathf.Sin(a), 0f, Mathf.Cos(a)) * 12f;
                    float h = Player.World.Lake.HeightAt(p.x, p.z);
                    if (h > best) { best = h; landYaw = a * Mathf.Rad2Deg; }
                }
                Player.Place(start, landYaw);
                Player.Look(landYaw, 9f);
                for (int i = 0; i < 40; i++)   // the grass field round the new place is built on a worker
                    yield return null;
                yield return new WaitForEndOfFrame();
                Debug.Log($"SMOKE vegetation {label}: grass radius {Forest.GrassRadius:0} m, {(forest != null ? forest.GrassClumps : 0)} clumps");
                var meadow = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(meadow, "veg_meadow_" + label);
                Destroy(meadow);
                // Fixed patch selected from the terrain, independent of grass placement and LOD.
                var lake=Player.World.Lake;
                Vector3 patch=start;
                float score=float.NegativeInfinity;
                for(int dz=3;dz<=25;dz++)
                for(int dx=-20;dx<=20;dx++)
                {
                    float x=start.x+dx,z=start.z+dz,h=lake.HeightAt(x,z);
                    if(h<.35f || lake.PathDistance(x,z)<3 || lake.PadDistance(x,z)<3 || lake.CobbleAt(x,z,h)>.05f) continue;
                    var g=lake.GroundAt(x,z,h);
                    var col=lake.ColorAt(x,z,h);
                    if(col.G<=col.R*1.03f || col.G<col.B) continue;
                    float candidate=1-g.Forest-g.Sand-g.Bed-g.Path-Mathf.Abs(lake.HeightAt(x,z-2)-h)-.002f*(dz+Mathf.Abs(dx));
                    if(candidate>score){score=candidate;patch=new Vector3(x,h,z);}
                }
                Player.enabled=false;
                try
                {
                    var eye=patch+new Vector3(0,.52f,-1.45f);
                    Player.Place(eye-Vector3.up*(Player.Eye.y-Player.transform.position.y),0);
                    Player.Look(0,-12);
                    for(int i=0;i<80;i++) yield return null;
                    yield return new WaitForEndOfFrame();
                    var blades=ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(blades,"veg_detail_"+label);
                    Destroy(blades);
                    Debug.Log($"SMOKE meadow patch {patch} camera {Player.Eye}");
                }
                finally {Player.enabled=true;}
            }
            Rod.ShowRod(true);
            GameRoot.HideHud = false;
            Settings.Quality = quality;
            Settings.Apply(Player.Camera);
            Player.Place(Player.World.Lake.StartPoint, 180f);
        }

        /// <summary>FISHSIM_SMOKE_PLANTS=1: every plant model of the Meshy set alone in the studio (layer 30), 8 m (trees) or
        /// 2.5 m (shrubs) high, from the side and from below into the crown.</summary>
        private IEnumerator PlantShots()
        {
            string[] ids = { "oak", "maple", "rowan", "birch", "pine", "spruce", "willow", "hazel", "rose", "elder", "dogwood", "juniper" };
            var paths = new System.Collections.Generic.List<string>();
            foreach (var id in ids) paths.Add("plants/" + id);
            yield return ModelLibrary.Preload(paths);
            const int layer = 30;
            var root = new GameObject("PlantStudio").transform;
            root.position = new Vector3(0f, 400f, 0f);
            var cam = new GameObject("StudioCamera").AddComponent<Camera>();
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = new Color(0.62f, 0.7f, 0.78f);
            cam.cullingMask = 1 << layer;
            cam.fieldOfView = 40f;
            cam.enabled = false;
            foreach (var (angles, intensity) in new[] { (new Vector3(45f, -40f, 0f), 1.15f), (new Vector3(20f, 150f, 0f), 0.4f) })
            {
                var l = new GameObject("StudioLight").AddComponent<Light>();
                l.type = LightType.Directional;
                l.cullingMask = 1 << layer;
                l.intensity = intensity;
                l.transform.rotation = Quaternion.Euler(angles);
            }
            var rt = new RenderTexture(1200, 900, 24, RenderTextureFormat.ARGB32) { antiAliasing = 8 };
            cam.targetTexture = rt;
            HdLook.Studio(cam);
            var shot = new Texture2D(1200, 900, TextureFormat.RGB24, false);
            bool fog = RenderSettings.fog;
            RenderSettings.fog = false;
            foreach (var id in ids)
            {
                var parts = Forest.Plant(id);
                if (parts == null)
                {
                    Debug.Log($"SMOKE plant {id}: no model");
                    continue;
                }
                float height = id is "hazel" or "rose" or "elder" or "dogwood" or "juniper" ? 2.5f : 8f;
                var holder = new GameObject("Plant " + id).transform;
                holder.SetParent(root, false);
                holder.localScale = Vector3.one * height;
                foreach (var (mesh, mat) in parts)
                {
                    var go = new GameObject("part");
                    go.layer = layer;
                    go.transform.SetParent(holder, false);
                    go.AddComponent<MeshFilter>().sharedMesh = mesh;
                    go.AddComponent<MeshRenderer>().sharedMaterial = mat;
                }
                yield return null;
                var c = root.position + Vector3.up * height * 0.5f;
                cam.transform.position = c + new Vector3(0f, height * 0.05f, -height * 1.45f);
                cam.transform.LookAt(c);
                HdLook.StudioRender(cam);
                RenderTexture.active = rt;
                shot.ReadPixels(new Rect(0, 0, 1200, 900), 0, 0);
                shot.Apply(false);
                RenderTexture.active = null;
                SaveFull(shot, $"plant_{id}");
                Debug.Log($"SMOKE plant {id}: shot");
                Destroy(holder.gameObject);
                yield return null;
            }
            RenderSettings.fog = fog;
            Destroy(shot);
            rt.Release();
        }

        /// <summary>
        /// FISHSIM_SMOKE_ONLY=reeds: the shore reeds (Forest's common reed model, or the built reeds with
        /// FISHSIM_NO_REED_MODEL=1 for the "before" pictures): the clump nearest the start seen from the bank at 4 and 14 m and
        /// from the water at 18 and 45 m (the near, mid and far levels), at golden hour, along the bank, the start view over the lake, and a studio shot of the three
        /// levels side by side (reeds_*.png); logs the reed batches' instances and triangles.
        /// </summary>
        private IEnumerator LandingChecks()
        {
            foreach (var path in Lake.LocationPaths)
            {
                var loc = Compat.DataStore.Load<Data.LocationData>(path);
                if (loc == null) { _partFailed=true; continue; }
                var terrain = LakeTerrain.Load(Application.streamingAssetsPath,path);
                loc.ScaleWorld(terrain?.Scale ?? 1f);
                var lake = new Lake(loc,terrain);
                var start = lake.StartPoint;
                var plaza = loc.PlazaCenter;
                int count=0, failed=0;
                float far=0;
                var pending=new Queue<Vector2Int>();
                var seen=new HashSet<Vector2Int>();
                var origin=new Vector2Int(Mathf.RoundToInt(start.x),Mathf.RoundToInt(start.z));
                pending.Enqueue(origin);
                seen.Add(origin);
                var directions=new[]{Vector2Int.up,Vector2Int.down,Vector2Int.left,Vector2Int.right};
                while(pending.Count>0)
                {
                    var q=pending.Dequeue();
                    foreach(var dir in directions)
                    {
                        var v=q+dir;
                        if (v.sqrMagnitude>65*65 || seen.Contains(v) || !lake.IsWalkable(v.x,v.y,0f)) continue;
                        if (lake.Specs.Any(b=>b.PadRadius>0 && (b.Position.X-v.x)*(b.Position.X-v.x)+(b.Position.Y-v.y)*(b.Position.Y-v.y)<.22f*b.PadRadius*b.PadRadius)) continue;
                        seen.Add(v);
                        pending.Enqueue(v);
                    }
                }
                foreach(var spec in lake.Specs)
                {
                    if(!spec.IsFunctional && spec.Kind!=Data.BuildingKind.Smokehouse) continue;
                    count++;
                    var door=spec.DoorPoint(plaza);
                    far=Mathf.Max(far,Vector2.Distance(new Vector2(start.x,start.z),new Vector2(door.X,door.Y)));
                    if(!seen.Any(v=>(v.x-door.X)*(v.x-door.X)+(v.y-door.Y)*(v.y-door.Y)<4f))
                    {
                        Debug.Log($"SMOKE unreachable {path} {spec.Kind}");
                        failed++;
                    }
                }
                Debug.Log($"SMOKE landing {path} start {start} doors {count}, unreachable {failed}, farthest {far:F1} m");
                _partFailed |= failed!=0 || count==0 || far>60f;
                yield return null;
            }
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Hour=11f;
            Day.Apply();
            var current=Player.World.Lake;
            var hub=current.Location.PlazaCenter;
            var at=current.StartPoint;
            foreach(string name in new[]{"water","services","map"})
            {
                Player.Place(at,name=="water"?current.StartYaw:Mathf.Atan2(hub.X-at.x,hub.Y-at.z)*Mathf.Rad2Deg);
                GameRoot.ShowMapForShot=name=="map";
                for(int i=0;i<32;i++)yield return null;
                yield return new WaitForEndOfFrame();
                var pic=ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(pic,"landing_"+name);
                Destroy(pic);
            }
            GameRoot.ShowMapForShot=false;
            Player.Place(at,current.StartYaw);
        }

        private IEnumerator ReedShots()
        {
            var lake = Player.World.Lake;
            var forest = FindFirstObjectByType<Forest>();
            if (forest == null || forest.ReedSpots.Count == 0)
            {
                Debug.Log("SMOKE reeds: none on this map");
                yield break;
            }
            Day.SetWeatherNow(Core.Weather.Clear);
            GameRoot.HideHud = true;
            Rod.ShowRod(false);
            var start = lake.StartPoint;
            var reed = forest.ReedSpots[0];
            foreach (var r in forest.ReedSpots)
                if ((r - start).sqrMagnitude < (reed - start).sqrMagnitude)
                    reed = r;
            // the way back onto the bank: the direction from the clump with the most dry ground 4-40 m out
            var back = Vector3.forward;
            int bestDry = -1;
            for (int k = 0; k < 24; k++)
            {
                float a = k * Mathf.PI / 12f;
                var d = new Vector3(Mathf.Cos(a), 0f, Mathf.Sin(a));
                int dry = 0;
                foreach (float m in new[] { 4f, 8f, 14f, 24f, 40f })
                    if (lake.HeightAt(reed.x + d.x * m, reed.z + d.z * m) > 0.05f)
                        dry++;
                if (dry > bestDry)
                {
                    bestDry = dry;
                    back = d;
                }
            }
            Debug.Log($"SMOKE reeds: {forest.ReedSpots.Count} clumps, looking at {reed} from {back} ({bestDry}/5 dry), model {(Forest.ReedLevels != null ? "yes" : "no")}");
            IEnumerator Shot(string name, Vector3 eye, Vector3 target, float hour)
            {
                Day.Hour = hour;
                Day.Apply();
                var d = target - eye;
                float yaw = Mathf.Atan2(d.x, d.z) * Mathf.Rad2Deg;
                float pitch = -Mathf.Atan2(d.y, new Vector2(d.x, d.z).magnitude) * Mathf.Rad2Deg;
                Player.Place(eye - Vector3.up * (Player.Eye.y - Player.transform.position.y), yaw);
                Player.Look(yaw, pitch);
                Player.enabled = false;
                for (int frame = 0; frame < 30; frame++)
                    yield return null;
                Forest.Stats = new System.Collections.Generic.Dictionary<string, (long, long, bool)>();
                yield return null;
                yield return null;
                foreach (var (key, st) in Forest.Stats)
                    if (key.StartsWith("Reed") || key.StartsWith("reed"))
                        Debug.Log($"SMOKE reeds {name} {key}: {st.Instances} instances, {st.Triangles / 1e6:0.00} M triangles");
                Forest.Stats = null;
                Player.enabled = true;
                yield return new WaitForEndOfFrame();
                var shot = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(shot, "reeds_" + name);
                Destroy(shot);
            }
            Vector3 Bank(float m)
            {
                var p = reed + back * m;
                p.y = Mathf.Max(0f, lake.HeightAt(p.x, p.z)) + 1.65f;
                return p;
            }
            var aim = reed + Vector3.up * 1.2f;
            yield return Shot("close", Bank(4f), aim, 12f);
            yield return Shot("mid", Bank(14f), aim, 12f);
            // from the water (as from the boat): the mid and far levels against the bank
            Vector3 Water(float m)
            {
                var p = reed - back * m;
                p.y = Mathf.Max(0f, lake.HeightAt(p.x, p.z)) + 1.2f;
                return p;
            }
            yield return Shot("boat", Water(18f), aim + Vector3.up * 0.2f, 12f);
            yield return Shot("far", Water(45f), aim + Vector3.up * 0.2f, 12f);
            yield return Shot("golden", Bank(5f), aim + Vector3.up * 0.4f, 17.3f);
            var side = new Vector3(-back.z, 0f, back.x);
            var flank = Bank(3f) + side * 6f;
            flank.y = Mathf.Max(0f, lake.HeightAt(flank.x,flank.z)) + 1.65f;
            yield return Shot("along", flank, aim - side * 4f, 12f);
            var startEye = start + Vector3.up * 1.65f;
            startEye.y = Mathf.Max(0f, lake.HeightAt(start.x, start.z)) + 1.65f;
            float startYaw = lake.StartYaw * Mathf.Deg2Rad;
            yield return Shot("start", startEye, startEye + new Vector3(Mathf.Sin(startYaw), -0.12f, Mathf.Cos(startYaw)) * 20f, 12f);
            yield return Shot("start_reed", startEye, aim, 12f);
            // the studio: near, mid and far levels side by side
            if (Forest.ReedLevels is { } levels)
            {
                const int layer = 30;
                var root = new GameObject("ReedStudio").transform;
                root.position = new Vector3(0f, 400f, 0f);
                var cam = new GameObject("StudioCamera").AddComponent<Camera>();
                cam.clearFlags = CameraClearFlags.SolidColor;
                cam.backgroundColor = new Color(0.62f, 0.7f, 0.78f);
                cam.cullingMask = 1 << layer;
                cam.fieldOfView = 30f;
                cam.enabled = false;
                var lights = new System.Collections.Generic.List<GameObject>();
                foreach (var (angles, intensity) in new[] { (new Vector3(45f, -40f, 0f), 1.15f), (new Vector3(20f, 150f, 0f), 0.4f) })
                {
                    var l = new GameObject("StudioLight").AddComponent<Light>();
                    l.type = LightType.Directional;
                    l.cullingMask = 1 << layer;
                    l.intensity = intensity;
                    l.transform.rotation = Quaternion.Euler(angles);
                    lights.Add(l.gameObject);
                }
                int i = 0;
                foreach (var mesh in new[] { levels.Near, levels.Mid, levels.Far })
                {
                    var go = new GameObject("reed " + mesh.name) { layer = layer };
                    go.transform.SetParent(root, false);
                    go.transform.localPosition = new Vector3((i++ - 1) * 1.7f, 0f, 0f);
                    go.AddComponent<MeshFilter>().sharedMesh = mesh;
                    var mr = go.AddComponent<MeshRenderer>();
                    mr.sharedMaterial = forest.ReedMat;
                    var block = new MaterialPropertyBlock();
                    block.SetVector("_Tint", Vector4.one);
                    mr.SetPropertyBlock(block);
                    Debug.Log($"SMOKE reeds level {mesh.name}: {mesh.GetIndexCount(0) / 3} triangles, {mesh.vertexCount} vertices, colours {mesh.HasVertexAttribute(UnityEngine.Rendering.VertexAttribute.Color)}, bounds {mesh.bounds.size}");
                }
                var rt = new RenderTexture(1600, 1000, 24, RenderTextureFormat.ARGB32) { antiAliasing = 8 };
                cam.targetTexture = rt;
                bool fog = RenderSettings.fog;
                RenderSettings.fog = false;
                var c = root.position + Vector3.up * 1.45f;
                cam.transform.position = c + new Vector3(0f, 0.1f, -9.5f);
                cam.transform.LookAt(c);
                yield return null;
                cam.Render();
                RenderTexture.active = rt;
                var shot = new Texture2D(1600, 1000, TextureFormat.RGB24, false);
                shot.ReadPixels(new Rect(0, 0, 1600, 1000), 0, 0);
                shot.Apply(false);
                RenderTexture.active = null;
                SaveFull(shot, "reeds_levels");
                RenderSettings.fog = fog;
                Destroy(shot);
                rt.Release();
                Destroy(cam.gameObject);
                foreach (var l in lights)
                    Destroy(l);
                Destroy(root.gameObject);
            }
            GameRoot.HideHud = false;
        }

        /// <summary>
        /// FISHSIM_SMOKE_RETRIEVE=1: the user's three posed anglers (anglers/spinning|feeder|casting_retrieve, RetrieveRig)
        /// on the pier, played through a scripted sequence in steps of 0.1 s: reeling, the bail opened, the cast (the rod
        /// back and forward), the bail shut, a fast retrieve with the rod raised. Every other step is filmed from the side,
        /// at the reel and from the angler's eyes: retrieve_&lt;kind&gt;_&lt;camera&gt;_&lt;nnn&gt;.
        /// </summary>
        /// <summary>
        /// FISHSIM_SMOKE_VILLAGE=1: a street lamp by day and night, the rowboat's oars, the village from above and the pier
        /// at night (village_*.png).
        /// </summary>
        private IEnumerator VillageShots(bool facades=false, bool benchmark=false)
        {
            var lake = Player.World.Lake;
            Settings.Quality = 3;
            Settings.Apply(Player.Camera);
            Day.SetWeatherNow(Core.Weather.Clear);
            GameRoot.HideHud = true;
            Rod.ShowRod(false);
            IEnumerator Shot(string name, Vector3 eye, Vector3 target, float hour)
            {
                Day.Hour = hour;
                Day.Apply();
                var d = target - eye;
                float yaw = Mathf.Atan2(d.x, d.z) * Mathf.Rad2Deg;
                float pitch = -Mathf.Atan2(d.y, new Vector2(d.x, d.z).magnitude) * Mathf.Rad2Deg;
                Player.Place(eye - Vector3.up * (Player.Eye.y - Player.transform.position.y), yaw);
                Player.Look(yaw, pitch);
                Player.enabled = false;   // its walking would pull the camera down to the ground
                for (int frame = 0; frame < 30; frame++)
                    yield return null;
                Player.enabled = true;
                yield return new WaitForEndOfFrame();
                var tex = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(tex, name);
                Destroy(tex);
            }
            if (benchmark)
            {
                var center=lake.Location.PlazaCenter;
                var focus=new Vector3(center.X,lake.HeightAt(center.X,center.Y)+2f,center.Y);
                _perfRec=new PerfRecorders();
                try
                {
                    foreach (var offset in new[]{new Vector3(14,12,-18),new Vector3(-29,21,34)})
                    {
                        string label=offset.x>0 ? "square" : "skyline";
                        yield return Shot(label,focus+offset,focus,11f);
                        Player.enabled=false;
                        var townRoot=FindAnyObjectByType<Village>();
                        var groups=townRoot.GetComponentsInChildren<LODGroup>()
                            .Where(g=>g.lodCount==2 && Mathf.Abs(g.GetLODs()[0].screenRelativeTransitionHeight-Village.TimberDetail)<.001f).ToArray();
                        var displays=townRoot.GetComponentsInChildren<Transform>().Where(t=>t.name=="Merchandise").ToArray();
                        void Range(float threshold)
                        {
                            foreach(var group in groups)
                            {
                                var levels=group.GetLODs();
                                levels[0].screenRelativeTransitionHeight=threshold;
                                group.SetLODs(levels);
                            }
                        }
                        try
                        {
                            yield return PerfMeasure(150,45,s=>Debug.Log($"SMOKE villageperf {label} full {s}"));
                            Range(.30f);
                            yield return PerfMeasure(150,45,s=>Debug.Log($"SMOKE villageperf {label} short {s}"));
                            Range(Village.TimberDetail);
                            foreach(var t in displays)t.gameObject.SetActive(false);
                            yield return PerfMeasure(150,45,s=>Debug.Log($"SMOKE villageperf {label} bare {s}"));
                        }
                        finally
                        {
                            Range(Village.TimberDetail);
                            foreach(var t in displays)t.gameObject.SetActive(true);
                        }
                        yield return PerfMeasure(150,45,s=>Debug.Log($"SMOKE villageperf {label} repeat {s}"));
                    }
                }
                finally
                {
                    Player.enabled=true;
                    _perfRec.Dispose();
                    _perfRec=null;
                    GameRoot.HideHud=false;
                    Rod.ShowRod(true);
                }
                yield break;
            }
            if (facades)
            {
                var town=FindAnyObjectByType<Village>();
                var notice=FindAnyObjectByType<Camp>().transform.Find("NoticeBoard");
                if(notice!=null)
                    yield return Shot("notice",notice.position+notice.forward*2.35f+Vector3.up*1.68f,notice.position+Vector3.up*1.44f,11f);
                else _partFailed=true;
                foreach (var spec in lake.Specs.Where(b=>b.IsFunctional || b.Kind==Data.BuildingKind.Smokehouse || b.Kind==Data.BuildingKind.House).GroupBy(b=>b.Kind).Select(g=>g.First()))
                {
                    var holder=town.transform.Find(spec.Kind.ToString());
                    if (holder==null) { _partFailed=true; continue; }
                    var renderers=holder.GetComponentsInChildren<Renderer>(true);
                    var anchor=holder.position;
                    bool kiln=spec.Kind==Data.BuildingKind.Smokehouse;
                    var aim=anchor+Vector3.up*(kiln ? 2.03f : 2.55f);
                    var eye=anchor+holder.forward*(kiln ? 5.85f : 9f)+holder.right*(kiln ? 3.28f : 2.2f);
                    eye.y=Mathf.Max(anchor.y,lake.HeightAt(eye.x,eye.z))+1.68f;
                    var label="house_"+spec.Kind;
                    if(holder.Find("Merchandise") is { } display)
                    {
                        Debug.Log($"SMOKE stand {spec.Kind} {display.childCount} items");
                        var target=display.TransformPoint(new Vector3(2.22f,1.79f,2.24f));
                        yield return Shot("wares_"+spec.Kind,target+holder.forward*2.86f-holder.right*.34f,target,11f);
                    }
                    var found=renderers.SelectMany(r=>r.sharedMaterials).Where(m=>m!=null).Distinct().ToArray();
                    Debug.Log($"SMOKE facade {spec.Kind} {string.Join(", ",found.Select(m=>m.name+"="+m.shader.name))}");
                    if(kiln) _partFailed |= !found.Any(m=>m.name.Contains("weathered_brown_planks"));
                    if (spec.Kind is Data.BuildingKind.Tackle or Data.BuildingKind.FishBuyer or Data.BuildingKind.House)
                    {
                        var saved=renderers.Select(r=>r.sharedMaterials).ToArray();
                        for(int j=0;j<renderers.Length;j++)
                            renderers[j].sharedMaterials=saved[j].Select(Village.SmokeSource).ToArray();
                        yield return Shot(label+"_original",eye,aim,11f);
                        for(int j=0;j<renderers.Length;j++) renderers[j].sharedMaterials=saved[j];
                    }
                    yield return Shot(label,eye,aim,11f);
                    if(kiln || spec.Kind==Data.BuildingKind.Office)
                    {
                        var point=anchor+holder.right*(kiln ? .88f : 2.9f)+Vector3.up*1.52f;
                        float wall=kiln ? 1.65f : 3.2f;
                        var detail=point+holder.forward*(wall+1.55f)+holder.right*.58f;
                        yield return Shot(label+"_dry",detail,point+holder.forward*wall,11f);
                        Day.SetWeatherNow(Core.Weather.Rain);
                        yield return Shot(label+"_rain",detail,point+holder.forward*wall,11f);
                        Day.SetWeatherNow(Core.Weather.Clear);
                    }
                    if(kiln)
                    {
                        yield return Shot(label+"_near",anchor+holder.forward*4.3f+Vector3.up*1.7f,anchor+Vector3.up*1.71f,13f);
                        yield return Shot(label+"_evening",eye,aim,17.4f);
                        yield return Shot(label+"_far",anchor+holder.forward*16f+Vector3.up*3f,aim,11f);
                    }
                }
                Player.enabled=true;
                Player.Place(lake.StartPoint,lake.StartYaw);
                GameRoot.HideHud=false;
                Rod.ShowRod(true);
                yield break;
            }
            // the street lamp nearest the square
            GameObject? lamp = null;
            var sq = lake.Location.PlazaCenter;
            foreach (var t in FindObjectsByType<Transform>(FindObjectsSortMode.None))
                if (t.name == "StreetLamp" && (lamp == null || new Vector2(t.position.x - sq.X, t.position.z - sq.Y).sqrMagnitude < new Vector2(lamp.transform.position.x - sq.X, lamp.transform.position.z - sq.Y).sqrMagnitude))
                    lamp = t.gameObject;
            Debug.Log($"SMOKE village: street lamp {(lamp != null ? lamp.transform.position.ToString() : "none")}");
            if (lamp != null)
            {
                var p = lamp.transform.position;
                var from = p + new Vector3(3.2f, 0f, 3.2f);
                from.y = lake.HeightAt(from.x, from.z) + 1.7f;
                yield return Shot("village_lamp_day", from, p + Vector3.up * 1.9f, 12f);
                yield return Shot("village_lamp_night", from, p + Vector3.up * 1.9f, 23f);
            }
            GameObject? post = null;
            foreach (var t in FindObjectsByType<Transform>(FindObjectsSortMode.None))
                if (t.name == "Signpost" && t.parent != null && t.parent.name == "Signpost" && (post == null || new Vector2(t.position.x - sq.X, t.position.z - sq.Y).sqrMagnitude < new Vector2(post.transform.position.x - sq.X, post.transform.position.z - sq.Y).sqrMagnitude))
                    post = t.gameObject;
            Debug.Log($"SMOKE village: signpost {(post != null ? post.transform.position.ToString() : "none")}");
            if (post != null)
            {
                var p = post.transform.position;
                var from = p + new Vector3(2.4f, 0f, 2.4f);
                from.y = lake.HeightAt(from.x, from.z) + 1.7f;
                yield return Shot("village_signpost", from, p + Vector3.up * 1.6f, 12f);
            }
            var deck = WorldView.PierDeck;
            yield return Shot("village_festoon_day", new Vector3(0f, deck + 1.7f, 2.2f), new Vector3(0f, deck + 3.9f, -0.4f), 12f);
            yield return Shot("village_festoon_night", new Vector3(0f, deck + 1.7f, 2.2f), new Vector3(0f, deck + 3.9f, -0.4f), 23f);
            var oar = GameObject.Find("OarR");
            if (oar != null)
            {
                var p = oar.transform.position;
                yield return Shot("village_oars", new Vector3(p.x + 4f, WorldView.PierDeck + 1.7f, p.z - 1f), p, 12f);
            }
            var plaza = lake.Location.PlazaCenter;
            var square = new Vector3(plaza.X, lake.HeightAt(plaza.X, plaza.Y), plaza.Y);
            var high = square + new Vector3(30f, 25f, 30f);
            yield return Shot("village_above", high, square, 12f);
            yield return Shot("village_square_day", square + new Vector3(7f, 1.7f, 5f), square + new Vector3(-2f, 0f, -2f), 11f);
            yield return Shot("village_cobbles_close", square + new Vector3(2.5f, 1.7f, 1.5f), square + new Vector3(0.5f, 0f, 0.3f), 11f);
            yield return Shot("village_square_night", square + new Vector3(10f, 1.7f, 8f), square + Vector3.up * 1.5f, 23f);
            // every flat-coloured thing (no picture on any material) within 200 m of the square, by its path
            {
                var flat = new System.Collections.Generic.Dictionary<string, int>();
                foreach (var rend in FindObjectsByType<Renderer>(FindObjectsSortMode.None))
                {
                    if (!rend.enabled || !rend.gameObject.activeInHierarchy || rend is LineRenderer)
                        continue;
                    var c = rend.bounds.center;
                    if ((new Vector2(c.x, c.z) - new Vector2(plaza.X, plaza.Y)).magnitude > 200f && Mathf.Abs(c.x) + Mathf.Abs(c.z - 0f) > 40f)
                        continue;
                    bool textured = false;
                    foreach (var m in rend.sharedMaterials)
                    {
                        if (m == null)
                            continue;
                        foreach (var prop in m.GetTexturePropertyNames())
                            if (m.GetTexture(prop) is { } tex && tex.width > 8 && prop != "_AOMap")
                            {
                                textured = true;
                                break;
                            }
                        if (textured)
                            break;
                    }
                    if (textured)
                        continue;
                    var path = rend.name;
                    for (var t = rend.transform.parent; t != null && t.parent != null; t = t.parent)
                        path = t.name + "/" + path;
                    string shader = rend.sharedMaterial != null ? rend.sharedMaterial.shader.name : "-";
                    path += "  [" + shader + "]";
                    flat[path] = flat.TryGetValue(path, out int n) ? n + 1 : 1;
                }
                foreach (var kv in flat.OrderByDescending(k => k.Value))
                    Debug.Log($"SMOKE flat {kv.Value}x {kv.Key}");
                // what kinds of things the village is made of: one line per distinct path (shader, pictures)
                var kinds = new System.Collections.Generic.Dictionary<string, int>();
                foreach (var rend in FindObjectsByType<Renderer>(FindObjectsSortMode.None))
                {
                    var c = rend.bounds.center;
                    if (!rend.enabled || (new Vector2(c.x, c.z) - new Vector2(plaza.X, plaza.Y)).magnitude > 120f)
                        continue;
                    var t = rend.transform;
                    string path = t.name;
                    for (var p = t.parent; p != null && p.parent != null; p = p.parent)
                        path = p.name + "/" + path;
                    if (path.Contains("characters/") || path.StartsWith("Village/") && path.Contains("buildings/"))
                        continue;
                    // cut model internals: keep up to the first three levels
                    var parts = path.Split('/');
                    path = string.Join("/", parts.Take(3));
                    var m = rend.sharedMaterial;
                    string tex = m != null && m.HasProperty("_MainTex") && m.GetTexture("_MainTex") is { } mt ? mt.name : m != null && m.HasProperty("baseColorTexture") && m.GetTexture("baseColorTexture") is { } bt ? bt.name : "-";
                    path += $"  [{(m != null ? m.shader.name : "-")} | {tex}]";
                    kinds[path] = kinds.TryGetValue(path, out int n) ? n + 1 : 1;
                }
                foreach (var kv in kinds.OrderBy(k => k.Key))
                    Debug.Log($"SMOKE kind {kv.Value}x {kv.Key}");
            }
            // Poly Haven's things in the village (Dressing): each kind nearest the square, seen from 3.5 m
            foreach (var id in new[] { "wooden_picnic_table", "wooden_barrels_01", "tree_stump_02", "painted_wooden_bench", "rock_moss_set_01", "fern_02",
                                       "Tent", "MarketTent", "Stall", "Crates", "NoticeBoard", "SeatLog", "Landmark chapel", "Landmark tower",
                                       // the user's Meshy props (Dressing.MeshySize; the camp's round the angler's fire)
                                       "props/campfire_tripod", "props/camping_tent", "props/camp_chair", "props/tackle_box", "props/notice_board",
                                       "ForagePorcini", "ForageChanterelle", "ForageBlueberry", "props/hand_cart", "props/fish_drying_rack",
                                       "props/beehive", "props/wheelbarrow", "props/roadside_shrine", "props/hand_water_pump", "props/fallen_log",
                                       "props/hunting_stand", "props/anthill", "props/canoe", "props/net_rack", "props/grey_heron",
                                       "props/mallard_duck", "props/mute_swan", "props/lifebuoy", "props/mooring_post" })
            {
                Transform? near = null;
                foreach (var t in FindObjectsByType<Transform>(FindObjectsSortMode.None))
                    if (t.name == id && t.parent != null && (t.parent.name == "Dressing" || char.IsUpper(id[0]) || id.StartsWith("props/"))
                        && (near == null || (new Vector2(t.position.x, t.position.z) - new Vector2(plaza.X, plaza.Y)).sqrMagnitude
                            < (new Vector2(near.position.x, near.position.z) - new Vector2(plaza.X, plaza.Y)).sqrMagnitude))
                        near = t;
                if (near == null)
                    continue;
                // from the side with the most open ground (the camera ended in a wall or a trunk)
                var eye = near.position;
                for (int k = 0; k < 8; k++)
                {
                    var e = near.position + Quaternion.Euler(0f, 35f + k * 45f, 0f) * near.forward * 3.2f;
                    if (Physics.Linecast(near.position + Vector3.up * 0.8f, e + Vector3.up * 1.6f) || !lake.IsWalkable(e.x, e.z, 0f)
                        || Player.Grounds != null && Player.Grounds.IsBlocked(e.x, e.z))
                        continue;
                    bool clear = true;
                    foreach (var tr in FindObjectsByType<Renderer>(FindObjectsSortMode.None))
                        if (tr.bounds.Contains(e + Vector3.up * 1.6f) && tr.bounds.size.magnitude < 15f && !tr.transform.IsChildOf(near))
                        {
                            clear = false;
                            break;
                        }
                    if (clear)
                    {
                        eye = e;
                        break;
                    }
                }
                eye.y = Mathf.Max(lake.HeightAt(eye.x, eye.z), 0f) + 1.6f;   // over the water for the swimming birds
                yield return Shot("village_prop_" + id.Replace('/', '_'), eye, near.position + Vector3.up * 0.4f, 11f);
            }
            // the angler's camp round the fire by the pier (Camp.Pitch: the user's Meshy tent, tripod, chair...)
            if (FindObjectsByType<Transform>(FindObjectsSortMode.None).FirstOrDefault(t => t.name == "CampGear") is { } gear)
            {
                var fire = gear.parent.GetComponentsInChildren<Campfire>().OrderBy(f => (f.transform.position - gear.position).sqrMagnitude).FirstOrDefault();
                var c = fire != null ? fire.transform.position : gear.position;
                Debug.Log($"SMOKE camp at {c}");
                yield return Shot("village_camp_day", c + new Vector3(4.5f, 2.4f, -3.5f), c + Vector3.up * 0.4f, 11f);
                yield return Shot("village_camp_back", c + new Vector3(-4f, 2.2f, 5.5f), c + Vector3.up * 0.4f, 11f);
                yield return Shot("village_camp_night", c + new Vector3(4.5f, 2.4f, -3.5f), c + Vector3.up * 0.4f, 22.5f);
            }
            // the trades' keepers: the user's Meshy fisherman
            var keeper = FindObjectsByType<Person>(FindObjectsSortMode.None)
                .Where(p => p.name == "Villager " + Person.Fisherman)
                .OrderBy(p => (new Vector2(p.transform.position.x, p.transform.position.z) - new Vector2(plaza.X, plaza.Y)).sqrMagnitude)
                .FirstOrDefault();
            Debug.Log($"SMOKE village: keepers {FindObjectsByType<Person>(FindObjectsSortMode.None).Count(p => p.name == "Villager " + Person.Fisherman)}");
            if (keeper != null)
            {
                var k = keeper.transform;
                var front = k.position + k.forward * 2.6f + k.right * 0.8f;
                front.y = k.position.y + 1.65f;
                yield return Shot("village_keeper", front, k.position + Vector3.up * 1.15f, 11f);
            }
            // the angler walks from a house's door path straight at the house: up its stairs, stopped by its wall
            var house = FindObjectsByType<Transform>(FindObjectsSortMode.None)
                .Where(t => t.parent != null && t.parent.parent == null && t.parent.name == "Village"
                            && (t.name == "House" || t.name == "Office" || t.name == "Tackle" || t.name == "General"))
                .OrderBy(t => (new Vector2(t.position.x, t.position.z) - new Vector2(plaza.X, plaza.Y)).sqrMagnitude)
                .FirstOrDefault();
            if (house != null)
            {
                var fwd = house.forward;
                fwd.y = 0f;
                fwd.Normalize();
                var startAt = house.position + fwd * 9f;
                startAt.y = lake.HeightAt(startAt.x, startAt.z);
                Day.Hour = 12f;
                Day.Apply();
                Player.Place(startAt, Mathf.Atan2(-fwd.x, -fwd.z) * Mathf.Rad2Deg);
                Player.enabled = false;
                for (int i = 0; i < 300; i++)
                {
                    Player.Walk(-fwd * 2.3f * (1f / 60f), 1f / 60f);
                    if (i % 30 == 0)
                    {
                        var q = Player.transform.position;
                        Debug.Log($"SMOKE village walk {house.name}: {(new Vector2(q.x, q.z) - new Vector2(house.position.x, house.position.z)).magnitude:0.00} m from its middle, feet {q.y - house.position.y:+0.00;-0.00} m (ground {lake.HeightAt(q.x, q.z) - house.position.y:+0.00;-0.00}), floor {Player.Grounds?.FloorAt(q.x, q.z) - house.position.y:0.00}");
                    }
                    if (i % 10 == 0)
                        yield return null;
                }
                Player.Look(Mathf.Atan2(-fwd.x, -fwd.z) * Mathf.Rad2Deg + 150f, 15f);
                for (int frame = 0; frame < 20; frame++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                var stairs = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(stairs, "village_stairs");
                Destroy(stairs);
                Player.enabled = true;
            }
            yield return Shot("village_pier_night", new Vector3(0f, WorldView.PierDeck + 1.7f, 4f), new Vector3(0f, 1f, -30f), 23f);
            GameRoot.HideHud = false;
            Rod.ShowRod(true);
        }

        private IEnumerator RetrieveShots()
        {
            string[] kinds = { "spinning", "feeder", "casting" };
            var ids = new System.Collections.Generic.List<string>();
            foreach (var k in kinds) ids.Add("anglers/" + k + "_retrieve");
            yield return ModelLibrary.Preload(ids);
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Hour = 11f;
            Day.Apply();
            GameRoot.HideHud = true;
            Rod.ShowRod(false);
            Player.Place(new Vector3(0f, WorldView.PierDeck, -20f), 180f);      // the player out of the way
            var cam = new GameObject("RetrieveCamera").AddComponent<Camera>();
            cam.cullingMask = Player.Camera.cullingMask;
            cam.nearClipPlane = 0.01f;
            cam.allowHDR = true;
            cam.enabled = false;
            cam.gameObject.AddComponent<PostFx>();
            var rt = new RenderTexture(960, 540, 24, RenderTextureFormat.ARGB32) { antiAliasing = 4 };
            cam.targetTexture = rt;
            var shot = new Texture2D(960, 540, TextureFormat.RGB24, false);
            foreach (var kind in kinds)
            {
                var model = ModelLibrary.Spawn("anglers/" + kind + "_retrieve");
                if (model == null)
                {
                    Debug.Log($"SMOKE retrieve {kind}: no model");
                    continue;
                }
                var root = model.transform;
                root.position = new Vector3(0f, WorldView.PierDeck, 3f);
                root.rotation = Quaternion.identity;
                // face the lake: the rod's tip towards -z (the pier's end)
                var tip = ModelLibrary.Find(root, "Wedka/Szczytowka");
                if (tip != null && tip.position.z > root.position.z)
                    root.rotation = Quaternion.Euler(0f, 180f, 0f);
                var rig = RetrieveRig.Attach(model);
                if (rig == null)
                {
                    Debug.Log($"SMOKE retrieve {kind}: no rig");
                    Destroy(model);
                    continue;
                }
                rig.Tracing = true;
                var head = ModelLibrary.Find(root, "Head");
                var reel = ModelLibrary.Find(root, "Kolowrotek") ?? root;
                int frame = 0;
                float crank = 0f;
                for (float t = 0f; t <= 8f + 1e-3f; t += 0.1f)
                {
                    // the sequence
                    float speed = t < 2f ? 1.2f : t < 5.2f ? 0f : 2f;           // crank turns a second
                    crank += speed * Mathf.PI * 2f * 0.1f;
                    if (Day.Weather != Core.Weather.Clear) Day.SetWeatherNow(Core.Weather.Clear);
                    rig.Crank = crank;
                    if (t >= 2f && t < 5.2f)
                        rig.Cast(t - 2f);            // bail, both hands to the rod, back over the shoulder and forward
                    else
                    {
                        rig.Bail = 0f;
                        rig.ButtHold = 0f;
                        rig.Lift = t < 2f ? 0f : Mathf.SmoothStep(6f, 18f, (t - 5.2f) / 1.2f);
                    }
                    yield return null;          // the rig moves (LateUpdate)
                    yield return null;
                    if (frame % 5 == 0 || t < 0.45f)
                        Debug.Log($"RETRIEVE {kind} t {t:0.0} miss L {rig.LeftMiss:0.000} R {rig.RightMiss:0.000} {rig.Trace}");
                    if (frame % 2 == 0)
                    {
                        var r = root;
                        var reelAt = reel.position;
                        var views = new (string Name, Vector3 From, Vector3 At, float Fov)[]
                        {
                            ("side", r.position + r.right * -2.4f + r.forward * 0.6f + Vector3.up * 1.35f, r.position + Vector3.up * 1.15f + r.forward * 0.4f, 45f),
                            ("reel", reelAt + r.right * -0.45f + r.forward * 0.25f + Vector3.up * 0.12f, reelAt, 40f),
                            ("eyes", (head != null ? head.position : r.position + Vector3.up * 1.65f) + r.forward * 0.2f + Vector3.up * 0.05f,
                                reelAt + r.forward * 0.25f, 62f),
                        };
                        foreach (var (vn, from, at, fov) in views)
                        {
                            cam.fieldOfView = fov;
                            cam.transform.position = from;
                            cam.transform.LookAt(at);
                            cam.Render();
                            RenderTexture.active = rt;
                            shot.ReadPixels(new Rect(0, 0, 960, 540), 0, 0);
                            shot.Apply(false);
                            RenderTexture.active = null;
                            SaveFull(shot, $"retrieve_{kind}_{vn}_{frame / 2:000}");
                        }
                    }
                    frame++;
                }
                Debug.Log($"SMOKE retrieve {kind}: {frame} steps filmed");
                Destroy(model);
                yield return null;
            }
            // the local anglers on the shore (Anglers: the same models reeling and casting by themselves)
            int n = 0;
            if (GameObject.Find("Anglers") is { } anglers)
                foreach (Transform a in anglers.transform)
                {
                    if (a.name != "Angler" || a.GetComponentInChildren<RetrieveRig>() is not { } npc)
                        continue;
                    var from = a.position + a.right * -3.2f + a.forward * 1.2f + Vector3.up * 1.5f;
                    var look = a.position + Vector3.up * 1.2f + a.forward * 0.6f;
                    Player.Place(from - Vector3.up * 1.6f, 0f);
                    for (int k = 0; k < 3; k++)
                    {
                        npc.Auto = false;
                        npc.Cast(k * 0.8f);
                        yield return null;
                        yield return null;
                        cam.fieldOfView = 45f;
                        cam.transform.position = from;
                        cam.transform.LookAt(look);
                        cam.Render();
                        RenderTexture.active = rt;
                        shot.ReadPixels(new Rect(0, 0, 960, 540), 0, 0);
                        shot.Apply(false);
                        RenderTexture.active = null;
                        SaveFull(shot, $"retrieve_npc{n}_{k}");
                    }
                    npc.Auto = true;
                    n++;
                }
            Debug.Log($"SMOKE retrieve: {n} local anglers filmed");
            Destroy(shot);
            rt.Release();
        }

        /// <summary>
        /// FISHSIM_SMOKE_PERF=1: the frame at the pier looking at the land, measured whole and with one part of the
        /// scene left out at a time (SMOKE perf lines: ms, main-thread ms, batches, triangles), to see what the land costs.
        /// </summary>
        /// <summary>Diagnostics: the pier's view over the water with each part of the scene hidden in turn.</summary>
        /// <summary>
        /// HDRP's light at the times of day (FISHSIM_SMOKE_ONLY=light): the sun's and the moon's state, then each time
        /// with the automatic exposure and with a fixed one (light_<hour>_auto / _fixed), to tell a missing light from
        /// a wrong exposure.
        /// </summary>
        private float _readEv = float.NaN;

        /// <summary>The exposure HDRP used last (EV100), read back from its 1x1 exposure texture (r = multiplier, g = EV).</summary>
        private IEnumerator ReadExposure()
        {
            _readEv = float.NaN;
            var tex = Shader.GetGlobalTexture("_ExposureTexture");
            if (tex == null)
                yield break;
            var req = UnityEngine.Rendering.AsyncGPUReadback.Request(tex, 0, 0, 1, 0, 1, 0, 1);
            while (!req.done)
                yield return null;
            if (req.hasError)
                yield break;
            var data = req.GetData<float>();
            // the multiplier is 1 / (1.2 x 2^EV): the EV from it whatever the second channel holds
            _readEv = data.Length > 0 && data[0] > 0f ? Mathf.Log(1f / (1.2f * data[0]), 2f) : float.NaN;
        }

        /// <summary>
        /// The night's exposure (FISHSIM_SMOKE_ONLY=night): at dusk and night hours the view towards the moon, away from
        /// it and down at the ground, each with the old band (-4..16) and the new night band (HdLook.NightEvMin/Max),
        /// the EV HDRP chose and the frame's mean; then the means of 40 frames looking away, for flicker.
        /// </summary>
        private IEnumerator NightShots()
        {
            var at = Player.World.Lake.StartPoint;
            at.y = Player.World.Lake.HeightAt(at.x, at.z);
            Player.Place(at, 180f);
            GameRoot.HideHud = true;
            Light? moon = null;
            foreach (var l in FindObjectsByType<Light>(FindObjectsSortMode.None))
                if (l.name == "Moon")
                    moon = l;
            // clear, then cloudy (Codex on 0.22.1: a cloudy evening after 19:00 went nearly black)
            foreach (var (hour, cloudy) in new[] { (19.5f, false), (20.3f, false), (21f, false), (23f, false), (0.1f, false), (19.4f, true), (20.3f, true), (23f, true) })
            {
                Day.SetWeatherNow(cloudy ? Core.Weather.Cloudy : Core.Weather.Clear);
                Day.Hour = hour;
                Day.Apply();
                for (int i = 0; i < 10; i++)
                    yield return null;
                float moonYaw = 0f;
                if (moon != null)
                {
                    var toMoon = -moon.transform.forward;
                    moonYaw = Mathf.Atan2(toMoon.x, toMoon.z) * Mathf.Rad2Deg;
                }
                float newMin = HdLook.Exposure.limitMin.value, newMax = HdLook.Exposure.limitMax.value;
                foreach (bool oldBand in new[] { true, false })
                {
                    HdLook.Exposure.limitMin.Override(oldBand ? -4f : newMin);
                    HdLook.Exposure.limitMax.Override(oldBand ? 16f : newMax);
                    foreach (var (name, yaw, pitch) in new[] { ("moon", moonYaw, -5f), ("away", moonYaw + 180f, 0f), ("ground", moonYaw + 180f, 45f) })
                    {
                        Player.Look(yaw, pitch);
                        float until = Time.realtimeSinceStartup + 4f;
                        while (Time.realtimeSinceStartup < until)
                            yield return null;
                        yield return ReadExposure();
                        yield return new WaitForEndOfFrame();
                        var shot = ScreenCapture.CaptureScreenshotAsTexture();
                        string tag = $"night_{hour:00.0}{(cloudy ? "_cloudy" : "")}_{(oldBand ? "old" : "new")}_{name}";
                        SaveFull(shot, tag);
                        Debug.Log($"SMOKE night {tag}: EV {_readEv:0.00}, band {HdLook.Exposure.limitMin.value:0.0}..{HdLook.Exposure.limitMax.value:0.0}, mean {MeanOf(shot):0.0}");
                        Destroy(shot);
                    }
                }
                // flicker: the means of 40 frames looking away with the new band
                Player.Look(moonYaw + 180f, 10f);
                float lo = 999f, hi = -1f;
                for (int i = 0; i < 40; i++)
                {
                    yield return new WaitForEndOfFrame();
                    var shot = ScreenCapture.CaptureScreenshotAsTexture();
                    float m = MeanOf(shot);
                    Destroy(shot);
                    lo = Mathf.Min(lo, m);
                    hi = Mathf.Max(hi, m);
                }
                Debug.Log($"SMOKE night {hour:00.0}{(cloudy ? " cloudy" : "")} flicker: means {lo:0.0}..{hi:0.0} over 40 frames");
            }
            GameRoot.HideHud = false;
        }

        private static float MeanOf(Texture2D shot)
        {
            var px = shot.GetPixels32();
            long sum = 0;
            foreach (var c in px)
                sum += c.r + c.g + c.b;
            return sum / (3f * px.Length);
        }

        private IEnumerator LightShots()
        {
            Player.Place(new Vector3(-2f, Player.World.Lake.HeightAt(-2f, 9f), 9f), 0f);
            // as the world views do it: the weather set before every hour (that once skipped the exposure's snap)
            foreach (float hour in new[] { 12f, 17.3f, 20.5f, 23f, 12f, 19.5f })
            {
                Day.SetWeatherNow(Core.Weather.Clear);
                Day.Hour = hour;
                Day.Apply();
                for (int i = 0; i < 20; i++)
                    yield return null;
                foreach (var l in FindObjectsByType<Light>(FindObjectsSortMode.None))
                    if (l.type == LightType.Directional)
                        Debug.Log($"SMOKE light {hour:0.0} h {l.name}: on {l.enabled && l.gameObject.activeInHierarchy}, {l.intensity:0.###} {l.lightUnit}, forward {l.transform.forward}, colour {l.color}");
                yield return new WaitForEndOfFrame();
                var shot = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(shot, $"light_{hour:00.0}_auto");
                var px = shot.GetPixels32();
                long sum = 0;
                foreach (var c in px)
                    sum += c.r + c.g + c.b;
                Debug.Log($"SMOKE light {hour:0.0} h mean {sum / (3f * px.Length):0.0}");
                Destroy(shot);
                HdLook.Exposure.mode.Override(UnityEngine.Rendering.HighDefinition.ExposureMode.Fixed);
                HdLook.Exposure.fixedExposure.Override(hour > 20f ? -3f : hour > 19f ? 8f : 14f);
                for (int i = 0; i < 10; i++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                shot = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(shot, $"light_{hour:00.0}_fixed");
                Destroy(shot);
                HdLook.Exposure.mode.Override(UnityEngine.Rendering.HighDefinition.ExposureMode.AutomaticHistogram);
            }
        }

        /// <summary>
        /// The lake on HDRP (stage 3: WaterLook, FSWater.hlsl): fixed cameras at the pier, the shore, the boat, under the
        /// surface, at noon, dawn, golden hour, in rain and in murky water; then the frame time with the planar
        /// reflection on and off, and a check that the boat and a point on the water ride the drawn waves.
        /// </summary>
        private IEnumerator WaterShots()
        {
            float started = Time.realtimeSinceStartup;
            while (!Ready() && Time.realtimeSinceStartup - started < 90f)
                yield return null;
            var lake = Player.World.Lake;
            var look = FindFirstObjectByType<WaterLook>();
            var cam = Player.Camera;
            var start = lake.StartPoint;
            start.y = lake.HeightAt(start.x, start.z);
            Player.Place(start, 180f);
            GameRoot.HideHud = true;
            Rod.ShowRod(false);
            // the shots at High at least (the only-water run starts at Ultra Low, where the mirror is off)
            int oldQuality = Settings.Quality;
            bool oldVSync = Settings.VSync;
            int oldFps = Settings.Fps;
            if (Settings.Quality < 3)
                Settings.Quality = 3;
            Settings.Apply(cam);
            // out over the water from the start: the first point 2.5 m deep and a shore point beside it
            Vector3 deep = start, shoreAt = start, shoreLook = start;
            bool foundDeep = false, foundShore = false;
            for (int a = 0; a < 36 && !(foundDeep && foundShore); a++)
            {
                float yaw = (180f + (a % 2 == 0 ? 1 : -1) * (a / 2) * 10f) * Mathf.Deg2Rad;
                var dir = new Vector3(Mathf.Sin(yaw), 0f, Mathf.Cos(yaw));
                for (float d = 2f; d < 90f; d += 1f)
                {
                    var p = start + dir * d;
                    float h = lake.HeightAt(p.x, p.z);
                    if (!foundDeep && h < -2.5f)
                    {
                        deep = new Vector3(p.x, h, p.z);
                        foundDeep = true;
                    }
                }
            }
            // the shore: walk round the start until the ground is just above the water with water 4 m further on
            for (float r = 8f; r < 120f && !foundShore; r += 4f)
                for (int a = 0; a < 48 && !foundShore; a++)
                {
                    float yaw = a * 7.5f * Mathf.Deg2Rad;
                    var p = start + new Vector3(Mathf.Sin(yaw), 0f, Mathf.Cos(yaw)) * r;
                    float h = lake.HeightAt(p.x, p.z);
                    if (h < 0.15f || h > 0.6f)
                        continue;
                    for (int b = 0; b < 16; b++)
                    {
                        float by = b * 22.5f * Mathf.Deg2Rad;
                        var q = p + new Vector3(Mathf.Sin(by), 0f, Mathf.Cos(by)) * 5f;
                        if (lake.HeightAt(q.x, q.z) < -0.4f)
                        {
                            shoreAt = new Vector3(p.x, h, p.z);
                            // looking along the waterline: the water's direction turned 55 degrees
                            var w = (q - p).normalized;
                            shoreLook = shoreAt + Quaternion.Euler(0f, 55f, 0f) * w * 20f + Vector3.down * 1.2f;
                            foundShore = true;
                            break;
                        }
                    }
                }
            Debug.Log($"SMOKE water spots: deep {(foundDeep ? deep.ToString() : "none")}, shore {(foundShore ? shoreAt.ToString() : "none")}");

            IEnumerator Shot(string name, Vector3 eye, Vector3 target, int frames)
            {
                for (int i = 0; i < frames; i++)
                {
                    cam.transform.position = eye;
                    cam.transform.LookAt(target);
                    yield return null;
                }
                cam.transform.position = eye;
                cam.transform.LookAt(target);
                yield return new WaitForEndOfFrame();
                var shot = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(shot, name);
                var px = shot.GetPixels32();
                long r = 0, g = 0, b = 0;
                foreach (var c in px)
                {
                    r += c.r; g += c.g; b += c.b;
                }
                Debug.Log($"SMOKE water {name} {Day.Hour:0.0} h: mean {r / px.Length},{g / px.Length},{b / px.Length}, underwater {(look != null && look.Underwater)}");
                Destroy(shot);
            }

            var pierEye = start + Vector3.up * 1.7f;
            var ahead = new Vector3(Mathf.Sin(180f * Mathf.Deg2Rad), 0f, Mathf.Cos(180f * Mathf.Deg2Rad));
            var pierTarget = pierEye + ahead * 30f + Vector3.down * 4f;
            var views = new (string Name, float Hour, Core.Weather Weather, float Murk)[]
            {
                ("water_pier", 12f, Core.Weather.Clear, 0f),
                ("water_dawn", 6.8f, Core.Weather.Clear, 0f),
                ("water_golden", 17.6f, Core.Weather.Clear, 0f),
                ("water_overcast", 12f, Core.Weather.Cloudy, 0f),
                ("water_rain", 15f, Core.Weather.Rain, 0.5f),
                ("water_murky", 12f, Core.Weather.Cloudy, 0.9f),
            };
            foreach (var (name, hour, weather, murk) in views)
            {
                Day.SetWeatherNow(weather);
                Day.Murk = murk;
                Day.Hour = hour;
                Day.Apply();
                yield return Shot(name, pierEye, pierTarget, 40);
                if (name == "water_pier" && look != null)
                    Debug.Log($"SMOKE water mirror: {look.ProbeState()}");
            }
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Hour = 12f;
            Day.Apply();
            // the near water from above (the bed, the caustics, the rain rings' size): looking down from the pier's end
            yield return Shot("water_down", pierEye, pierEye + ahead * 4f + Vector3.down * 5f, 30);
            if (foundShore)
            {
                yield return Shot("water_shore", shoreAt + Vector3.up * 1.6f, shoreLook, 40);
                Day.Hour = 7.2f;
                Day.Apply();
                yield return Shot("water_shore_dawn", shoreAt + Vector3.up * 1.6f, shoreLook, 40);
                Day.Hour = 12f;
                Day.Apply();
            }
            if (UnityEngine.Object.FindFirstObjectByType<Boat>() is { } boat)
            {
                var bp = boat.transform.position;
                var eye = new Vector3(bp.x - 1.6f, WorldView.PierDeck + 1.6f, bp.z + 1.2f);
                yield return Shot("water_boat", eye, bp + Vector3.down * 0.3f, 30);
                // the boat rides the drawn waves: its height against Waves.HeightAt under it
                float hull = boat.transform.position.y, water = Waves.HeightAt(bp.x, bp.z);
                Debug.Log($"SMOKE water boat: hull origin y {hull:0.000}, water under it {water:0.000}");
            }
            if (foundDeep)
            {
                // under the surface: 1 m down, looking up at the pier and the sky through the Snell window, then
                // across at the bed
                var under = new Vector3(deep.x, -1.0f, deep.z);
                yield return Shot("water_under_up", under, start + Vector3.up * 1.5f, 70);
                yield return Shot("water_under_bed", under, new Vector3(start.x, Mathf.Min(lake.HeightAt(start.x, start.z), -0.5f), start.z) + (deep - start) * 0.4f, 40);
                Day.Hour = 7f;
                Day.Apply();
                yield return Shot("water_under_dawn", under, start + Vector3.up * 1.5f, 60);
                Day.Hour = 12f;
                Day.Apply();
                // the float view going under: half a metre above, then just below the waterline
                var near = deep + (start - deep).normalized * 1.5f;
                near.y = Waves.HeightAt(near.x, near.z);
                yield return Shot("water_float_above", near + new Vector3(0f, 0.15f, 0f), near + (deep - start).normalized * 3f, 30);
                yield return Shot("water_float_below", near + new Vector3(0f, -0.25f, 0f), near + (deep - start).normalized * 3f + Vector3.up * 0.4f, 40);
            }
            // frame time at the pier, the planar reflection on (the Reflections setting) and off
            int reflections = Settings.Reflections;
            Settings.VSync = false;
            Settings.Fps = 5;       // unlimited
            foreach (int setting in new[] { 2, 3, 4, 0 })
            {
                Settings.Reflections = setting;
                Settings.Apply(cam);
                float sum = 0f, worst = 0f;
                int frames = 0, timed = 0;
                double gpu = 0;
                var timing = new FrameTiming[1];
                for (int i = 0; i < 200; i++)
                {
                    cam.transform.position = pierEye;
                    cam.transform.LookAt(pierTarget);
                    yield return null;
                    if (i < 40)
                        continue;
                    sum += Time.unscaledDeltaTime;
                    worst = Mathf.Max(worst, Time.unscaledDeltaTime);
                    frames++;
                    // the GPU's own time (the frame rate stops at ~155 FPS here whatever the load)
                    FrameTimingManager.CaptureFrameTimings();
                    if (FrameTimingManager.GetLatestTimings(1, timing) > 0 && timing[0].gpuFrameTime > 0)
                    {
                        gpu += timing[0].gpuFrameTime;
                        timed++;
                    }
                }
                Debug.Log($"SMOKE water perf reflections {setting}: {sum / frames * 1000f:0.00} ms avg, worst {worst * 1000f:0.0} ms, GPU {(timed > 0 ? gpu / timed : -1):0.00} ms, vsync {QualitySettings.vSyncCount}, fps limit {Application.targetFrameRate}");
                yield return Shot($"water_reflections{setting}", pierEye, pierTarget, 5);
            }
            Settings.Reflections = reflections;
            Settings.VSync = oldVSync;
            Settings.Fps = oldFps;
            Settings.Quality = oldQuality;
            Settings.Apply(cam);
            // a point on the drawn water: the shader's waves and Waves.HeightAt agree by construction (the same
            // spectrum and wave map, pushed as globals every frame); log one sample for the record
            Debug.Log($"SMOKE water height at the deep spot: {Waves.HeightAt(deep.x, deep.z):0.0000} m, amplitude {Waves.Amplitude:0.000} m, wind {Waves.Wind:0.00}");
            Day.Murk = 0f;
            Day.SetWeatherNow(Core.Weather.Clear);
            GameRoot.HideHud = false;
            Rod.ShowRod(true);
            Player.Place(start, 180f);
            yield return null;
        }

        /// <summary>
        /// FISHSIM_SMOKE_ONLY=terrain (stage 4a, the ground on HDRP): the full run's pier, dawn and golden-hour views
        /// and its menu views (same places, hours and names, to compare with the full run's pictures), then the bank
        /// at the pier's foot dry and in rain (the damp band, drift line, wetness and puddles).
        /// </summary>
        private IEnumerator TerrainShots()
        {
            var views = new (float Hour, string Name, float Yaw, float Pitch)[]
            {
                (12f, "pier", 180f, float.NaN), (7f, "dawn", 180f, float.NaN), (17.3f, "golden_a", 180f, float.NaN),
                (17.3f, "golden_b", 60f, float.NaN), (12f, "terrain_bank", 215f, 28f), (12f, "terrain_far", 150f, -2f),
                (12f, "terrain_pierfoot", float.NaN, 30f),
            };
            foreach (var (hour, name, yaw, pitch) in views)
            {
                Day.SetWeatherNow(Core.Weather.Clear);
                Settings.Apply(Player.Camera);
                if (float.IsNaN(yaw))
                {
                    // the decals at the foot of the bank (GroundDecals.Foot), from up the trail of prints
                    var foot = GroundDecals.Foot;
                    float back = GroundDecals.TrailYaw * Mathf.Deg2Rad;
                    var from = new Vector3(foot.x + Mathf.Sin(back) * 5.5f + Mathf.Cos(back) * 1.5f, 0f,
                        foot.y + Mathf.Cos(back) * 5.5f - Mathf.Sin(back) * 1.5f);
                    from.y = Player.World.Lake.HeightAt(from.x, from.z);
                    float toFoot = Mathf.Atan2(foot.x - from.x, foot.y - from.z) * Mathf.Rad2Deg;
                    Player.Place(from, toFoot);
                    Player.Look(toFoot, pitch);
                }
                else
                {
                    Player.Place(Player.World.Lake.StartPoint, yaw);
                    if (!float.IsNaN(pitch))
                        Player.Look(yaw, pitch);
                }
                Day.Hour = hour;
                Day.Apply();
                for (int i = 0; i < 20; i++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                var shot = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(shot, name);
                Destroy(shot);
                if (name == "terrain_pierfoot")
                    GroundDecals.Report();
            }
            Day.SetWeatherNow(Core.Weather.Rain);
            Day.Hour = 15f;
            Day.Apply();
            Player.Place(Player.World.Lake.StartPoint, 215f);
            Player.Look(215f, 28f);
            for (int i = 0; i < 30; i++)
                yield return null;
            yield return new WaitForEndOfFrame();
            {
                var shot = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(shot, "terrain_bank_rain");
                Destroy(shot);
            }
            Day.SetWeatherNow(Core.Weather.Clear);
            int quality = Settings.Quality;
            Settings.Quality = 3;
            Settings.Apply(Player.Camera);
            GameRoot.HideHud = true;
            var hidden = new System.Collections.Generic.List<Renderer>();
            foreach (var r in Player.Camera.GetComponentsInChildren<Renderer>())
                if (r.enabled) { r.enabled = false; hidden.Add(r); }
            if (GameObject.Find("AnglerArms") is { } arms)
                foreach (var r in arms.GetComponentsInChildren<Renderer>())
                    if (r.enabled) { r.enabled = false; hidden.Add(r); }
            foreach (var r in UnityEngine.Object.FindObjectsByType<LineRenderer>(FindObjectsSortMode.None))
                if (r.enabled) { r.enabled = false; hidden.Add(r); }
            foreach (var l in UnityEngine.Object.FindObjectsByType<LineRibbon>(FindObjectsSortMode.None))
                if (l.GetComponent<Renderer>() is { enabled: true } r) { r.enabled = false; hidden.Add(r); }
            foreach (var (hour, name) in new[] { (10f, "menu10"), (17f, "menu17") })
            {
                Player.Place(new Vector3(0f, WorldView.PierDeck + 7f, -3.5f), 210f);
                Player.Look(210f, 6f);
                Day.Hour = hour;
                Day.Apply();
                for (int i = 0; i < 30; i++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                var shot = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(shot, name);
                Destroy(shot);
            }
            foreach (var r in hidden)
                r.enabled = true;
            GameRoot.HideHud = false;
            Settings.Quality = quality;
            Settings.Apply(Player.Camera);
        }

        private IEnumerator Horizon()
        {
            float started = Time.realtimeSinceStartup;
            while (!Ready() && Time.realtimeSinceStartup - started < 90f)
                yield return null;
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Hour = 10f;
            Day.Apply();
            yield return null;
            yield return null;
            Day.SetWeatherNow(Core.Weather.Clear);
            GameRoot.HideHud = true;
            Rod.ShowRod(false);
            Player.Place(new Vector3(0f, WorldView.PierDeck, -2f), 180f);
            Player.Look(180f, 1f);
            var lake = Player.World.Lake;
            Debug.Log($"SMOKE horizon map x {lake.XMin}..{lake.XMax} z {lake.ZMin}..{lake.ZMax}");
            foreach (var mf in FindObjectsByType<MeshFilter>(FindObjectsSortMode.None))
            {
                var r = mf.GetComponent<MeshRenderer>();
                if (r == null || !r.enabled || mf.sharedMesh == null)
                    continue;
                var bb = r.bounds;
                if (bb.size.x > 300f || bb.size.z > 300f)
                    Debug.Log($"SMOKE horizon big renderer {mf.name} ({mf.sharedMesh.name}) bounds {bb.min} .. {bb.max} mat {r.sharedMaterial?.shader?.name}");
            }
            var terrain = GameObject.Find("Terrain");
            if (terrain != null)
            {
                // one mesh, or its tiles under the Terrain object
                var vs = new List<Vector3>();
                foreach (var tmf in terrain.GetComponentsInChildren<MeshFilter>())
                    if (tmf.sharedMesh != null)
                        vs.AddRange(tmf.sharedMesh.vertices);
                float x0 = float.MaxValue, x1 = float.MinValue, z0 = float.MaxValue, z1 = float.MinValue;
                foreach (var v in vs) { x0 = Mathf.Min(x0, v.x); x1 = Mathf.Max(x1, v.x); z0 = Mathf.Min(z0, v.z); z1 = Mathf.Max(z1, v.z); }
                float hiEdge = float.MinValue, loEdge = float.MaxValue;
                foreach (var v in vs)
                    if (v.x - x0 < 0.5f || x1 - v.x < 0.5f || v.z - z0 < 0.5f || z1 - v.z < 0.5f)
                    { hiEdge = Mathf.Max(hiEdge, v.y); loEdge = Mathf.Min(loEdge, v.y); }
                Debug.Log($"SMOKE horizon terrain x {x0}..{x1} z {z0}..{z1}, edge heights {loEdge:0.0}..{hiEdge:0.0}");
            }
            var water = GameObject.Find("Water");
            var forest = FindFirstObjectByType<Forest>();
            var post = Player.Camera.GetComponent<PostFx>();
            var steps = new (string Name, Action On, Action Off)[]
            {
                ("all", () => { }, () => { }),
                ("nowater", () => water!.SetActive(false), () => water!.SetActive(true)),
                ("noterrain", () => terrain!.SetActive(false), () => terrain!.SetActive(true)),
                ("noforest", () => forest!.enabled = false, () => forest!.enabled = true),
                ("nopost", () => post!.enabled = false, () => post!.enabled = true),
                ("noao", () => Settings.AO = 0, () => Settings.AO = 1),
                ("nofog", () => { Settings.VolumetricFog = false; Day.Apply(); }, () => { Settings.VolumetricFog = true; Day.Apply(); }),
                ("noshafts", () => Settings.SunShafts = false, () => Settings.SunShafts = true),
                ("nobloom", () => Settings.Bloom = false, () => Settings.Bloom = true),
            };
            foreach (var (name, on, off) in steps)
            {
                if ((name == "nowater" && water == null) || (name == "noterrain" && terrain == null)
                    || (name == "noforest" && forest == null) || (name == "nopost" && post == null))
                    continue;
                on();
                for (int i = 0; i < 24; i++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                var tex = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(tex, "horizon_" + name);
                Destroy(tex);
                off();
            }
        }

        /// <summary>
        /// FISHSIM_SMOKE_ONLY=boatsfar (grass through the boats, the far forest): the moored rowboat from the pier and
        /// from the bank, the canoe on the beach from two sides, the rowboat set down on the shore's edge (the grass's
        /// clearance follows it), then the view across the lake (normal and a 20-degree telephoto of the far shore) with
        /// the far trees drawn and the frame time (avg of 240 frames, VSync and the frame limit off).
        /// Pictures boats_*.png and far_*.png; the log lines SMOKE boatsfar ...
        /// </summary>
        private IEnumerator BoatsAndFar()
        {
            var lake = Player.World.Lake;
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Hour = 13f;
            Day.Apply();
            yield return null;
            yield return null;
            Day.SetWeatherNow(Core.Weather.Clear);
            GameRoot.HideHud = true;
            Rod.ShowRod(false);
            string q = $"q{Settings.Quality}v{Settings.View}";
            IEnumerator Shot(Vector3 eye, Vector3 target, string name, int frames = 50)
            {
                float yaw = Mathf.Atan2(target.x - eye.x, target.z - eye.z) * Mathf.Rad2Deg;
                var flat = new Vector2(target.x - eye.x, target.z - eye.z).magnitude;
                float pitch = Mathf.Atan2(eye.y + Player.EyeHeight - target.y, Mathf.Max(flat, 0.1f)) * Mathf.Rad2Deg;
                Player.Place(eye, yaw);
                Player.Look(yaw, pitch);
                for (int i = 0; i < frames; i++)   // the grass field round the new place is built on a worker
                    yield return null;
                yield return new WaitForEndOfFrame();
                var tex = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(tex, $"{name}_{q}");
                Destroy(tex);
            }
            // a dry standing point round a thing (r metres out), the first on land of 16 directions from the given one
            Vector3? Stand(Vector3 at, float r, float startAngle)
            {
                for (int k = 0; k < 16; k++)
                {
                    float a = startAngle + k * Mathf.PI / 8f;
                    float x = at.x + Mathf.Sin(a) * r, z = at.z + Mathf.Cos(a) * r;
                    float h = lake.HeightAt(x, z);
                    if (Lake.OnPier(x, z))
                        return new Vector3(x, WorldView.PierDeck, z);
                    if (h > 0.25f && lake.IsWalkable(x, z))
                        return new Vector3(x, h, z);
                }
                return null;
            }
            var boat = Boat;
            if (boat != null)
            {
                var bp = boat.transform.position;
                Debug.Log($"SMOKE boatsfar boat at {bp}, ground under the stern {lake.HeightAt(bp.x, bp.z + 2.2f):0.00} m");
                yield return Shot(new Vector3(bp.x - 2.4f, WorldView.PierDeck, bp.z + 2.6f), bp, "boats_pier");
                if (Stand(bp, 5.5f, 0f) is { } bank)
                    yield return Shot(bank, bp, "boats_pier_bank");
            }
            var canoe = GameObject.Find("props/canoe");
            if (canoe != null)
            {
                var cp = canoe.transform.position;
                Debug.Log($"SMOKE boatsfar canoe at {cp}, yaw {canoe.transform.eulerAngles.y:0}");
                if (Stand(cp, 3.2f, canoe.transform.eulerAngles.y * Mathf.Deg2Rad + Mathf.PI * 0.5f) is { } a)
                    yield return Shot(a, cp, "boats_canoe_a");
                if (Stand(cp, 3.2f, canoe.transform.eulerAngles.y * Mathf.Deg2Rad - Mathf.PI * 0.5f) is { } b)
                    yield return Shot(b, cp, "boats_canoe_b");
            }
            else
                Debug.Log("SMOKE boatsfar: no canoe on this map");
            // the rowboat dragged up onto the meadow (it stays where it is put: Boat.SmokeBeached): grass must keep out of it
            if (boat != null)
            {
                Vector3? meadow = null;
                var start = lake.StartPoint;
                for (int k = 0; k < 600 && meadow == null; k++)
                {
                    float a = k * 0.61f, r = 4f + k * 0.12f;
                    float x = start.x + Mathf.Sin(a) * r, z = start.z + Mathf.Cos(a) * r;
                    float h = lake.HeightAt(x, z);
                    if (h < 1f || Lake.OnPier(x, z) || lake.PathDistance(x, z) < 4f || lake.PadDistance(x, z) < 4f || lake.Built(x, z, 3f))
                        continue;
                    if (Mathf.Abs(lake.HeightAt(x + 2.5f, z) - h) + Mathf.Abs(lake.HeightAt(x, z + 2.5f) - h) > 0.35f)
                        continue;
                    var g = lake.GroundAt(x, z, h);
                    var col = lake.ColorAt(x, z, h);
                    if (1f - g.Sand - g.Path - g.Forest - g.Bed > 0.8f && col.G > col.R * 1.05f && col.G > col.B)
                        meadow = new Vector3(x, h, z);
                }
                if (meadow is { } e)
                {
                    Boat.SmokeBeached = true;
                    boat.transform.position = new Vector3(e.x, e.y + 0.05f, e.z);
                    if (Stand(e, 4.5f, 0.6f) is { } s)
                    {
                        for (int i = 0; i < 30; i++)
                            yield return null;   // the grass field rebuilt round the new camera
                        Debug.Log($"SMOKE boatsfar boat moved onto the meadow at {e}");
                        yield return Shot(s, e, "boats_moved");
                    }
                    Boat.SmokeBeached = false;
                    boat.ResetToMooring();
                }
                else
                    Debug.Log("SMOKE boatsfar: no meadow found for the moved boat");
            }
            // the far forest across the lake
            var cam = Player.Camera;
            int vsync = QualitySettings.vSyncCount, rate = Application.targetFrameRate;
            QualitySettings.vSyncCount = 0;
            Application.targetFrameRate = -1;
            foreach (var (name, yaw, pitch, fov) in new[] { ("far_lake", 180f, 1f, 70f), ("far_tele", 180f, -0.5f, 20f), ("far_side", 140f, 1f, 70f) })
            {
                cam.fieldOfView = fov;
                Player.Place(new Vector3(0f, WorldView.PierDeck, -2f), yaw);
                Player.Look(yaw, pitch);
                for (int i = 0; i < 60; i++)
                    yield return null;
                Forest.Stats = new System.Collections.Generic.Dictionary<string, (long, long, bool)>();
                yield return null;
                long far = 0, all = 0;
                foreach (var (key, st) in Forest.Stats)
                {
                    all += st.Instances;
                    if (key.Contains("/far"))
                        far += st.Instances;
                }
                Forest.Stats = null;
                float sum = 0f, worst = 0f;
                float last = Time.realtimeSinceStartup;
                for (int i = 0; i < 240; i++)
                {
                    yield return null;
                    float now = Time.realtimeSinceStartup, ms = (now - last) * 1000f;
                    last = now;
                    sum += ms;
                    worst = Mathf.Max(worst, ms);
                }
                Debug.Log($"SMOKE boatsfar {name} {q}: forest instances {all} (far {far}), frame avg {sum / 240f:0.00} ms, worst {worst:0.00} ms");
                if (name == "far_lake")
                {
                    // what the far forest costs: each layer off and on twice in turn (the times wander by ~1 ms), with the
                    // GPU's and the CPU's own frame times and the draw calls
                    using var batches = Unity.Profiling.ProfilerRecorder.StartNew(Unity.Profiling.ProfilerCategory.Render, "Batches Count");
                    var timing = new FrameTiming[1];
                    var sums = new double[4, 4];
                    var counts = new int[4];
                    var drawn = new long[4];
                    for (int round = 0; round < 2; round++)
                        foreach (int skip in round == 0 ? new[] { 0, 3, 1, 2 } : new[] { 2, 1, 3, 0 })
                        {
                            Forest.DebugSkip = skip;
                            for (int i = 0; i < 30; i++)
                                yield return null;
                            last = Time.realtimeSinceStartup;
                            for (int i = 0; i < 200; i++)
                            {
                                yield return null;
                                float now = Time.realtimeSinceStartup;
                                sums[skip, 0] += (now - last) * 1000f;
                                last = now;
                                FrameTimingManager.CaptureFrameTimings();
                                if (FrameTimingManager.GetLatestTimings(1, timing) > 0)
                                {
                                    sums[skip, 1] += timing[0].gpuFrameTime;
                                    sums[skip, 2] += timing[0].cpuMainThreadFrameTime;
                                    sums[skip, 3] += timing[0].cpuRenderThreadFrameTime;
                                }
                                counts[skip]++;
                                drawn[skip] += batches.LastValue;
                            }
                        }
                    Forest.DebugSkip = 0;
                    foreach (var (skip, what) in new[] { (0, "all"), (1, "no stands"), (2, "no map horizon"), (3, "neither") })
                    {
                        double n = Math.Max(1, counts[skip]);
                        Debug.Log($"SMOKE boatsfar {name} {q} {what}: frame avg {sums[skip, 0] / n:0.00} ms, GPU {sums[skip, 1] / n:0.00} ms, " +
                                  $"CPU main {sums[skip, 2] / n:0.00} ms, render thread {sums[skip, 3] / n:0.00} ms, batches {drawn[skip] / n:0}");
                    }
                    for (int i = 0; i < 30; i++)
                        yield return null;
                }
                yield return new WaitForEndOfFrame();
                var tex = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(tex, $"{name}_{q}");
                Destroy(tex);
            }
            cam.fieldOfView = 70f;
            QualitySettings.vSyncCount = vsync;
            Application.targetFrameRate = rate;
            Rod.ShowRod(true);
            GameRoot.HideHud = false;
            Player.Place(lake.StartPoint, 180f);
        }

        private IEnumerator PerfBreakdown()
        {
            var cam = Player.Camera;
            // the same light everywhere: a clear afternoon (sun shadows on; a cloudy draw left them off and halved the cost)
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Hour = 14f;
            Day.Apply();
            // (the jump in time is past the next weather change, which rolls in the next frame: clear it again after)
            yield return null;
            yield return null;
            Day.SetWeatherNow(Core.Weather.Clear);
            Player.Place(new Vector3(0f, WorldView.PierDeck, 3f), 0f);
            Player.Look(0f, 4f);
            for (int i = 0; i < 600; i++)
                yield return null;
            // the buildings' far copies laid on the full models (box centres and sizes should agree within centimetres)
            foreach (var g in FindObjectsByType<LODGroup>(FindObjectsSortMode.None))
            {
                var lods = g.GetLODs();
                if (lods.Length != 2 || !g.name.StartsWith("buildings/"))
                    continue;
                Bounds Box(Renderer[] rs) { var b = rs[0].bounds; foreach (var r in rs) b.Encapsulate(r.bounds); return b; }
                var a = Box(lods[0].renderers);
                var b = Box(lods[1].renderers);
                Debug.Log($"SMOKE perf lod {g.name}: centre off {(a.center - b.center).magnitude:0.00} m, size {a.size} vs {b.size}");
            }
            // the land view with the trees' shadows everywhere and as the game draws them (to compare)
            foreach (var (shot, reach) in new[] { ("perf_land_allshadows", (float?)float.MaxValue), ("perf_land", null) })
            {
                Forest.ShadowReachForTest = reach;
                for (int i = 0; i < 20; i++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                var tex = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(tex, shot);
                Destroy(tex);
            }
            Forest.ShadowReachForTest = null;
            var forest = FindFirstObjectByType<Forest>();
            var post = cam.GetComponent<PostFx>();
            var terrain = GameObject.Find("Terrain");
            var shadows = QualitySettings.shadows;
            float far = cam.farClipPlane;
            var steps = new (string Name, Action On, Action Off)[]
            {
                ("all", () => { }, () => { }),
                ("no forest", () => forest!.enabled = false, () => forest!.enabled = true),
                ("no shadows", () => QualitySettings.shadows = ShadowQuality.Disable, () => QualitySettings.shadows = shadows),
                ("no post", () => post!.enabled = false, () => post!.enabled = true),
                ("no terrain", () => terrain!.SetActive(false), () => terrain!.SetActive(true)),
                ("far 400 m", () => cam.farClipPlane = 400f, () => cam.farClipPlane = far),
                ("forest only models", () => Forest.OnlyModels = true, () => Forest.OnlyModels = false),
                ("forest no shadows", () => Forest.ShadowReachForTest = -1f, () => Forest.ShadowReachForTest = null),
                ("forest shadows everywhere", () => Forest.ShadowReachForTest = float.MaxValue, () => Forest.ShadowReachForTest = null),
                ("all again", () => { }, () => { }),
            };
            using var main = Unity.Profiling.ProfilerRecorder.StartNew(Unity.Profiling.ProfilerCategory.Internal, "Main Thread", 240);
            using var batches = Unity.Profiling.ProfilerRecorder.StartNew(Unity.Profiling.ProfilerCategory.Render, "Batches Count");
            using var tris = Unity.Profiling.ProfilerRecorder.StartNew(Unity.Profiling.ProfilerCategory.Render, "Triangles Count");
            using var shadowCasters = Unity.Profiling.ProfilerRecorder.StartNew(Unity.Profiling.ProfilerCategory.Render, "Shadow Casters Count");
            Forest.Stats = new System.Collections.Generic.Dictionary<string, (long, long, bool)>();
            yield return null;   // (two frames: after the screenshot the first resumes before the forest draws)
            yield return null;
            foreach (var (key, st) in Forest.Stats.OrderByDescending(kv => kv.Value.Triangles).Take(14))
                Debug.Log($"SMOKE perf forest {key}: {st.Instances} instances, {st.Triangles / 1e6:0.00} M triangles{(st.Shadows ? ", shadows" : "")}");
            Forest.Stats = null;
            // the scene's own renderers seen by a camera this frame, by their top object
            var seen = new System.Collections.Generic.Dictionary<string, (int Count, long Triangles)>();
            foreach (var r in FindObjectsByType<MeshRenderer>(FindObjectsSortMode.None))
            {
                if (!r.isVisible || !r.TryGetComponent<MeshFilter>(out var mf) || mf.sharedMesh == null)
                    continue;
                long t = 0;
                for (int sm = 0; sm < mf.sharedMesh.subMeshCount; sm++) t += mf.sharedMesh.GetIndexCount(sm) / 3;
                string key = r.transform.root.name + "/" + (r.transform.parent != null ? r.transform.parent.name : r.name)
                             + (r.shadowCastingMode != UnityEngine.Rendering.ShadowCastingMode.Off ? " (shadows)" : "");
                seen.TryGetValue(key, out var v);
                seen[key] = (v.Count + 1, v.Triangles + t);
            }
            foreach (var (key, v) in seen.OrderByDescending(kv => kv.Value.Triangles).Take(16))
                Debug.Log($"SMOKE perf scene {key}: {v.Count} renderers, {v.Triangles / 1e6:0.00} M triangles");
            foreach (var (name, on, off) in steps)
            {
                if ((name == "no forest" && forest == null) || (name == "no post" && post == null) || (name == "no terrain" && terrain == null))
                    continue;
                on();
                for (int i = 0; i < 30; i++)
                    yield return null;
                float t0 = Time.realtimeSinceStartup;
                double mainSum = 0;
                for (int i = 0; i < 200; i++)
                {
                    yield return null;
                    mainSum += main.LastValue * 1e-6;
                }
                float ms = (Time.realtimeSinceStartup - t0) / 200f * 1000f;
                Debug.Log($"SMOKE perf {name}: {ms:0.0} ms, main thread {mainSum / 200:0.0} ms, batches {batches.LastValue}, triangles {tris.LastValue / 1e6:0.00} M, shadow casters {shadowCasters.LastValue}");
                off();
            }
        }

        /// <summary>
        /// FISHSIM_SMOKE_GROUND=1 (with FISHSIM_SMOKE_QUALITY=4: the 8K ground): the ground's photographs from the pier
        /// towards the land, low (the shore at the angler's eyes), higher (the meadow) and from above (whether the
        /// pictures repeat): ground_&lt;view&gt;.png; the layers' size in the log.
        /// </summary>
        private IEnumerator GroundShots()
        {
            // the frame time at the pier, looking over the water and back at the land (200 frames each)
            foreach (var (label, yaw) in new[] { ("lake", 180f), ("land", 0f) })
            {
                Player.Place(new Vector3(0f, WorldView.PierDeck, 3f), yaw);
                Player.Look(yaw, 4f);
                for (int i = 0; i < 30; i++)
                    yield return null;
                float t0 = Time.realtimeSinceStartup;
                for (int i = 0; i < 200; i++)
                    yield return null;
                float ms = (Time.realtimeSinceStartup - t0) / 200f * 1000f;
                Debug.Log($"SMOKE frame {label}: {ms:0.0} ms ({1000f / ms:0} fps), terrain {Player.World.Lake.XMax - Player.World.Lake.XMin:0} x {Player.World.Lake.ZMax - Player.World.Lake.ZMin:0} m");
            }
            Day.SetWeatherNow(Core.Weather.Clear);
            Day.Hour = 11f;
            Day.Apply();
            GameRoot.HideHud = true;
            Rod.ShowRod(false);
            var cam = new GameObject("GroundCamera").AddComponent<Camera>();
            cam.cullingMask = Player.Camera.cullingMask;
            cam.nearClipPlane = 0.05f;
            cam.farClipPlane = Player.Camera.farClipPlane;
            cam.allowHDR = true;
            cam.enabled = false;
            cam.gameObject.AddComponent<PostFx>();
            var rt = new RenderTexture(1600, 900, 24, RenderTextureFormat.ARGB32) { antiAliasing = 4 };
            cam.targetTexture = rt;
            var shot = new Texture2D(1600, 900, TextureFormat.RGB24, false);
            float deck = WorldView.PierDeck;
            var views = new (string Name, Vector3 From, Vector3 At, float Fov)[]
            {
                ("ground_shore", new Vector3(1.5f, deck + 1.65f, 7f), new Vector3(3f, 0.2f, 16f), 60f),
                ("ground_meadow", new Vector3(0f, deck + 5f, 9f), new Vector3(4f, 1f, 30f), 60f),
                ("ground_above", new Vector3(0f, deck + 28f, 12f), new Vector3(0f, 0f, 40f), 60f),
                ("ground_close", new Vector3(2f, deck + 1.4f, 12f), new Vector3(3f, 0.3f, 15.5f), 55f),
            };
            // the slope rocks and a modelled tree, looked at from beside them (the camera above the ground there)
            var extra = new System.Collections.Generic.List<(string, Vector3, Vector3, float)>(views);
            var lake = Player.World.Lake;
            if (FindFirstObjectByType<Forest>() is { } forest)
            {
                int r = 0;
                foreach (var rock in forest.ShowcaseRocks)
                {
                    var from = rock + new Vector3(5.5f, 0f, -4.5f);
                    from.y = Mathf.Max(lake.HeightAt(from.x, from.z), 0.3f) + 2.2f;
                    extra.Add(($"ground_rocks_{r++}", from, rock + Vector3.up * 0.8f, 55f));
                }
                foreach (var (kind, tree) in forest.ShowcaseTrees)
                {
                    var from = tree + new Vector3(10f, 0f, -9f);
                    from.y = Mathf.Max(lake.HeightAt(from.x, from.z), 0.3f) + 1.7f;
                    extra.Add(($"ground_forest_{kind}", from, tree + Vector3.up * 3.5f, 60f));
                }
            }
            views = extra.ToArray();
            Player.Place(new Vector3(0f, deck, 8f), 0f);   // the ground streamed round the views
            for (int i = 0; i < 30; i++)
                yield return null;
            foreach (var (name, from, at, fov) in views)
            {
                // through the player's own camera: the plants and rocks are culled and drawn for it in LateUpdate (a
                // camera rendered from here drew none of them); views from higher up look from the ground under them
                var feet = new Vector3(from.x, Mathf.Max(lake.HeightAt(from.x, from.z), lake.DepthAt(from.x, from.z) > 0f ? deck : 0f), from.z);
                var eye = feet + Vector3.up * 1.65f;
                var to = at - eye;
                float yaw = Mathf.Atan2(to.x, to.z) * Mathf.Rad2Deg;
                float pitch = Mathf.Atan2(-to.y, new Vector2(to.x, to.z).magnitude) * Mathf.Rad2Deg;
                Player.Place(feet, yaw);
                Player.Look(yaw, pitch);
                for (int i = 0; i < 14; i++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                var full = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(full, name);
                Destroy(full);
            }
            Destroy(shot);
            rt.Release();
            Destroy(cam.gameObject);
        }

        /// <summary>FISHSIM_SMOKE_ONLY=inventory: the studio previews in the interface (TacklePreview): the inventory's
        /// rod and reel, the shop's rods and reels at the counter, the journal's fish.</summary>
        private IEnumerator InventoryShots()
        {
            Settings.Quality = 3;
            Settings.Apply(Player.Camera);
            for (int i = 0; i < 10; i++)
                yield return null;
            foreach (var (tab, shot) in new[] { (0, "gui_inventory"), (1, "gui_inventory_reel") })
            {
                InventoryForShot(tab);
                for (int i = 0; i < 8; i++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                var g = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(g, shot);
                Destroy(g);
            }
            InventoryForShot(-1);
            GameRoot.ShopAtCounterForShot = true;
            for (int tab = 0; tab < 2; tab++)
            {
                GameRoot.ShopShotTab = tab;
                for (int i = 0; i < 8; i++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                var g = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(g, tab == 0 ? "gui_shop_rods" : "gui_shop_reels");
                Destroy(g);
            }
            GameRoot.ShopShotTab = -1;
            GameRoot.ShopAtCounterForShot = false;
            GameRoot.ShowJournalForShot = true;
            yield return new WaitForSecondsRealtime(1.5f);
            for (int i = 0; i < 8; i++)
                yield return null;
            yield return new WaitForEndOfFrame();
            var j = ScreenCapture.CaptureScreenshotAsTexture();
            SaveFull(j, "gui_journal");
            Destroy(j);
            GameRoot.ShowJournalForShot = false;
        }

        private IEnumerator TackleShots()
        {
            var ids = new System.Collections.Generic.List<string>(ModelLibrary.IdsIn("rods"));
            ids.AddRange(ModelLibrary.IdsIn("reels"));
            yield return ModelLibrary.Preload(ids);
            const int layer = 30;
            var root = new GameObject("TackleStudio").transform;
            root.position = new Vector3(0f, 400f, 0f);
            var cam = new GameObject("StudioCamera").AddComponent<Camera>();
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = new Color(0.56f, 0.58f, 0.6f);
            cam.cullingMask = 1 << layer;
            cam.nearClipPlane = 0.005f;
            cam.farClipPlane = 50f;
            cam.fieldOfView = 30f;
            cam.allowHDR = false;
            cam.enabled = false;
            var key = new GameObject("StudioKey").AddComponent<Light>();
            key.type = LightType.Directional;
            key.cullingMask = 1 << layer;
            key.intensity = 1.25f;
            key.color = new Color(1f, 0.97f, 0.92f);
            key.transform.rotation = Quaternion.Euler(38f, -35f, 0f);
            var fill = new GameObject("StudioFill").AddComponent<Light>();
            fill.type = LightType.Directional;
            fill.cullingMask = 1 << layer;
            fill.intensity = 0.55f;
            fill.color = new Color(0.85f, 0.9f, 1f);
            fill.transform.rotation = Quaternion.Euler(20f, 150f, 0f);
            var rt = new RenderTexture(1600, 900, 24, RenderTextureFormat.ARGB32) { antiAliasing = 8 };
            cam.targetTexture = rt;
            HdLook.Studio(cam);
            var shot = new Texture2D(1600, 900, TextureFormat.RGB24, false);
            bool fog = RenderSettings.fog;
            RenderSettings.fog = false;

            void Snap(string name, Vector3 target, Vector3 from, float distance)
            {
                cam.transform.position = target + from.normalized * distance;
                cam.transform.LookAt(target);
                HdLook.StudioRender(cam);
                RenderTexture.active = rt;
                shot.ReadPixels(new Rect(0, 0, 1600, 900), 0, 0);
                shot.Apply(false);
                RenderTexture.active = null;
                SaveFull(shot, name);
            }

            // one rod of each series (its middle length, its own finish), then each reel model
            var shots = new System.Collections.Generic.List<(string Id, string Name, FishingSim.Data.RodData? Rod)>();
            var seen = new System.Collections.Generic.HashSet<string>();
            foreach (var rodItem in Tackle.Rods)
            {
                string series = rodItem.ItemId.Substring(0, rodItem.ItemId.LastIndexOf('_'));
                // the Meshy rods' studio (the factory rods: FISHSIM_SMOKE_ONLY=gear)
                if (!seen.Add(series) || !rodItem.Model.StartsWith("rods/", StringComparison.Ordinal))
                    continue;
                FishingSim.Data.RodData pick = rodItem;
                foreach (var other in Tackle.Rods)
                    if (other.ItemId.StartsWith(series + "_") && other.Length > pick.Length && other.Length < 9f)
                    {
                        // the middle of the three lengths
                        int shorter = 0;
                        foreach (var o in Tackle.Rods)
                            if (o.ItemId.StartsWith(series + "_") && o.Length < other.Length) shorter++;
                        if (shorter == 1) pick = other;
                    }
                shots.Add((pick.Model, series.Substring(2), pick));
            }
            foreach (var id in ModelLibrary.IdsIn("reels"))
                shots.Add((id, id.Substring(id.IndexOf('/') + 1), null));
            foreach (var (id, name, rodItem) in shots)
            {
                bool isRod = id.StartsWith("rods/");
                var holder = new GameObject("Shot").transform;
                holder.SetParent(root, false);
                holder.localRotation = isRod ? Quaternion.Euler(0f, 0f, -90f) : Quaternion.identity;
                var model = ModelLibrary.Spawn(id, holder);
                if (model == null)
                {
                    Debug.Log($"SMOKE tackle {id}: not loaded");
                    Destroy(holder.gameObject);
                    continue;
                }
                System.Collections.Generic.List<Transform>? rings = null;
                if (isRod)
                {
                    rings = TackleLook.DressRod(model, id, rodItem);
                    float section = Fishing.SectionLength(rodItem);
                    for (int i = 0; i < 10; i++)
                        if (ModelLibrary.Find(model.transform, $"Seg{i}") is { } segment)
                        {
                            segment.SetParent(model.transform, false);
                            segment.localPosition = new Vector3(0f, Fishing.BlankStart + i * section, 0f);
                            segment.localRotation = Quaternion.identity;
                            TackleLook.FitLength(segment, section, i == 9);
                        }
                }
                else
                {
                    TackleLook.DressTextured(model, Color.white);
                    if (ModelLibrary.Json(id) is { } json && JsonUtility.FromJson<Fishing.ReelFrame>(json) is { } frames)
                    {
                        Fishing.AssembleReel(model.transform, frames);
                        if (frames.rotor is { Length: 3 } r)
                            Fishing.DressSpool(model.transform, id, new Vector3(-r[0], r[1], r[2]), null);
                    }
                }
                yield return null;
                foreach (var t in holder.GetComponentsInChildren<Transform>(true))
                    t.gameObject.layer = layer;
                foreach (var r in holder.GetComponentsInChildren<Renderer>(true))
                    r.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                var b = new Bounds(holder.position, Vector3.zero);
                foreach (var r in holder.GetComponentsInChildren<Renderer>())
                    b.Encapsulate(r.bounds);
                if (isRod)
                {
                    Snap($"tackle_rod_{name}_full", b.center, new Vector3(0f, 0.12f, -1f), b.size.x * 1.12f);
                    var butt = new Vector3(b.min.x + 0.42f, b.center.y, b.center.z);
                    Snap($"tackle_rod_{name}_handle", butt, new Vector3(0.15f, 0.3f, -1f), 0.95f);
                    if (rings != null && rings.Count > 1)
                    {
                        Snap($"tackle_rod_{name}_guide", rings[0].position, new Vector3(0.6f, 0.45f, -1f), 0.16f);
                        Snap($"tackle_rod_{name}_guide2", rings[rings.Count / 2].position, new Vector3(-0.5f, 0.35f, -1f), 0.1f);
                    }
                    var tip = new Vector3(b.max.x - 0.12f, b.center.y, b.center.z);
                    Snap($"tackle_rod_{name}_tip", tip, new Vector3(-0.3f, 0.3f, -1f), 0.32f);
                }
                else
                {
                    float d = Mathf.Max(b.size.x, Mathf.Max(b.size.y, b.size.z)) * 2.6f;
                    Snap($"tackle_reel_{name}_front", b.center, new Vector3(-0.8f, 0.35f, -1f), d);
                    Snap($"tackle_reel_{name}_side", b.center, new Vector3(-1f, 0.15f, 0.05f), d);
                    Snap($"tackle_reel_{name}_back", b.center, new Vector3(0.7f, 0.3f, 1f), d);
                    Snap($"tackle_reel_{name}_spool", b.center + Vector3.up * b.size.y * 0.2f, new Vector3(-0.3f, 0.6f, -1f), d * 0.55f);
                }
                Debug.Log($"SMOKE tackle {name} ({id}): size {b.size}, rings {rings?.Count ?? 0}");
                Destroy(holder.gameObject);
                yield return null;
            }
            // each reel model's sizes side by side (ReelSizes: the series' own shape per size, ModelScale), plain finish
            foreach (var reelId in ModelLibrary.IdsIn("reels"))
            {
                var sizes = new System.Collections.Generic.List<FishingSim.Data.ReelData>();
                foreach (var reel in Tackle.Reels)
                    if (reel.Model == reelId && !reel.ItemId.EndsWith("hs") && !reel.ItemId.EndsWith("pro"))
                        sizes.Add(reel);
                sizes.Sort((x, y) => Core.Physics.SpoolCapacity.SizeFromName(x.DisplayName, x.LineCapacity)
                    .CompareTo(Core.Physics.SpoolCapacity.SizeFromName(y.DisplayName, y.LineCapacity)));
                if (sizes.Count < 2 || !(ModelLibrary.Json(reelId) is { } json && JsonUtility.FromJson<Fishing.ReelFrame>(json) is { rotor: { Length: 3 } r }))
                    continue;
                // pass 1: the same row only scaled (no shape of its own), to compare
                for (int pass = 0; pass < 2; pass++)
                {
                var line = new GameObject("Sizes").transform;
                line.SetParent(root, false);
                // the reels stand foot up (the model's z) in a row along the rod's axis (the model's y)
                line.localRotation = Quaternion.Euler(-90f, 0f, 0f);
                float x = 0f;
                foreach (var reel in sizes)
                {
                    var model = ModelLibrary.Spawn(reelId, line);
                    if (model == null)
                        continue;
                    TackleLook.DressTextured(model, Color.white);
                    var frames = JsonUtility.FromJson<Fishing.ReelFrame>(json);
                    Fishing.AssembleReel(model.transform, frames);
                    var rotorAt = new Vector3(-r[0], r[1], r[2]);
                    var shape = pass == 0 ? ReelSizes.Of(reel) : ReelSizes.Same;
                    Fishing.DressSpool(model.transform, reelId, rotorAt, null, shape);
                    ReelSizes.Apply(model.transform, shape, rotorAt, Vector3.right);
                    float g = reel.ModelScale > 0.1f ? reel.ModelScale : 1f;
                    model.transform.localScale = Vector3.one * g;
                    model.transform.localPosition = new Vector3(0f, -x, 0f);
                    // the crank turned a quarter so its arm and knob show from the side
                    foreach (var t in model.GetComponentsInChildren<Transform>(true))
                        if (t.name == "CrankPivot")
                            t.localRotation = Quaternion.Euler(90f, 0f, 0f);
                    x += 0.16f * g + 0.03f;
                    Debug.Log($"SMOKE reel size {reel.ItemId}: scale {g:0.000}, {shape}");
                }
                yield return null;
                foreach (var t in line.GetComponentsInChildren<Transform>(true))
                    t.gameObject.layer = layer;
                var lb = new Bounds(line.position, Vector3.zero);
                bool first = true;
                foreach (var rend in line.GetComponentsInChildren<Renderer>())
                {
                    rend.shadowCastingMode = UnityEngine.Rendering.ShadowCastingMode.Off;
                    if (first) { lb = rend.bounds; first = false; }
                    else lb.Encapsulate(rend.bounds);
                }
                string name = reelId.Substring(reelId.IndexOf('/') + 1) + (pass == 0 ? "" : "_uniform");
                // orthographic: the sizes compare true, nearer ones are not drawn bigger
                float dist = Mathf.Max(lb.size.x, lb.size.z) * 1.15f;
                cam.orthographic = true;
                cam.orthographicSize = lb.size.z * 0.5f / cam.aspect * 1.08f;
                Snap($"tackle_sizes_{name}_left", lb.center, new Vector3(-1f, 0f, 0f), dist);
                Snap($"tackle_sizes_{name}_right", lb.center, new Vector3(1f, 0f, 0f), dist);
                cam.orthographicSize = lb.size.z * 0.5f / cam.aspect * 1.2f;
                Snap($"tackle_sizes_{name}_front", lb.center, new Vector3(-0.8f, 0.35f, -0.25f), dist);
                cam.orthographic = false;
                Destroy(line.gameObject);
                yield return null;
                }
            }
            RenderSettings.fog = fog;
            RenderTexture.active = null;
            Destroy(shot);
            rt.Release();
            Debug.Log($"SMOKE tackle shots: {shots.Count} models");
        }

        /// <summary>
        /// The hands on the rod and the reel's crank, looking a little down (FirstPersonBody's grips), close-ups of the
        /// grips, and with <paramref name="reeling"/> a cast and a few frames of the left hand turning the crank.
        /// </summary>
        /// <summary>
        /// Project Precision (FISHSIM_FACTORY_REEL): the factory reel from the angler's eye, the gaze turned down onto
        /// the reel in the hand (a narrow view as when looking closely, and a wide one), at noon and at golden hour.
        /// </summary>
        private IEnumerator FactoryReelShots()
        {
            var root = Rod.ReelModelRoot.Find("FactoryReel");
            if (root == null && FactoryReel.Is(Rod.ShownReelId) && Rod.ReelModelRoot.childCount > 0)
                root = Rod.ReelModelRoot.GetChild(0);
            if (root == null)
                yield break;
            if (root.GetComponent<LODGroup>() is { } lodGroup)
            {
                var lods = lodGroup.GetLODs();
                var counts = new int[lods.Length];
                for (int l = 0; l < lods.Length; l++)
                    foreach (var r in lods[l].renderers)
                        if (r != null && r.GetComponent<MeshFilter>()?.sharedMesh is { } mesh)
                            counts[l] += (int)(mesh.GetIndexCount(0) / 3);
                Debug.Log($"SMOKE FACTORY LODs: {string.Join(", ", counts)} triangles, scale {root.lossyScale.x:0.000}");
            }
            var b = new Bounds(root.position, Vector3.zero);
            foreach (var r in root.GetComponentsInChildren<Renderer>())
                if (r.enabled)
                    b.Encapsulate(r.bounds);
            var eye = Player.Camera.transform;
            var cam = new GameObject("FactoryEye").AddComponent<Camera>();
            cam.depth = Player.Camera.depth + 1f;
            cam.cullingMask = Player.Camera.cullingMask;
            cam.nearClipPlane = 0.01f;
            cam.allowHDR = true;
            cam.depthTextureMode |= DepthTextureMode.Depth;
            cam.gameObject.AddComponent<PostFx>();
            Debug.Log($"SMOKE FACTORY reel bounds {b.center} size {b.size}, eye {eye.position}, distance {Vector3.Distance(eye.position, b.center):0.000} m");
            if ((root.Find("Knob") ?? ModelLibrary.Find(root, "Crank")) is { } knob && knob.GetComponentInChildren<Renderer>() is { } kr)
            {
                // the crank's side as the angler sees it (the camera's right, flattened to the horizontal)
                var right = Vector3.ProjectOnPlane(Player.Camera.transform.right, Vector3.up).normalized;
                float side = Vector3.Dot(kr.bounds.center - b.center, right);
                Debug.Log($"SMOKE FACTORY crank knob {(side < 0f ? "LEFT" : "RIGHT")} of the reel ({side * 1000f:0} mm along the angler's right)");
            }
            // anything else across the line of sight (the angler's own torso proxy) is hidden for these shots and named
            var hidden = new List<Renderer>();
            var sight = new Ray(eye.position, (b.center - eye.position).normalized);
            float reach = Vector3.Distance(eye.position, b.center) - 0.03f;
            var arms = Player.Camera.GetComponentInChildren<AnglerArms>();
            foreach (var r in FindObjectsByType<Renderer>(FindObjectsSortMode.None))
            {
                if (!r.enabled || r.transform.IsChildOf(Rod.ReelModelRoot) || (arms != null && r.transform.IsChildOf(arms.transform)))
                    continue;
                if (r.bounds.IntersectRay(sight, out float d) && d < reach && r.bounds.size.magnitude < 4f)
                {
                    r.enabled = false;
                    hidden.Add(r);
                    Debug.Log($"SMOKE FACTORY hid {r.name} ({r.GetType().Name}, parent {r.transform.parent?.name}) at {d:0.00} m");
                }
            }
            foreach (var (hour, tag) in new[] { (12f, "noon"), (18.6f, "golden") })
            {
                Day.Hour = hour;
                Day.Apply();
                foreach (var (fov, name) in new[] { (34f, "eye"), (62f, "eye_wide") })
                {
                    cam.fieldOfView = fov;
                    cam.transform.SetPositionAndRotation(eye.position, Quaternion.LookRotation(b.center - eye.position, eye.up));
                    for (int i = 0; i < 12; i++)
                        yield return null;
                    yield return new WaitForEndOfFrame();
                    var c = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(c, $"factory_{name}_{tag}");
                    Destroy(c);
                }
            }
            Day.Hour = 12f;
            Day.Apply();
            foreach (var r in hidden)
                r.enabled = true;
            Destroy(cam.gameObject);
        }

        private IEnumerator HandShots(bool reeling)
        {
            // the rod's, the reel's and the angler's models first (the hands-only run skips the village, so the map is
            // ready before them and the first shots showed the built rod with no arms)
            float since = Time.realtimeSinceStartup;
            while ((!ModelLibrary.Has("rods/float_ostoja") || !ModelLibrary.Has("reels/small_hokuto")
                    || GripArms.ShowAngler && (!ModelLibrary.Has("characters/player_angler") || GameObject.Find("AnglerArms") == null))
                   && Time.realtimeSinceStartup - since < 60f)
                yield return null;
            // Project Precision in the game (FISHSIM_SMOKE_FACTORY_ITEM=<reel item>): the shop's factory reel on the rod
            if (Environment.GetEnvironmentVariable("FISHSIM_SMOKE_FACTORY_ITEM") is { Length: > 0 } factoryItem
                && Tackle.Reel(factoryItem) is { } factoryReel)
            {
                // the item's own model, not the angler's factory pair
                AnglerMotion.ItemModels = true;
                Rod.Profile.Reel = factoryItem;
                ModelLibrary.Start(factoryReel.Model);
                float wait = Time.realtimeSinceStartup + 60f;
                while (!ModelLibrary.Has(factoryReel.Model) && Time.realtimeSinceStartup < wait)
                    yield return null;
                Rod.ApplyTackle();
                while (Rod.ShownReelId != factoryReel.Model && Time.realtimeSinceStartup < wait)
                {
                    Rod.ApplyTackle();
                    yield return null;
                }
                Debug.Log($"SMOKE FACTORY item {factoryItem}: shown {Rod.ShownReelId}");
            }
            Rod.ApplyTackle();
            Player.Place(Player.World.Lake.StartPoint, 180f);
            Player.Look(180f, 22f);
            Day.Hour = 12f;
            Day.Apply();
            // Project Precision: the factory reel in place of the Meshy one (FISHSIM_FACTORY_REEL=<parts folder>)
            if (FactoryReelPreview.Folder != null)
                yield return FactoryReelPreview.Show(Rod.ReelModelRoot, Rod.LineInUse, 0.75f, m => Debug.Log("SMOKE " + m));
            for (int i = 0; i < 20; i++)
                yield return null;
            yield return new WaitForEndOfFrame();
            var shot = ScreenCapture.CaptureScreenshotAsTexture();
            SaveFull(shot, "hands");
            Destroy(shot);
            if (FactoryReelPreview.Folder != null || FactoryReel.Is(Rod.ShownReelId))
                yield return FactoryReelShots();
            if (GameObject.Find("AnglerArms")?.GetComponent<GripArms>() is { } gripArms)
                Debug.Log($"SMOKE arms: {gripArms.Report()}");
            if (GameObject.Find("AnglerArms")?.GetComponent<AnglerArms>() is { } anglerArms)
            {
                Debug.Log($"SMOKE arms: {anglerArms.Report()}");
                // the grips' scene for Blender (tools/assets/grip_view.py)
                if (Environment.GetEnvironmentVariable("FISHSIM_SMOKE_DIR") is { Length: > 0 } dumpDir)
                {
                    System.IO.File.WriteAllText(System.IO.Path.Combine(dumpDir, "grip_pose.json"), anglerArms.DumpPose());
                    Debug.Log($"SMOKE grip pose written to {System.IO.Path.Combine(dumpDir, "grip_pose.json")}");
                }
            }
            // close-ups of the grips from cameras beside the rod (FISHSIM_CLOSEUP in the Godot game): the right
            // hand on the handle from its right, both hands from ahead, the crank hand from the left
            var eye = Player.Camera.transform;
            var right = Rod.GripRight.position;
            var left = Rod.GripLeft.position;
            var mid = (right + left) * 0.5f;
            var closeViews = new (string Name, Vector3 At, Vector3 Look)[]
            {
                ("grip_right", right + eye.right * 0.3f + eye.up * 0.06f + eye.forward * 0.04f, right),
                ("grip_front", mid + eye.forward * 0.5f + eye.up * 0.12f, mid),
                ("grip_left", left - eye.right * 0.3f + eye.up * 0.08f + eye.forward * 0.06f, left),
                ("grip_below", mid - eye.up * 0.35f + eye.forward * 0.12f, mid),
            };
            var close = new GameObject("CloseUp").AddComponent<Camera>();
            close.depth = Player.Camera.depth + 1f;
            close.cullingMask = Player.Camera.cullingMask;
            close.nearClipPlane = 0.01f;
            close.fieldOfView = 40f;
            close.allowHDR = true;
            close.depthTextureMode |= DepthTextureMode.Depth;
            close.gameObject.AddComponent<PostFx>();
            foreach (var (shotName, from, target) in closeViews)
            {
                close.transform.SetPositionAndRotation(from, Quaternion.LookRotation(target - from, eye.up));
                for (int i = 0; i < 3; i++)
                    yield return null;
                yield return new WaitForEndOfFrame();
                var c = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(c, shotName);
                Destroy(c);
            }
            // the reel from the left: the spool out and in with the crank, then the bail opened by hand (F)
            close.transform.SetPositionAndRotation(left - eye.right * 0.3f + eye.up * 0.08f + eye.forward * 0.06f,
                Quaternion.LookRotation(left - (left - eye.right * 0.3f + eye.up * 0.08f + eye.forward * 0.06f), eye.up));
            foreach (var (reelShot, crank, bail) in new[] { ("reel_spool_out", Mathf.PI * 0.5f, false), ("reel_spool_in", Mathf.PI * 1.5f, false), ("reel_bail_open", Mathf.PI * 1.5f, true) })
            {
                Rod.SmokeReelPose(crank, bail);
                yield return new WaitForSecondsRealtime(0.8f);
                yield return new WaitForEndOfFrame();
                var c = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(c, reelShot);
                Destroy(c);
            }
            Rod.SmokeReelPose(0f, false);
            Destroy(close.gameObject);
            // a fast turn of the view (the user's recording): the line inside the rod must stay in its guides
            for (int i = 0; i < 24; i++)
            {
                Player.Look(180f + i * 9f, 4f);
                yield return null;
                if (i == 14)
                {
                    yield return new WaitForEndOfFrame();
                    var turn = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(turn, "turn_fast");
                    Destroy(turn);
                }
            }
            Player.Look(180f, 0f);
            Player.Look(180f, 0f);
        
            if (!reeling)
                yield break;
            // the cast: held (the rod rises to 60 degrees), let go (it swings back and the float flies): cast_0..5
            Player.Place(Player.World.Lake.StartPoint, 180f);
            Player.Look(180f, 8f);
            Rod.SmokeCast(Player.transform.position + Player.transform.forward * 40f);
            yield return new WaitForSecondsRealtime(.4f);
            yield return new WaitForEndOfFrame();
            var distantFloat = ScreenCapture.CaptureScreenshotAsTexture();
            SaveFull(distantFloat, "float_40m");
            Destroy(distantFloat);
            if (GameObject.Find("WagglerAntenna") is { } antenna)
                Debug.Log($"SMOKE distant antenna screen {Player.Camera.WorldToScreenPoint(antenna.transform.TransformPoint(Vector3.up * .11f))}");
            Rod.Reset();
            Rod.SmokeCharge = true;
            string[] castShots = { "cast_0_rest", "cast_1_up", "cast_2_swing", "cast_3_swing", "cast_4_fly", "cast_5_land" };
            for (int i = 0; i < 2; i++)
                yield return null;
            yield return new WaitForEndOfFrame();
            var cs = ScreenCapture.CaptureScreenshotAsTexture();
            SaveFull(cs, castShots[0]);
            Destroy(cs);
            float held = 0f;
            while (held < 0.9f) { held += Time.deltaTime; yield return null; }
            yield return new WaitForEndOfFrame();
            cs = ScreenCapture.CaptureScreenshotAsTexture();
            SaveFull(cs, castShots[1]);
            Destroy(cs);
            Rod.SmokeCharge = false;
            for (int k = 2; k < castShots.Length; k++)
            {
                float wait = k <= 3 ? 0.05f : k == 4 ? 0.35f : 2.5f;
                float t0 = 0f;
                while (t0 < wait) { t0 += Time.deltaTime; yield return null; }
                yield return new WaitForEndOfFrame();
                cs = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(cs, castShots[k]);
                Destroy(cs);
            }
            Debug.Log($"SMOKE cast: state {Rod.State}, line {Rod.LineOut:0.0} m");
            Rod.Reset();
            // the crank turning: cast, then reel and watch the left hand from beside the reel (reel_0..5)
            Player.Place(Player.World.Lake.StartPoint, 180f);
            Rod.SmokeCast(Player.transform.position + Player.transform.forward * 14f);
            float waited = 0f;
            while (Rod.State != RodState.Waiting && waited < 12f)
            {
                waited += Time.unscaledDeltaTime;
                yield return null;
            }
            // the line from the angler's eyes: from the tip down to the float on the water (line_view), and from beside
            // the rod along the line (line_side)
            Player.Look(180f, 8f);
            for (int i = 0; i < 30; i++)
                yield return null;
            yield return new WaitForEndOfFrame();
            var lv = ScreenCapture.CaptureScreenshotAsTexture();
            SaveFull(lv, "line_view");
            Destroy(lv);
            Rod.SmokeReel = true;
            var cam = new GameObject("ReelCloseUp").AddComponent<Camera>();
            cam.depth = Player.Camera.depth + 1f;
            cam.cullingMask = Player.Camera.cullingMask;
            cam.nearClipPlane = 0.01f;
            cam.fieldOfView = 40f;
            cam.allowHDR = true;
            cam.depthTextureMode |= DepthTextureMode.Depth;
            cam.gameObject.AddComponent<PostFx>();
            for (int n = 0; n < 6; n++)
            {
                for (int i = 0; i < 4; i++)
                {
                    var view = Player.Camera.transform;
                    var knob = Rod.GripLeft.position;
                    var from = knob - view.right * 0.32f + view.up * 0.1f + view.forward * 0.1f;
                    cam.transform.SetPositionAndRotation(from, Quaternion.LookRotation(knob - from, view.up));
                    yield return null;
                }
                yield return new WaitForEndOfFrame();
                var c = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(c, "reel_" + n);
                Destroy(c);
            }
            Destroy(cam.gameObject);
            for (int n = 0; n < 6; n++)
            {
                yield return new WaitForSecondsRealtime(1f / (6f * Rod.CrankTurns));
                yield return new WaitForEndOfFrame();
                var frame = ScreenCapture.CaptureScreenshotAsTexture();
                SaveFull(frame, "reel_eyes_" + n);
                Destroy(frame);
                if (FindFirstObjectByType<GripArms>() is { } grip)
                    Debug.Log($"SMOKE reel eyes {n}: {grip.Report()}");
            }
            Rod.SmokeReel = false;
            Debug.Log($"SMOKE reeling: state {Rod.State} after the cast ({waited:0.0} s)");
            // a fight: a pike on, reeled for a moment, the gauges photographed
            Rod.SmokeHook("Szczupak", 2.5f);
            Rod.SmokeReel = true;
            float fought = 0f;
            while (fought < 1.5f && Rod.State == RodState.Fight) { fought += Time.deltaTime; yield return null; }
            yield return new WaitForEndOfFrame();
            var fs = ScreenCapture.CaptureScreenshotAsTexture();
            SaveFull(fs, "fight");
            Destroy(fs);
            if (Rod.State == RodState.Fight && FindFirstObjectByType<HookedFishPose>() is { } pose)
            {
                var side = new GameObject("Fish fight inspection").AddComponent<Camera>();
                side.depth = Player.Camera.depth + 1f;
                side.nearClipPlane = .015f;
                for (int i = 0; i < 3; i++)
                {
                    yield return new WaitForSecondsRealtime(.11f);
                    var fish = pose.transform;
                    float length = fish.lossyScale.z;
                    var centre = fish.position + fish.forward * length * .04f;
                    var offset = (fish.right * .85f + fish.up * .12f + fish.forward * .23f) * length;
                    side.transform.SetPositionAndRotation(centre + offset, Quaternion.LookRotation(-offset, fish.up));
                    yield return new WaitForEndOfFrame();
                    var frame = ScreenCapture.CaptureScreenshotAsTexture();
                    SaveFull(frame, "fish_struggle_" + i);
                    Destroy(frame);
                    Debug.Log($"SMOKE fish lip gap {pose.MeasureLipGap() * 1000f:0.000} mm");
                }
                Destroy(side.gameObject);
            }
            Rod.SmokeReel = false;
            Debug.Log($"SMOKE fight: state {Rod.State}, load {Rod.LoadKg:0.00} kg of {Rod.EffectiveLimit:0.0}, line out {Rod.Fight?.LineOut ?? 0f:0.0} m, bow {Rod.SmokeLineBow() * 100f:0.0} cm");
        }

        private static Texture2D Downscale(Texture2D src, int w, int h)
        {
            var rt = RenderTexture.GetTemporary(w, h, 0);
            Graphics.Blit(src, rt);
            var prev = RenderTexture.active;
            RenderTexture.active = rt;
            var dst = new Texture2D(w, h, TextureFormat.RGB24, false);
            dst.ReadPixels(new Rect(0, 0, w, h), 0, 0);
            dst.Apply();
            RenderTexture.active = prev;
            RenderTexture.ReleaseTemporary(rt);
            return dst;
        }
    }
}
