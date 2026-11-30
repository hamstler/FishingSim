using System.Collections;
using System.Threading.Tasks;
using UnityEngine;

namespace FishingSim.Game
{
    public sealed partial class GameRoot
    {
        internal static bool ShowMapForShot;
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
            if (_lakeChart != null) Destroy(_lakeChart);
            _lakeChart = new Texture2D(width, heightPixels, TextureFormat.RGBA32, false)
                { name = "Mapa łowiska", wrapMode = TextureWrapMode.Clamp, filterMode = FilterMode.Bilinear };
            _lakeChart.SetPixels32(pixels);
            _lakeChart.Apply(false, true);
        }

        private void DrawLakeChart(float w, float h)
        {
            InventoryArt();
            GUI.DrawTexture(new Rect(0, 0, w, h), _dim!);
            var lake = _world.Lake;
            float pad = S(20), scale = Mathf.Min((w - 4 * pad) / lake.Width, (h - S(200)) / lake.Length);
            float width = lake.Width * scale, height = lake.Length * scale;
            var chart = new Rect((w - width) / 2, (h - height) / 2, width, height);
            var panel = new Rect(chart.x - pad, chart.y - S(64), chart.width + 2 * pad, chart.height + S(152));
            GUI.Box(panel, GUIContent.none, _inventorySurface);
            GUI.Label(new Rect(chart.x, panel.y + S(12), chart.width - S(106), S(46)), _world.Lake.Location.DisplayName, _title);
            if (GUI.Button(new Rect(chart.xMax - S(105), panel.y + S(14), S(105), S(36)), "Zamknij", _button))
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
                float r = Mathf.Max(br * scale, S(3));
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
            GUI.Label(new Rect(chart.x, chart.yMax + S(8), chart.width, S(26)),
                $"Twoja pozycja   X {here.x:0} m   Z {here.z:0} m", _text);
            GUI.Label(new Rect(chart.x, chart.yMax + S(34), chart.width, S(48)),
                "Złoty · gracz   ·   Beż · zabudowa i pomosty   ·   Linie co 1 m głębi i 2 m wysokości\nZielone plamy · roślinność wodna   ·   Brązowy krzyżyk · zatopione drzewo   ·   Przyciemnione · poza zasięgiem", _small);
        }
    }
}
