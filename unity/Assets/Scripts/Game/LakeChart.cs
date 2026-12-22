using System.Collections;
using System.Threading.Tasks;
using UnityEngine;

namespace FishingSim.Game
{
    public sealed partial class GameRoot
    {
        internal static bool ShowMapForShot;
        /// <summary>Smoke shots: the map's cursor held over this world point (x, z).</summary>
        internal static Vector2? ChartHoverForShot;
        private Texture2D? _lakeChart;
        private static readonly Color32 DeckColour = new(204, 170, 116, 255), HouseColour = new(215, 193, 157, 255);

        private IEnumerator BakeLakeChart(Lake lake)
        {
            float step = lake.HasBakedTerrain ? lake.TerrainStep : 1f;
            int width = Mathf.CeilToInt(lake.Width / step), heightPixels = Mathf.CeilToInt(lake.Length / step);
            float dxPerPixel = lake.Width / width, dzPerPixel = lake.Length / heightPixels;
            var pixels = new Color32[width * heightPixels];
            var paint = Task.Run(() => Parallel.For(0, heightPixels, row =>
            {
                float z = lake.ZMin + (row + .5f) * dzPerPixel;
                for (int col = 0; col < width; col++)
                {
                    float x = lake.XMin + (col + .5f) * dxPerPixel;
                    float height = lake.HeightAt(x, z);
                    Color tint;
                    if (Lake.OnPier(x, z) || lake.TryBridgeDeck(x, z, out _)) tint = DeckColour;
                    else if (height < 0f)
                    {
                        // depth: shallow teal to deep blue, a contour every metre (each 5 m heavier)
                        float depth = -height;
                        tint = Color.Lerp(new Color(.31f, .62f, .60f), new Color(.055f, .23f, .32f),
                            depth / Mathf.Max(.1f, lake.ChartDepth));
                        float band = depth % 1f;
                        if (depth > .5f && (band < .06f || band > .94f))
                            tint *= Mathf.Round(depth) % 5f == 0f ? .72f : .86f;
                        // drop-offs (where the edge hunters wait): rust hatching where the bed falls steeply
                        float gx = lake.HeightAt(x + 1.5f, z) - lake.HeightAt(x - 1.5f, z);
                        float gz = lake.HeightAt(x, z + 1.5f) - lake.HeightAt(x, z - 1.5f);
                        float edge = FishingSim.Core.Methods.Structure.EdgeFrom(Mathf.Sqrt(gx * gx + gz * gz) / 3f);
                        if (edge > .55f && (col + row) % 3 == 0)
                            tint = Color.Lerp(tint, new Color(.78f, .42f, .22f), Mathf.Clamp01((edge - .55f) / .3f) * .8f);
                    }
                    else
                    {
                        if (lake.PathDistance(x, z) < 1.35f) tint = new Color(.65f, .57f, .42f);
                        else if (height < .7f) tint = new Color(.72f, .70f, .49f);
                        else tint = Color.Lerp(new Color(.47f, .54f, .36f), new Color(.17f, .29f, .20f),
                            Mathf.Clamp01(.2f + lake.ForestDensity(x, z) * 1.1f));
                        // relief: lit from the north-west, a contour every 2 m of height (each 10 m heavier)
                        float dx = lake.HeightAt(x + 1f, z) - lake.HeightAt(x - 1f, z);
                        float dz = lake.HeightAt(x, z + 1f) - lake.HeightAt(x, z - 1f);
                        float shade = Mathf.Clamp(1f + (-dx + dz) * .18f, .62f, 1.25f);
                        tint *= shade;
                        float band = height % 2f;
                        if (height > 1f && (band < .07f || band > 1.93f))
                            tint *= Mathf.Round(height) % 10f == 0f ? .74f : .88f;
                        // where the angler cannot walk (beyond 10 m of the water, away from paths and places): dimmed
                        if (!lake.InReach(x, z)) tint = Color.Lerp(tint, new Color(.12f, .15f, .13f), .45f);
                    }
                    tint.a = 1f;
                    pixels[row * width + col] = tint;
                }
            }));
            while (!paint.IsCompleted) yield return null;
            paint.GetAwaiter().GetResult();
            ChartForMinimap(pixels, width, heightPixels, lake);     // the HUD's minimap paints from the same chart
            if (_lakeChart != null) Destroy(_lakeChart);
            _lakeChart = new Texture2D(width, heightPixels, TextureFormat.RGBA32, false)
                { name = "Mapa łowiska", wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Bilinear };
            _lakeChart.SetPixels32(pixels);
            _lakeChart.Apply(false, true);
        }

        private Vector2Int _chartCell = new(int.MinValue, 0);
        private string _chartReadout = "";

