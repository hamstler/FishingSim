using System;
using System.Globalization;
using System.IO;
using System.Text;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>The HUD's parts the player can move (settings, INTERFEJS: "Układ HUD").</summary>
    public enum HudItem { Clock, Bars, Drag, Tackle, Minimap, Status, Gear }

    /// <summary>
    /// Where the player moved each HUD part: an offset from its default place as a share of the screen's width and
    /// height, so one layout fits every resolution (the parts' own sizes follow the interface scale, the offsets the
    /// screen). Saved in persistentDataPath/hud_layout.cfg (item=x;y lines; FISHSIM_NO_SAVE: nothing written unless
    /// <see cref="FilePath"/> is set).
    /// </summary>
    public static class HudLayout
    {
        public static readonly int Count = Enum.GetValues(typeof(HudItem)).Length;
        private static readonly Vector2[] Offsets = new Vector2[Count];
        private static bool _loaded;

        public static readonly string[] Names = { "Zegar i pogoda", "Pasek obciążenia i rzutu", "Hamulec", "Panel sprzętu", "Minimapa", "Ikony zestawu", "Stan sprzętu" };

        public static string? FilePath { get; set; }

        private static string? PathNow => FilePath ?? (Environment.GetEnvironmentVariable("FISHSIM_NO_SAVE") == "1"
            ? null : Path.Combine(Application.persistentDataPath, "hud_layout.cfg"));

        /// <summary>The part's offset from its default place (share of the screen; 0, 0 = default).</summary>
        public static Vector2 Offset(HudItem item)
        {
            if (!_loaded) Load();
            return Offsets[(int)item];
        }

        public static void SetOffset(HudItem item, Vector2 share)
        {
            if (!_loaded) Load();
            Offsets[(int)item] = share;
        }

        public static bool IsDefault
        {
            get
            {
                if (!_loaded) Load();
                foreach (var o in Offsets)
                    if (o != Vector2.zero) return false;
                return true;
            }
        }

        public static void ResetAll()
        {
            Array.Clear(Offsets, 0, Offsets.Length);
            _loaded = true;
            Save();
        }

        public static void Load()
        {
            Array.Clear(Offsets, 0, Offsets.Length);
            _loaded = true;
            string? path = PathNow;
            if (path == null || !File.Exists(path))
                return;
            try
            {
                foreach (var raw in File.ReadAllLines(path))
                {
                    var parts = raw.Split('=');
                    if (parts.Length != 2 || !Enum.TryParse(parts[0].Trim(), out HudItem item))
                        continue;
                    var xy = parts[1].Split(';');
                    if (xy.Length == 2 && float.TryParse(xy[0], NumberStyles.Float, CultureInfo.InvariantCulture, out float x)
                        && float.TryParse(xy[1], NumberStyles.Float, CultureInfo.InvariantCulture, out float y))
                        Offsets[(int)item] = new Vector2(Mathf.Clamp(x, -1f, 1f), Mathf.Clamp(y, -1f, 1f));
                }
            }
            catch (Exception e)
            {
                Debug.LogWarning($"HUD layout could not read {path}: {e.Message}");
            }
        }

        public static void Save()
        {
            string? path = PathNow;
            if (path == null)
                return;
            try
            {
                var sb = new StringBuilder("# Fishfold: układ HUD (przesunięcie od domyślnego miejsca, część szerokości;wysokości ekranu)\n");
                for (int i = 0; i < Count; i++)
                    sb.Append((HudItem)i).Append('=')
                      .Append(Offsets[i].x.ToString("0.#####", CultureInfo.InvariantCulture)).Append(';')
                      .Append(Offsets[i].y.ToString("0.#####", CultureInfo.InvariantCulture)).Append('\n');
                File.WriteAllText(path, sb.ToString());
            }
            catch (Exception e)
            {
                Debug.LogWarning($"HUD layout could not save {path}: {e.Message}");
            }
        }
    }
}
