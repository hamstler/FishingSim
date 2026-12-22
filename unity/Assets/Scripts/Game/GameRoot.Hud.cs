using System;
using System.Text;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// The interface package of version 0.23 (the user: "dodaj opcje zmiany sterowania, zmiany położenia rzeczy w HUD,
    /// minimapę, plus ikonografiki reprezentujące grunt, klips na kołowrotku, ilość żyłki na szpuli, oraz stan sprzętu"):
    /// the HUD's movable parts (HudLayout: an offset from the default place, a share of the screen), the round minimap
    /// (Minimap, painted on its own thread), the tackle icons on the right (the bait on the bottom or not and the depth
    /// there, the line clip, the line left on the spool, the condition of the rod, reel, line and hook from green to
    /// red), the F1 card written from the keys bound now (Controls), the settings' STEROWANIE and INTERFEJS tabs and the
    /// HUD's layout editor (Panel.HudLayout: drag the parts with the mouse).
    /// </summary>
    public sealed partial class GameRoot
    {
        // ================================================================== where the HUD's parts stand
        private Matrix4x4 _hudBase = Matrix4x4.identity;

        /// <summary>A HUD part drawn shifted to where the player put it (GUI.matrix; disposed, the matrix is restored).</summary>
        private readonly struct HudPlace : IDisposable
        {
            private readonly Matrix4x4 _before;

            public HudPlace(Matrix4x4 baseMatrix, Vector2 shift)
            {
                _before = GUI.matrix;
                GUI.matrix = baseMatrix * Matrix4x4.Translate(new Vector3(shift.x, shift.y, 0f));
            }

            public void Dispose() => GUI.matrix = _before;
        }

        private HudPlace Place(HudItem item, float w, float h) => new(_hudBase, HudShift(item, w, h));

        /// <summary>The bars' frame as DrawIndicators lays it out (bar's left x, its width, the line's bar y).</summary>
        private (float BarX, float Width, float Y) BarsFrame(float w, float h)
        {
            float bw = Mathf.Min(S(380), w * 0.34f);
            // the same middle as DrawIndicators: left of the hands and the reel in first person
            float cx = _player.ThirdPerson ? w / 2f : Mathf.Max(w * 0.31f, bw / 2f + S(150));
            return (cx - bw / 2f, bw, h - S(78));
        }

        private Rect MinimapDefault(float w) => new(w - S(28) - S(196), S(26), S(196), S(196));

        private const float StatusRow = 46f, StatusWidth = 268f;

        /// <summary>A part's place before the player moved it (screen pixels).</summary>
        private Rect HudDefault(HudItem item, float w, float h)
        {
            switch (item)
            {
                case HudItem.Clock:
                    return new Rect(S(22), S(16), S(560), S(104));
                case HudItem.Bars:
                {
                    var (x, bw, y) = BarsFrame(w, h);
                    return new Rect(x - S(152), y - S(46), bw + S(156), S(114));
                }
                case HudItem.Drag:
                {
                    // over the bars' right end (right of them the left hand lay on it in the 0.22.3 hold: smoke "hud")
                    var (x, bw, y) = BarsFrame(w, h);
                    return new Rect(x + bw - S(266), y - S(132), S(266), S(72));
                }
                case HudItem.Tackle:
                {
                    // on the right edge above the right forearm (lower, the text lay on the flannel sleeve; at h - 300 the
                    // right hand lifted in the fight reached it: smoke "hud" on 0.22.3)
                    float tw = Mathf.Min(S(520), w * 0.3f);
                    return new Rect(w - S(28) - tw, h - S(420), tw, S(72));
                }
                case HudItem.Minimap:
                    return MinimapDefault(w);
                case HudItem.Status:
                {
                    var m = MinimapDefault(w);
                    return new Rect(w - S(28) - S(StatusWidth), m.yMax + S(34), S(StatusWidth), S(StatusRow * 3f));
                }
                default:
                {
                    var s = HudDefault(HudItem.Status, w, h);
                    return new Rect(s.x, s.yMax + S(12), s.width, S(84));
                }
            }
        }

        /// <summary>How far the player moved a part (screen pixels), kept so the part stays whole on the screen.</summary>
        private Vector2 HudShift(HudItem item, float w, float h)
        {
            var share = HudLayout.Offset(item);
            if (share == Vector2.zero)
                return Vector2.zero;
            var r = HudDefault(item, w, h);
            return new Vector2(Mathf.Clamp(share.x * w, -r.x, w - r.xMax), Mathf.Clamp(share.y * h, -r.y, h - r.yMax));
        }

        /// <summary>Where a part is on the screen now (default place plus the player's shift).</summary>
        internal Rect HudRect(HudItem item)
        {
            float w = UnityEngine.Screen.width, h = UnityEngine.Screen.height;
            var r = HudDefault(item, w, h);
            r.position += HudShift(item, w, h);
            return r;
        }

        // ================================================================== the tackle's state as the icons show it
        internal struct TackleReadout
        {
            public bool InWater, OnBottom, Fight, Flying;
            public float Depth, OverBottom;
            public bool ClipOn, ClipStopped;
            public float ClipAt;
            public float SpoolLeft, SpoolCapacity;
            public bool SpoolLow;
            public float Rod, Reel, Line, Hook;
        }

        /// <summary>What the icons show, read from the rod now (the smoke compares it with the rod's own state).</summary>
        internal TackleReadout ReadTackle()
        {
            float cap = _rod.SpoolCapacity, left = _rod.SpoolLeft;
            return new TackleReadout
            {
                InWater = _rod.TackleInWater,
                OnBottom = _rod.TackleOnBottom,
                Fight = _rod.State == RodState.Fight,
                Flying = _rod.State == RodState.Flying,
                Depth = _rod.DepthAtTackle,
                OverBottom = _rod.BaitOverBottom,
                ClipOn = _rod.ClipOn,
                ClipStopped = _rod.StoppedByClip,
                ClipAt = _rod.ClipDistance,
                SpoolLeft = left,
                SpoolCapacity = cap,
                // little left: under a fifth of the spool or under 30 m (a fish's run would strip it)
                SpoolLow = left < Mathf.Max(cap * 0.2f, 30f),
                Rod = _rod.RodHealth,
                Reel = _rod.ReelHealth,
                Line = _rod.LineHealth,
                Hook = _rod.HookHealth,
            };
        }

        private static float Health(in TackleReadout r, int piece) => piece switch { 0 => r.Rod, 1 => r.Reel, 2 => r.Line, _ => r.Hook };

        /// <summary>Green at 100 %, yellow at 50 %, red at 0 % (the condition of a piece of tackle).</summary>
        internal static Color HealthColour(float health) => health >= 0.5f
            ? Color.Lerp(WarnCol, GoodCol, (health - 0.5f) / 0.5f)
            : Color.Lerp(BadCol, WarnCol, Mathf.Clamp01(health / 0.5f));

        // the icons' texts, rebuilt a few times a second (not every OnGUI call)
        private string _groundTitle = "", _groundNote = "", _clipTitle = "", _clipNote = "", _spoolTitle = "", _spoolNote = "";
        private readonly string[] _gearPercent = { "", "", "", "" };
        private float _readoutNext;
        private TackleReadout _readout;
        private GUIStyle? _hudStrong, _hudSmall, _hudSmallCentre, _hudTag, _keyButton, _keyButtonHot, _keyLabel;
        private float _hudStylesFor = -1f;
        private Texture2D? _glyphGround, _glyphClip, _glyphSpool, _disc, _arrow, _ringTex, _tile;

        private void HudArt()
        {
            if (_glyphGround == null)
            {
                Vector2[] Stroke(params int[] xy)
                {
                    var points = new Vector2[xy.Length / 2];
                    for (int i = 0; i < points.Length; i++)
                        points[i] = new Vector2(xy[i * 2], xy[i * 2 + 1]);
                    return points;
                }
                Vector2[] Ring(float cx, float cy, float r, int n = 20)
                {
                    var p = new Vector2[n + 1];
                    for (int i = 0; i <= n; i++)
                    {
                        float a = i * Mathf.PI * 2f / n;
                        p[i] = new Vector2(cx + Mathf.Cos(a) * r, cy + Mathf.Sin(a) * r);
                    }
                    return p;
                }
                // the bottom: the water's surface, the line down to a sinker lying on the bed, the bed hatched
                _glyphGround = GearGlyph(Stroke(8, 66, 18, 70, 28, 66, 38, 70, 48, 66, 58, 70, 68, 66, 74, 68), Stroke(40, 66, 40, 30),
                    Ring(40, 24, 6, 12), Stroke(6, 15, 74, 15), Stroke(14, 15, 9, 8), Stroke(28, 15, 23, 8), Stroke(42, 15, 37, 8),
                    Stroke(56, 15, 51, 8), Stroke(70, 15, 65, 8));
                // the clip: the spool seen from the front, the line on it, the clip on its rim
                _glyphClip = GearGlyph(Ring(36, 36, 25), Ring(36, 36, 9, 14), Stroke(36, 61, 48, 70, 62, 70, 66, 64, 58, 58, 50, 62));
                // the spool: front view, the hub and the wound line in rings
                _glyphSpool = GearGlyph(Ring(40, 40, 30), Ring(40, 40, 22), Ring(40, 40, 15), Ring(40, 40, 7, 12), Stroke(40, 70, 40, 78));
            }
            if (_disc == null)
            {
                _disc = Disc(32, 0.82f, false);
                _ringTex = Disc(256, 0.985f, true);
                _arrow = Arrow(48);
                _tile = Flat(new Color(0.03f, 0.06f, 0.065f, 0.62f), new Color(1f, 1f, 1f, 0.14f));
            }
            if (_hudStrong == null || !Mathf.Approximately(_hudStylesFor, _scale))
            {
                _hudStylesFor = _scale;
                _hudStrong = new GUIStyle(_text!) { font = _fontBold, fontSize = Mathf.RoundToInt(17 * _scale), wordWrap = false };
                _hudSmall = new GUIStyle(_small!) { fontSize = Mathf.RoundToInt(14 * _scale), wordWrap = false };
                _hudSmallCentre = new GUIStyle(_hudSmall) { alignment = TextAnchor.UpperCenter };
                _hudTag = new GUIStyle(_label!) { wordWrap = false };
                _keyButton = new GUIStyle(_button!) { fontSize = Mathf.RoundToInt(16 * _scale), font = _fontBold };
                _keyButtonHot = new GUIStyle(_keyButton) { normal = { background = _keyButton.onNormal.background, textColor = Accent } };
                _keyLabel = new GUIStyle(_text!) { fontSize = Mathf.RoundToInt(16 * _scale), wordWrap = false, clipping = TextClipping.Clip };
            }
        }

        /// <summary>A soft white disc (markers) or a ring (the minimap's rim) on a transparent square.</summary>
        private static Texture2D Disc(int size, float edge, bool ring)
        {
            var t = new Texture2D(size, size, TextureFormat.RGBA32, false) { hideFlags = HideFlags.HideAndDontSave, wrapMode = TextureWrapMode.Clamp };
            var px = new Color[size * size];
            float half = size * 0.5f;
            for (int y = 0; y < size; y++)
                for (int x = 0; x < size; x++)
                {
                    float r = new Vector2(x + 0.5f - half, y + 0.5f - half).magnitude / half;
                    float a = ring
                        ? Mathf.Clamp01(1f - Mathf.Abs(r - edge) * half * 0.55f)
                        : Mathf.Clamp01((edge - r) * half * 0.5f + 0.5f);
                    px[y * size + x] = new Color(1f, 1f, 1f, a);
                }
            t.SetPixels(px);
            t.Apply(false, true);
            return t;
        }

        /// <summary>The angler's arrow on the minimap: a pointed chevron, up.</summary>
        private static Texture2D Arrow(int size)
        {
            var t = new Texture2D(size, size, TextureFormat.RGBA32, false) { hideFlags = HideFlags.HideAndDontSave, wrapMode = TextureWrapMode.Clamp };
            var px = new Color[size * size];
            Vector2 tip = new(0.5f, 0.95f), left = new(0.14f, 0.08f), notch = new(0.5f, 0.3f), right = new(0.86f, 0.08f);
            static float Side(Vector2 a, Vector2 b, Vector2 p) => (b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x);
            for (int y = 0; y < size; y++)
                for (int x = 0; x < size; x++)
                {
                    var p = new Vector2((x + 0.5f) / size, (y + 0.5f) / size);
                    // inside the two triangles tip-left-notch and tip-notch-right
                    bool a = Side(tip, left, p) >= 0f && Side(left, notch, p) >= 0f && Side(notch, tip, p) >= 0f;
                    bool b = Side(tip, notch, p) >= 0f && Side(notch, right, p) >= 0f && Side(right, tip, p) >= 0f;
                    bool a2 = Side(tip, left, p) <= 0f && Side(left, notch, p) <= 0f && Side(notch, tip, p) <= 0f;
                    bool b2 = Side(tip, notch, p) <= 0f && Side(notch, right, p) <= 0f && Side(right, tip, p) <= 0f;
                    px[y * size + x] = new Color(1f, 1f, 1f, a || b || a2 || b2 ? 1f : 0f);
                }
            t.SetPixels(px);
            t.Apply(false, true);
            return t;
        }

        private void RefreshReadout()
        {
            if (Time.unscaledTime < _readoutNext)
                return;
            _readoutNext = Time.unscaledTime + 0.12f;
            var r = _readout = ReadTackle();
            var pl = System.Globalization.CultureInfo.GetCultureInfo("pl-PL");
            if (r.Fight)
            {
                _groundTitle = "HOL";
                _groundNote = "ryba na żyłce";
            }
            else if (r.Flying)
            {
                _groundTitle = "W LOCIE";
                _groundNote = "zestaw leci";
            }
            else if (!r.InWater)
            {
                _groundTitle = "POZA WODĄ";
                _groundNote = "zestaw przy wędce";
            }
            else if (r.OnBottom)
            {
                _groundTitle = "NA DNIE";
                _groundNote = string.Format(pl, "głębokość {0:0.0} m", r.Depth);
            }
            else
            {
                _groundTitle = "W TONI";
                _groundNote = string.Format(pl, "{0:0.0} m nad dnem · głęb. {1:0.0} m", r.OverBottom, r.Depth);
            }
            _clipTitle = r.ClipOn ? string.Format(pl, "KLIPS {0:0.0} m", r.ClipAt) : "KLIPS ODPIĘTY";
            _clipNote = r.ClipOn ? (r.ClipStopped ? "rzut zatrzymany na klipsie" : "rzut zatrzyma się na klipsie")
                : $"{Controls.Key(Act.Clip)} – zapnij z zestawem w wodzie";
            _spoolTitle = string.Format(pl, "ŻYŁKA {0:0} / {1:0} m", r.SpoolLeft, r.SpoolCapacity);
            _spoolNote = r.SpoolLow ? "mało żyłki!" : "";     // the title already gives metres left / capacity
            for (int i = 0; i < 4; i++)
                _gearPercent[i] = $"{Health(r, i) * 100f:0}%";
        }

        // ================================================================== drawing the new parts
        /// <summary>The minimap, the tackle icons and the tackle's condition (DrawHud, after its own parts).</summary>
        private void DrawHudExtras(float w, float h)
        {
            HudArt();
            // a key capture left behind when the settings closed must not keep Esc from the pause
            if (_panel != Panel.Settings || _settingsTab != 4)
                _capture = null;
            bool editing = _panel == Panel.HudLayout;
            if (_panel != Panel.None && !editing)
                return;
            using (Place(HudItem.Minimap, w, h))
                DrawMinimap(MinimapDefault(w));
            // the float close up (FloatPreview), under the clock on the left
            if (!editing && _floatPreview != null && _floatPreview.Texture is { } fpt)
            {
                var fr = new Rect(S(22), S(132), S(FloatPreview.Width * 0.75f), S(FloatPreview.Height * 0.75f));
                var oldC = GUI.color;
                GUI.color = new Color(0.02f, 0.045f, 0.05f, 0.72f);
                GUI.DrawTexture(new Rect(fr.x - S(3), fr.y - S(3), fr.width + S(6), fr.height + S(6)), White);
                GUI.color = oldC;
                GUI.DrawTexture(fr, fpt, ScaleMode.ScaleAndCrop, false);
            }
            if (!_rod.RodVisible && !editing)
                return;
            RefreshReadout();
            var r = _readout;
            using (Place(HudItem.Status, w, h))
            {
                var s = HudDefault(HudItem.Status, w, h);
                float row = S(StatusRow);
                var groundTint = r.InWater ? (r.OnBottom ? Accent : new Color(0.55f, 0.8f, 0.96f)) : r.Fight || r.Flying ? Ink : Muted;
                StatusRowDraw(new Rect(s.x, s.y, s.width, row), _glyphGround!, groundTint, _groundTitle, _groundNote, null);
                StatusRowDraw(new Rect(s.x, s.y + row, s.width, row), _glyphClip!, r.ClipOn ? Accent : Muted, _clipTitle, _clipNote, null);
                float fill = r.SpoolCapacity > 0f ? Mathf.Clamp01(r.SpoolLeft / r.SpoolCapacity) : 0f;
                var spoolTint = r.SpoolLow ? BadCol : fill < 0.5f ? WarnCol : GoodCol;
                StatusRowDraw(new Rect(s.x, s.y + 2f * row, s.width, row), _glyphSpool!, spoolTint, _spoolTitle, _spoolNote, fill);
            }
            using (Place(HudItem.Gear, w, h))
            {
                InventoryArt();
                var g = HudDefault(HudItem.Gear, w, h);
                Shadowed(new Rect(g.x, g.y, g.width, S(18)), "STAN SPRZĘTU", _hudTag!);
                int pieces = _rod.Method == FishingSim.Core.Methods.FishingMethod.Spinning ? 3 : 4;
                float cell = (g.width - S(6) * (pieces - 1)) / pieces;
                for (int i = 0; i < pieces; i++)
                {
                    var c = new Rect(g.x + i * (cell + S(6)), g.y + S(20), cell, S(42));
                    GUI.DrawTexture(c, _tile!);
                    float hp = Health(r, i);
                    var tint = HealthColour(hp);
                    // a strip along the tile's foot in the piece's colour, as long as its condition
                    var old = GUI.color;
                    GUI.color = new Color(tint.r, tint.g, tint.b, 0.9f);
                    GUI.DrawTexture(new Rect(c.x + S(3), c.yMax - S(5), (c.width - S(6)) * Mathf.Clamp01(hp), S(3)), White);
                    GUI.color = old;
                    DrawGearGlyph(new Rect(c.x + (c.width - S(34)) / 2f, c.y + S(2), S(34), S(34)), i, tint);
                    Shadowed(new Rect(c.x, c.yMax + S(2), c.width, S(20)), _gearPercent[i], _hudSmallCentre!);
                }
            }
        }

        private void StatusRowDraw(Rect row, Texture2D glyph, Color tint, string title, string note, float? fill)
        {
            float icon = S(40);
            var box = new Rect(row.x, row.y, icon, icon);
            GUI.DrawTexture(box, _tile!);
            var old = GUI.color;
            GUI.color = tint;
            GUI.DrawTexture(new Rect(box.x + S(4), box.y + S(4), icon - S(8), icon - S(8)), glyph, ScaleMode.ScaleToFit);
            GUI.color = old;
            float tx = box.xMax + S(10), tw = row.xMax - tx;
            Shadowed(new Rect(tx, row.y + S(1), tw, S(22)), title, _hudStrong!);
            if (fill is { } f)
            {
                var bar = new Rect(tx, row.y + S(23), Mathf.Min(tw, S(120)), S(4));
                Bar(bar, f, tint);
                Shadowed(new Rect(bar.xMax + S(8), row.y + S(17), tw - bar.width - S(8), S(18)), note, _hudSmall!);
            }
            else
                Shadowed(new Rect(tx, row.y + S(21), tw, S(18)), note, _hudSmall!);
        }

        // ------------------------------------------------------------------ the minimap
        private Minimap? _minimap;
        private FloatPreview? _floatPreview;
        private float _rangeFor = -1f;
        private string _rangeText = "";

        /// <summary>The fishery's chart for the minimap (BakeLakeChart: its pixels, row 0 = the map's south edge).</summary>
        private void ChartForMinimap(Color32[] pixels, int width, int height, Lake lake)
        {
            _minimap ??= new Minimap();
            _minimap.SetSource(pixels, width, height, lake.XMin, lake.ZMin, lake.Width / width, lake.Length / height);
        }

        internal Minimap? MinimapNow => _minimap;

        /// <summary>The direction the angler looks, degrees from +Z (north) towards +X.</summary>
        private float ViewYaw
        {
            get
            {
                var f = _player.Forward;
                return Mathf.Atan2(f.x, f.z) * Mathf.Rad2Deg;
            }
        }

        private void DrawMinimap(Rect area)
        {
            if (_minimap == null || !_minimap.HasSource)
                return;
            if (Event.current.type == EventType.Repaint)
                _minimap.Tick(_player.transform.position, ViewYaw);
            if (_minimap.Texture == null)
                return;
            var old = GUI.color;
            // the bezel: a dark glass disc a little larger than the map, the map, a steel hairline and an amber ring
            float pad = S(6);
            var outer = new Rect(area.x - pad, area.y - pad, area.width + 2f * pad, area.height + 2f * pad);
            GUI.color = new Color(0.02f, 0.045f, 0.05f, 0.72f);
            GUI.DrawTexture(outer, _disc!);
            GUI.color = Color.white;
            GUI.DrawTexture(area, _minimap.Texture);
            GUI.color = new Color(Accent.r, Accent.g, Accent.b, 0.85f);
            GUI.DrawTexture(area, _ringTex!);
            GUI.color = new Color(0.8f, 0.86f, 0.9f, 0.5f);
            GUI.DrawTexture(outer, _ringTex!);
            var centre = _minimap.ShownAt;
            float yaw = _minimap.ShownYaw, radius = _minimap.ShownRadius;
            var plaza = _world.Lake.Location.PlazaCenter;
            var hub = Minimap.Project(new Vector3(plaza.X,0f,plaza.Y), centre, yaw, radius, area, out _);
            Dot(hub, S(11), Accent, true);
            foreach (var door in _village.Doors)
            {
                var point = Minimap.Project(door.At, centre, yaw, radius, area, out bool nearby);
                if (nearby) Dot(point,S(6),Color.white,true);
            }
            // the other anglers by the water and their floats
            if (_anglers != null)
                foreach (var (seat, flt) in _anglers.Spots)
                {
                    var p = Minimap.Project(seat, centre, yaw, radius, area, out bool inside);
                    if (inside)
                        Dot(p, S(9), new Color(0.72f, 0.86f, 1f, 0.95f), true);
                    var q = Minimap.Project(flt, centre, yaw, radius, area, out bool fin);
                    if (fin)
                        Dot(q, S(5), new Color(0.95f, 0.62f, 0.3f, 0.8f), false);
                }
            // the own float, lure or feeder (in the fight: the fish), pinned to the rim when beyond it
            if (_rod.State is RodState.Flying or RodState.Waiting or RodState.Nibble or RodState.Bite or RodState.Fight)
            {
                var at = _rod.State == RodState.Fight ? _rod.FishAt : _rod.SmokeEndTackleAt;
                var p = Minimap.Project(at, centre, yaw, radius, area, out _);
                Dot(p, S(13), Color.black, false);
                Dot(p, S(10), new Color(1f, 0.34f, 0.18f, 1f), false);
                MinimapFloatAt = GUI.matrix.MultiplyPoint3x4(p);     // on the screen (the part may be moved)
            }
            else
                MinimapFloatAt = null;
            // the angler: an arrow in the middle, always up (the map turns)
            var mid = area.center;
            GUI.color = new Color(0f, 0f, 0f, 0.6f);
            GUI.DrawTexture(new Rect(mid.x - S(10), mid.y - S(10) + S(1.5f), S(20), S(20)), _arrow!);
            GUI.color = Accent;
            GUI.DrawTexture(new Rect(mid.x - S(9), mid.y - S(9), S(18), S(18)), _arrow!);
            // north on the rim
            var north = Minimap.Project(new Vector3(centre.x, 0f, centre.y + radius * 2f), centre, yaw, radius, area, out _);
            GUI.color = new Color(0.02f, 0.04f, 0.05f, 0.85f);
            GUI.DrawTexture(new Rect(north.x - S(10), north.y - S(10), S(20), S(20)), _disc!);
            GUI.color = old;
            GUI.Label(new Rect(north.x - S(10), north.y - S(9), S(20), S(18)), "N", _hudSmallCentre!);
            if (!Mathf.Approximately(_rangeFor, radius))
            {
                _rangeFor = radius;
                _rangeText = $"zasięg {radius:0} m";
            }
            Shadowed(new Rect(area.x, area.yMax + S(6), area.width, S(18)), _rangeText, _hudSmallCentre!);
        }

        /// <summary>Where the own end tackle was drawn on the minimap last (screen pixels; the smoke).</summary>
        internal Vector2? MinimapFloatAt { get; private set; }

        private void Dot(Vector2 p, float size, Color c, bool outline)
        {
            var old = GUI.color;
            if (outline)
            {
                GUI.color = new Color(0f, 0f, 0f, 0.7f);
                GUI.DrawTexture(new Rect(p.x - size * 0.65f, p.y - size * 0.65f, size * 1.3f, size * 1.3f), _disc!);
            }
            GUI.color = c;
            GUI.DrawTexture(new Rect(p.x - size / 2f, p.y - size / 2f, size, size), _disc!);
            GUI.color = old;
        }

        // ================================================================== the F1 card from the keys bound now
        private int _helpFor = -1;
        private string _helpText = "";

        /// <summary>The F1 card's text with the keys as they are bound now (rebuilt when a key changes).</summary>
        internal string ControlsHelpText()
        {
            if (_helpFor == Controls.Version && _helpText.Length > 0)
                return _helpText;
            _helpFor = Controls.Version;
            string K(Act a) => "<b>" + Controls.Key(a) + "</b>";
            var sb = new StringBuilder();
            sb.Append($"{K(Act.Forward)} {K(Act.Left)} {K(Act.Back)} {K(Act.Right)} – chodzenie, {K(Act.Run)} – bieg, <b>mysz</b> – rozglądanie\n");
            sb.Append($"{K(Act.Cast)} (przytrzymaj) – siła rzutu rośnie od 0 do 100 % i stoi; puść, żeby zarzucić; {K(Act.Lift)} w trakcie – anuluj rzut\n");
            sb.Append($"{K(Act.Cast)} w wodzie – zwijanie zestawu (przynęta pracuje, spławik płynie do brzegu)\n");
            sb.Append($"{K(Act.Lift)} – zacięcie, gdy spławik zanurkuje / szczytówka się ugnie; przytrzymaj – podniesienie wędki\n");
            sb.Append($"{K(Act.Bail)} – kabłąk (żyłka schodzi swobodnie; {Controls.Key(Act.Cast)} zamyka), {K(Act.Clip)} – klips: zapnij z zestawem w wodzie, następny rzut zatrzyma się na tej odległości\n");
            sb.Append($"W holu: {K(Act.Cast)} – zwijanie, {K(Act.Lift)} – podnoszenie wędki, <b>kółko</b> – hamulec\n");
            sb.Append($"Spinning – automatyczne zacięcie, {K(Act.Lift)} – szarpnij lub trzymaj wysoko, {K(Act.Run)}+{K(Act.Cast)} – szybciej; zaczep: {K(Act.Lift)} szarpnij, {K(Act.Cast)} ciągnij\n");
            sb.Append($"{K(Act.Rest)} – odłóż wędkę lub podnieś przy wolnych rękach, {K(Act.Pick1)}–{K(Act.Pick9)} – sprzęt z paska lub wędka z podpórki\n");
            sb.Append($"{K(Act.FloatDepth)}+kółko – grunt spławika, {K(Act.ReelSpeed)}+kółko – prędkość zwijania, {K(Act.LooseFeed)} – garść zanęty, {K(Act.Sharpen)} – ostrzenie haczyka\n");
            sb.Append($"Złowiona ryba: {K(Act.Keep)} – do siatki, {K(Act.Release)} – wypuść\n");
            sb.Append($"{K(Act.Inventory)} – ekwipunek, {K(Act.Shop)} – sklep, {K(Act.Keepnet)} – siatka, {K(Act.Records)} – rekordy, {K(Act.Map)} – mapa, {K(Act.Details)} – szczegóły, <b>Esc</b> – pauza\n");
            sb.Append($"{K(Act.Interact)} – sklepy, skup, wędzarnia, łódka, ognisko, tablica, grzyby i jagody\n");
            sb.Append($"{K(Act.Dig)} – kopanie łopatą, {K(Act.InsectNet)} – siatka na owady, {K(Act.LiftNet)} – podrywka\n");
            sb.Append($"Łódka: {K(Act.Forward)}/{K(Act.Back)} wiosła, {K(Act.Left)}/{K(Act.Right)} skręt, {K(Act.Anchor)} kotwica\n\n");
            sb.Append("Pasek ŻYŁKA pokazuje obciążenie żyłki z haczykiem, pasek WĘDKA obciążenie kija; biała kreska to punkt, w którym hamulec zaczyna oddawać żyłkę. ");
            sb.Append("Ikony po prawej: grunt (zestaw na dnie lub w toni, głębokość), klips, żyłka na szpuli i stan sprzętu (zielony 100 %, czerwony zużyty). ");
            sb.Append("Klawisze zmienisz w Ustawieniach (STEROWANIE), położenie elementów HUD w zakładce INTERFEJS.");
            _helpText = sb.ToString();
            return _helpText;
        }

        private void DrawControlsHelp(float w, float h)
        {
            string help = ControlsHelpText();
            float pw = S(860);
            float textHeight = _text!.CalcHeight(new GUIContent(help), pw - S(52));
            var r = Centre(w, h, pw, Mathf.Min(h - S(16), S(44) + S(56) + textHeight + S(16) + S(48)));
            GUI.Label(new Rect(r.x, r.y, r.width, S(40)), "STEROWANIE", _title);
            GUI.Label(new Rect(r.x, r.y + S(56), r.width, textHeight), help, _text);
            if (GUI.Button(new Rect(r.x, r.yMax - S(48), S(220), S(46)), "Zamknij", _button))
                ClosePanel();
            if (GUI.Button(new Rect(r.x + S(232), r.yMax - S(48), S(260), S(46)), "Zmień klawisze", _button))
            {
                _settingsBack = Panel.None;
                _settingsTab = 4;
                _panel = Panel.Settings;
            }
        }

        // ================================================================== settings: STEROWANIE
        private static readonly Act[] ControlsLeft =
        {
            Act.Forward, Act.Back, Act.Left, Act.Right, Act.Run, Act.Cast, Act.Lift, Act.Bail, Act.Clip, Act.FloatDepth,
            Act.ReelSpeed, Act.LooseFeed, Act.Sharpen, Act.Details,
        };
        private static readonly Act[] ControlsRight =
        {
            Act.Interact, Act.Anchor, Act.Inventory, Act.Shop, Act.Keepnet, Act.Records, Act.Map, Act.Dig, Act.InsectNet,
            Act.LiftNet, Act.Keep, Act.Release, Act.Pause, Act.Help,
        };

        private Act? _capture;
        private int _captureFrame = -1;
        private bool _swallowMouseUp;
        private string _controlsNote = "";

        /// <summary>The settings wait for a key to give an action (Esc then cancels the wait, not the panel).</summary>
        private bool ControlsCapturing => _capture != null;

        private void PollCapture()
        {
            if (_capture is not { } act)
                return;
            var e = Event.current;
            if (e.type != EventType.Layout || Time.frameCount == _captureFrame)
                return;
            _captureFrame = Time.frameCount;
            var key = Controls.PressedThisFrame();
            if (key == KeyCode.None)
                return;
            _capture = null;
            if (key == KeyCode.Escape)
            {
                _controlsNote = "Anulowano zmianę klawisza.";
                return;
            }
            // a mouse button: its release must not press the button under the cursor
            _swallowMouseUp = key is >= KeyCode.Mouse0 and <= KeyCode.Mouse6;
            _controlsNote = Controls.Rebind(act, key, out string why)
                ? $"„{Controls.NameOf(act)}”: {Controls.KeyName(key)}. {why}"
                : why;
        }

        private void DrawControlsTab(Rect r, float y)
        {
            HudArt();
            PollCapture();
            var e = Event.current;
            if (_swallowMouseUp && e.type == EventType.MouseUp)
            {
                _swallowMouseUp = false;
                GUIUtility.hotControl = 0;
                e.Use();
            }
            float col = (r.width - S(24)) / 2f, row = S(42), key = S(128);
            void Column(Act[] acts, float x)
            {
                float yy = y;
                foreach (var a in acts)
                {
                    bool locked = Controls.IsLocked(a), waiting = _capture == a;
                    GUI.Label(new Rect(x, yy + S(8), col - key - S(10), S(28)), Controls.NameOf(a), _keyLabel!);
                    var b = new Rect(x + col - key, yy, key, S(38));
                    string label = waiting ? "naciśnij…" : Controls.Key(a) + (locked ? "  ·  stały" : "");
                    GUI.enabled = !locked;
                    if (GUI.Button(b, label, waiting ? _keyButtonHot : _keyButton) && !locked)
                    {
                        _capture = waiting ? null : a;
                        _captureFrame = Time.frameCount;
                        _controlsNote = waiting ? "" : $"Naciśnij nowy klawisz lub przycisk myszy dla „{Controls.NameOf(a)}” (Esc – anuluj).";
                    }
                    GUI.enabled = true;
                    yy += row;
                }
            }
            Column(ControlsLeft, r.x);
            Column(ControlsRight, r.x + col + S(24));
            float by = y + row * ControlsLeft.Length + S(6);
            if (GUI.Button(new Rect(r.x, by, S(260), S(42)), "Przywróć domyślne", _button))
            {
                _capture = null;
                Controls.ResetAll();
                _controlsNote = "Przywrócono domyślne klawisze.";
            }
            // a view option of the controls (Dostęp for the user, 2026-12-14)
            if (GUI.Button(new Rect(r.x, by + S(52), S(520), S(42)), "Spojrzenie na kołowrotek przy rzucie: " + (Settings.ReelGlance ? "tak" : "nie"), _button))
                Settings.ReelGlance = !Settings.ReelGlance;
            if (GUI.Button(new Rect(r.x + S(536), by + S(52), S(420), S(42)), "Podgląd spławika: " + (Settings.FloatPreview ? "tak" : "nie"), _button))
                Settings.FloatPreview = !Settings.FloatPreview;
            string note = _controlsNote.Length > 0 ? _controlsNote
                : "Kliknij akcję i naciśnij nowy klawisz. Klawisz zajęty przez inną akcję przechodzi na zamianę. Esc i F1 są stałe.";
            GUI.Label(new Rect(r.x + S(276), by - S(2), r.width - S(276), S(50)), note, _small);
        }

        // ================================================================== settings: INTERFEJS (the HUD's layout)
        private string DrawInterfaceTab(Rect r, float y)
        {
            HudArt();
            GUI.Label(new Rect(r.x, y, r.width, S(30)), "Układ HUD", _hudStrong!);
            GUI.Label(new Rect(r.x, y + S(32), r.width, S(80)),
                "Zegar z pogodą, paski obciążenia i rzutu, hamulec, panel sprzętu, minimapę i ikony zestawu można przesunąć myszą. " +
                "Układ zapisuje się w procentach ekranu, więc pasuje do każdej rozdzielczości.", _small);
            y += S(118);
            GUI.Label(new Rect(r.x, y + S(10), r.width * 0.5f, S(30)), "Obecny układ", _text);
            GUI.Label(new Rect(r.x + r.width * 0.5f, y + S(10), r.width * 0.5f, S(30)), HudLayout.IsDefault ? "domyślny" : "własny", _text);
            y += S(56);
            bool inGame = _screen == Screen.Play;
            GUI.enabled = inGame;
            if (GUI.Button(new Rect(r.x, y, S(320), S(46)), "Edytuj układ HUD", _accentButton))
            {
                _panel = Panel.HudLayout;
                Settings.Save();
            }
            GUI.enabled = true;
            if (GUI.Button(new Rect(r.x + S(336), y, S(320), S(46)), "Przywróć domyślny układ", _button))
                HudLayout.ResetAll();
            y += S(60);
            return inGame ? "W edytorze przeciągnij elementy; Gotowe zapisuje układ, Esc wraca do gry."
                : "Edycja układu działa w grze (Esc, Ustawienia, INTERFEJS).";
        }

        // ================================================================== the layout editor (Panel.HudLayout)
        private HudItem? _dragging;
        private Vector2 _dragFrom, _dragShare;

        /// <summary>The smoke: 0 play (no panel, the cursor captured), 1 the layout editor, 2 the F1 card.</summary>
        internal void SmokeHudPanel(int which)
        {
            HudEditorForShot = which == 1;
            switch (which)
            {
                case 1: OpenPanel(Panel.HudLayout); break;
                case 2: OpenPanel(Panel.Help); break;
                default:
                    _panel = Panel.None;
                    SetCursor(true);
                    break;
            }
        }

        /// <summary>The smoke's picture of the editor: draws the frames without the mouse.</summary>
        internal static bool HudEditorForShot { get; set; }

        private void DrawHudEditor(float w, float h)
        {
            HudArt();
            var e = Event.current;
            // the bar at the top middle: what to do, reset, done
            var bar = new Rect((w - S(720)) / 2f, S(120), S(720), S(118));
            GUI.Box(bar, "", _panelStyle);
            GUI.Label(new Rect(bar.x + S(22), bar.y + S(12), bar.width - S(44), S(30)), "UKŁAD HUD", _title);
            GUI.Label(new Rect(bar.x + S(22), bar.y + S(46), bar.width - S(44), S(24)),
                "Przeciągnij elementy myszą. Zapis w procentach ekranu.", _small);
            if (GUI.Button(new Rect(bar.x + S(22), bar.yMax - S(42), S(300), S(34)), "Przywróć domyślny układ", _button))
                HudLayout.ResetAll();
            if (GUI.Button(new Rect(bar.xMax - S(182), bar.yMax - S(42), S(160), S(34)), "Gotowe", _accentButton))
            {
                HudLayout.Save();
                ClosePanel();
                return;
            }
            // the frames of the parts; the one under the mouse is picked up and moved
            var mouse = e.mousePosition;
            HudItem? hover = null;
            for (int i = HudLayout.Count - 1; i >= 0 && !bar.Contains(mouse); i--)
                if (HudRect((HudItem)i).Contains(mouse))
                {
                    hover = (HudItem)i;
                    break;
                }
            switch (e.type)
            {
                case EventType.MouseDown when e.button == 0 && hover is { } picked:
                    _dragging = picked;
                    _dragFrom = mouse;
                    _dragShare = HudLayout.Offset(picked);
                    // the shift as the screen shows it (clamped): moving from there, not from a share off the screen
                    var shown = HudShift(picked, w, h);
                    _dragShare = new Vector2(shown.x / w, shown.y / h);
                    e.Use();
                    break;
                case EventType.MouseDrag when _dragging is { } moving:
                    var d = mouse - _dragFrom;
                    HudLayout.SetOffset(moving, _dragShare + new Vector2(d.x / w, d.y / h));
                    e.Use();
                    break;
                case EventType.MouseUp when _dragging is { } dropped:
                    var at = HudShift(dropped, w, h);
                    HudLayout.SetOffset(dropped, new Vector2(at.x / w, at.y / h));   // kept as drawn (within the screen)
                    HudLayout.Save();
                    _dragging = null;
                    e.Use();
                    break;
            }
            if (e.type != EventType.Repaint)
                return;
            var old = GUI.color;
            for (int i = 0; i < HudLayout.Count; i++)
            {
                var item = (HudItem)i;
                var rect = HudRect(item);
                bool hot = _dragging == item || _dragging == null && hover == item && !HudEditorForShot;
                var edge = hot ? Accent : new Color(1f, 1f, 1f, 0.55f);
                GUI.color = new Color(edge.r, edge.g, edge.b, hot ? 0.12f : 0.05f);
                GUI.DrawTexture(rect, White);
                GUI.color = edge;
                float t = S(2);
                GUI.DrawTexture(new Rect(rect.x, rect.y, rect.width, t), White);
                GUI.DrawTexture(new Rect(rect.x, rect.yMax - t, rect.width, t), White);
                GUI.DrawTexture(new Rect(rect.x, rect.y, t, rect.height), White);
                GUI.DrawTexture(new Rect(rect.xMax - t, rect.y, t, rect.height), White);
                GUI.color = new Color(0.02f, 0.04f, 0.05f, 0.85f);
                var tag = new Rect(rect.x, rect.y - S(22), Mathf.Min(rect.width, S(240)), S(20));
                if (tag.y < 0f) tag.y = rect.yMax + S(2);
                GUI.DrawTexture(tag, White);
                GUI.color = old;
                GUI.Label(new Rect(tag.x + S(6), tag.y + S(2), tag.width - S(8), S(18)), HudLayout.Names[i], _hudTag!);
            }
            GUI.color = old;
        }
    }
}