        /// <summary>The map's line for a place on the water: depth, what lies there, and the bites with the tackle in hand.</summary>
        private string ChartReadout(Lake lake, float x, float z)
        {
            float depth = lake.DepthAt(x, z);
            if (depth < 0.05f || lake.HeightAt(x, z) >= 0f) return "";
            var (_, edge) = _rod.StructureAt(x, z);
            var what = new System.Collections.Generic.List<string>();
            if (_rod.WeedsAt(x, z) > 0.3f) what.Add("zielsko");
            if (_rod.WoodAt(x, z) > 0.3f) what.Add("zatopione drzewo");
            if (edge > 0.55f) what.Add("spadek dna");
            if (what.Count == 0) what.Add(edge < 0.15f ? "równe dno" : "łagodny stok");
            var (wait, species) = _rod.SpotReading(new Vector3(x, 0f, z));
            return $"Głębokość {depth:0.0} m  ·  {string.Join(", ", what)}  ·  brania: {Fishing.WaitWord(wait)}"
                   + (species.Length > 0 && wait < 240f ? $"  ·  {species}" : "");
        }

        private Lake? _noteLake;
        private string _note = "";

        /// <summary>The fishery in a line: its cover, its deepest water and where the fish of this model hold.</summary>
        private string FisheryNote(Lake lake)
        {
            if (_noteLake == lake) return _note;
            _noteLake = lake;
            var parts = new System.Collections.Generic.List<string>
            {
                Forest.WeedBeds.Count > 0 ? $"łany roślin: {Forest.WeedBeds.Count}" : "bez roślin wodnych",
                Forest.SunkenWood.Count > 0 ? $"zatopione drzewa: {Forest.SunkenWood.Count}" : "bez zatopionych drzew",
                $"najgłębiej {lake.ChartDepth:0} m",
            };
            _note = string.Join("  ·  ", parts)
                    + "  ·  w dzień ryby w osłonie i na spadkach, o świcie i zmierzchu na płyciznach";
            return _note;
        }

        private void DrawLakeChart(float w, float h)
        {
            InventoryArt();
            GUI.DrawTexture(new Rect(0, 0, w, h), _dim!);
            var lake = _world.Lake;
            // the lines under the chart are as tall as their text wraps to (Codex on 0.22.1 at 2560 x 1440: on a tall lake's
            // narrow chart the legend wrapped past its fixed height and lay over the fishery's note); the text runs at least
            // TextWidth wide, wider than a tall lake's chart
            float pad = S(20);
            float textMin = Mathf.Min(w - 4 * pad, S(900));
            float Footer(float tw) => S(8) + _text.CalcHeight(new GUIContent("Głębokość 0,0 m"), tw) + S(8)
                + _small.CalcHeight(new GUIContent(ChartLegend), tw) + S(6) + _small.CalcHeight(new GUIContent(FisheryNote(lake)), tw) + S(16);
            float footer = Footer(textMin);
            float scale = Mathf.Min((w - 4 * pad) / lake.Width, (h - S(64) - footer - S(40)) / lake.Length);
            float width = lake.Width * scale, height = lake.Length * scale;
            float textW = Mathf.Max(width, textMin);
            footer = Footer(textW);
            var chart = new Rect((w - width) / 2, (h - height - footer - S(64)) / 2 + S(64), width, height);
            var panel = new Rect((w - textW) / 2 - pad, chart.y - S(64), textW + 2 * pad, chart.height + S(64) + footer);
            var text = new Rect((w - textW) / 2, chart.yMax, textW, 0f);
            GUI.Box(panel, GUIContent.none, _inventorySurface);
            GUI.Label(new Rect(text.x, panel.y + S(12), textW - S(106), S(46)), _world.Lake.Location.DisplayName, _title);
            if (GUI.Button(new Rect(text.xMax - S(105), panel.y + S(14), S(105), S(36)), "Zamknij", _button))
                ClosePanel();
            if (_lakeChart == null) return;
            GUI.DrawTexture(chart, _lakeChart);
            Vector2 Project(float x, float z) => new(chart.x + (x - lake.XMin) * scale, chart.yMax - (z - lake.ZMin) * scale);
            void Mark(Rect r, Color c)
            {
                var old = GUI.color;
                GUI.color = c;
                GUI.DrawTexture(r, White);
                GUI.color = old;
            }
            // weed beds and sunken wood: where the fish hold (and the snags)
            foreach (var (bx, bz, br) in Forest.WeedBeds)
            {
                var p = Project(bx, bz);
                float r = Mathf.Max(br * scale, S(6));
                Mark(new Rect(p.x - r, p.y - r * .45f, 2f * r, r * .9f), new Color(.38f, .55f, .22f, .75f));
            }
            foreach (var (wx, wz, _) in Forest.SunkenWood)
            {
                var p = Project(wx, wz);
                Mark(new Rect(p.x - S(4), p.y - S(1), S(8), S(2)), new Color(.25f, .17f, .1f, .95f));
                Mark(new Rect(p.x - S(1), p.y - S(4), S(2), S(8)), new Color(.25f, .17f, .1f, .95f));
            }
            foreach (var building in _world.Lake.Specs)
            {
                if (!building.IsDwelling && !building.IsFunctional) continue;
                var p = Project(building.Position.X, building.Position.Y);
                Mark(new Rect(p.x - scale * 2, p.y - scale * 2, scale * 4, scale * 4), HouseColour);
            }
            var here = _player.transform.position;
            var hub=lake.Location.PlazaCenter;
            var mark=Project(hub.X,hub.Y);
            float metres=Vector2.Distance(new Vector2(here.x,here.z),new Vector2(hub.X,hub.Y));
            Mark(new Rect(mark.x-S(4),mark.y-S(4),S(8),S(8)),Accent);
            var legend=new Rect(Mathf.Clamp(mark.x+S(9),chart.x,chart.xMax-S(145)),
                Mathf.Clamp(mark.y-S(36),chart.y,chart.yMax-S(30)),S(145),S(30));
            Mark(legend,new Color(.02f,.06f,.06f,.86f));
            GUI.Label(legend,$"  Usługi · {metres:0} m",_text);
            var pin = Project(here.x, here.z);
            var matrix = GUI.matrix;
            GUIUtility.RotateAroundPivot(_player.transform.eulerAngles.y, pin);
            Mark(new Rect(pin.x - S(2), pin.y - S(15), S(4), S(16)), Color.white);
            GUIUtility.RotateAroundPivot(45f, pin);
            Mark(new Rect(pin.x - S(6), pin.y - S(6), S(12), S(12)), Color.black);
            Mark(new Rect(pin.x - S(4), pin.y - S(4), S(8), S(8)), Accent);
            GUI.matrix = matrix;
            GUI.Label(new Rect(chart.x + pad, chart.y + S(8), S(110), S(32)), "↑  N", _text);
            Mark(new Rect(chart.x + pad, chart.yMax - S(13), scale * 50, S(2)), Color.white);
            GUI.Label(new Rect(chart.x + pad, chart.yMax - S(44), S(76), S(28)), "50 m", _text);
            // under the cursor: what the water there offers the tackle in hand (a 2 m cell, read once per cell)
            string readout = $"Twoja pozycja   X {here.x:0} m   Z {here.z:0} m";
            var mouse = ChartHoverForShot is { } hover ? Project(hover.x, hover.y) : Event.current.mousePosition;
            if (chart.Contains(mouse))
            {
                float mx = lake.XMin + (mouse.x - chart.x) / scale, mz = lake.ZMin + (chart.yMax - mouse.y) / scale;
                var cell = new Vector2Int(Mathf.RoundToInt(mx / 2f), Mathf.RoundToInt(mz / 2f));
                if (cell != _chartCell)
                {
                    _chartCell = cell;
                    _chartReadout = ChartReadout(lake, mx, mz);
                }
                if (_chartReadout.Length > 0) readout = _chartReadout;
            }
            if (ChartHoverForShot is { } shown)
            {
                // the cursor the shot stands in for
                var c = Project(shown.x, shown.y);
                Mark(new Rect(c.x - S(9), c.y - S(1), S(18), S(2)), Color.white);
                Mark(new Rect(c.x - S(1), c.y - S(9), S(2), S(18)), Color.white);
            }
            float y = chart.yMax + S(8), hr = _text.CalcHeight(new GUIContent(readout), textW);
            GUI.Label(new Rect(text.x, y, textW, hr), readout, _text);
            y += Mathf.Max(hr, _text.CalcHeight(new GUIContent("Głębokość 0,0 m"), textW)) + S(8);
            float hl = _small.CalcHeight(new GUIContent(ChartLegend), textW);
            GUI.Label(new Rect(text.x, y, textW, hl), ChartLegend, _small);
            y += hl + S(6);
            string note = FisheryNote(lake);
            GUI.Label(new Rect(text.x, y, textW, _small.CalcHeight(new GUIContent(note), textW)), note, _small);
        }

        private const string ChartLegend =
            "Złoty · gracz   ·   Beż · zabudowa i pomosty   ·   Linie co 1 m głębi i 2 m wysokości   ·   Rdzawe kreski · spadki dna\nZielone plamy · roślinność wodna   ·   Brązowy krzyżyk · zatopione drzewo   ·   Przyciemnione · poza zasięgiem   ·   Kursor na wodzie · brania na obecny zestaw";
    }
}
