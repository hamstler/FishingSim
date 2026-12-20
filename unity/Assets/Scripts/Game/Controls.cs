using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>What the player does with a key or a mouse button (the Godot game's Bindings.Act).</summary>
    public enum Act
    {
        Forward, Back, Left, Right, Run,
        Cast, Lift, Bail, Clip, FloatDepth, ReelSpeed, LooseFeed, Sharpen, Details,
        Interact, Anchor, Inventory, Shop, Keepnet, Records, Map, Dig, InsectNet, LiftNet,
        Keep, Release,
        Pause, Help, Rest, Pick1, Pick2, Pick3, Pick4, Pick5, Pick6, Pick7, Pick8, Pick9,
    }

    /// <summary>
    /// The one place every key and mouse button of the game is read (the Godot game's src/Bindings.cs): each action has
    /// a key or a mouse button (KeyCode.Mouse0 = LPM), rebound in the settings (STEROWANIE: click an action, press the new
    /// key; a key another action of the same moment already has is swapped onto that one), saved in
    /// persistentDataPath/controls.cfg (action=KeyCode lines; FISHSIM_NO_SAVE: the defaults, nothing written unless
    /// <see cref="FilePath"/> is set, as the smoke does). Esc (pause) and F1 (this card) are fixed and cannot be given to
    /// another action. The smoke drives actions through <see cref="Simulate"/> as if their key were held.
    /// </summary>
    public static class Controls
    {
        /// <summary>When an action is read: the catch's two decisions share keys with the play's actions (E, R).</summary>
        private enum Moment { Play, Catch }

        private readonly struct Info
        {
            public readonly KeyCode Default;
            public readonly string Name;
            public readonly Moment When;
            public readonly bool Locked;

            public Info(KeyCode key, string name, Moment when = Moment.Play, bool locked = false)
            {
                Default = key;
                Name = name;
                When = when;
                Locked = locked;
            }
        }

        private static readonly Info[] Infos =
        {
            new(KeyCode.W, "Naprzód (chodzenie, wiosła)"),
            new(KeyCode.S, "Wstecz"),
            new(KeyCode.A, "W lewo (skręt łódką)"),
            new(KeyCode.D, "W prawo (skręt łódką)"),
            new(KeyCode.LeftShift, "Bieg, szybsze zwijanie i wiosłowanie"),
            new(KeyCode.Mouse0, "Rzut (przytrzymaj), zwijanie"),
            new(KeyCode.Mouse1, "Zacięcie, podniesienie wędki, anulowanie rzutu"),
            new(KeyCode.F, "Kabłąk: otwórz / zamknij"),
            new(KeyCode.Q, "Klips na szpuli: zapnij / odepnij"),
            new(KeyCode.LeftControl, "Grunt spławika (z kółkiem)"),
            new(KeyCode.R, "Prędkość zwijania (z kółkiem)"),
            new(KeyCode.V, "Garść zanęty przy spławiku"),
            new(KeyCode.B, "Ostrzenie haczyka (osełka)"),
            new(KeyCode.Tab, "Szczegóły (przytrzymaj)"),
            new(KeyCode.E, "Użyj: sklep, łódka, ognisko, tablica"),
            new(KeyCode.X, "Kotwica (w łódce)"),
            new(KeyCode.I, "Ekwipunek i montaż zestawu"),
            new(KeyCode.T, "Katalog sklepu"),
            new(KeyCode.K, "Siatka z rybami"),
            new(KeyCode.J, "Rekordy i dziennik"),
            new(KeyCode.M, "Mapa łowiska"),
            new(KeyCode.G, "Kopanie łopatą"),
            new(KeyCode.H, "Siatka na owady"),
            new(KeyCode.L, "Podrywka"),
            new(KeyCode.E, "Złowiona ryba: do siatki", Moment.Catch),
            new(KeyCode.R, "Złowiona ryba: wypuść", Moment.Catch),
            new(KeyCode.Escape, "Pauza, zamknięcie okna", Moment.Play, true),
            new(KeyCode.F1, "Karta sterowania", Moment.Play, true),
            new(KeyCode.Alpha0, "Odłóż / podnieś wędkę", Moment.Play),
            new(KeyCode.Alpha1, "Slot 1", Moment.Play),
            new(KeyCode.Alpha2, "Slot 2", Moment.Play),
            new(KeyCode.Alpha3, "Slot 3", Moment.Play),
            new(KeyCode.Alpha4, "Slot 4", Moment.Play),
            new(KeyCode.Alpha5, "Slot 5", Moment.Play),
            new(KeyCode.Alpha6, "Slot 6", Moment.Play),
            new(KeyCode.Alpha7, "Slot 7", Moment.Play),
            new(KeyCode.Alpha8, "Slot 8", Moment.Play),
            new(KeyCode.Alpha9, "Slot 9", Moment.Play),
        };

        public static readonly int Count = Infos.Length;
        private static readonly KeyCode[] Keys = new KeyCode[Infos.Length];
        private static bool _loaded;

        /// <summary>Changes every time a key is rebound (the F1 card and the hints rebuild their text when it moves).</summary>
        public static int Version { get; private set; }

        /// <summary>Where the keys are saved; null = persistentDataPath/controls.cfg, or nothing under FISHSIM_NO_SAVE.</summary>
        public static string? FilePath { get; set; }

        private static string? PathNow => FilePath ?? (Environment.GetEnvironmentVariable("FISHSIM_NO_SAVE") == "1"
            ? null : Path.Combine(Application.persistentDataPath, "controls.cfg"));

        /// <summary>Keys nobody may take: the pause and this card, the wheel's own moves aside.</summary>
        public static bool Reserved(KeyCode key) => key is KeyCode.Escape or KeyCode.F1 or KeyCode.None;

        public static string NameOf(Act a) => Infos[(int)a].Name;
        public static bool IsLocked(Act a) => Infos[(int)a].Locked;

        public static KeyCode KeyOf(Act a)
        {
            Ensure();
            return Keys[(int)a];
        }

        /// <summary>The key's short name as the game writes it ("LPM", "Shift", "E").</summary>
        public static string Key(Act a) => KeyName(KeyOf(a));

        public static string KeyName(KeyCode k) => k switch
        {
            KeyCode.Mouse0 => "LPM",
            KeyCode.Mouse1 => "PPM",
            KeyCode.Mouse2 => "ŚPM",
            KeyCode.Mouse3 => "Mysz 4",
            KeyCode.Mouse4 => "Mysz 5",
            KeyCode.Mouse5 => "Mysz 6",
            KeyCode.Mouse6 => "Mysz 7",
            KeyCode.LeftShift or KeyCode.RightShift => "Shift",
            KeyCode.LeftControl or KeyCode.RightControl => "Ctrl",
            KeyCode.LeftAlt or KeyCode.RightAlt => "Alt",
            KeyCode.Space => "Spacja",
            KeyCode.Return => "Enter",
            KeyCode.Backspace => "Backspace",
            KeyCode.CapsLock => "Caps Lock",
            KeyCode.Escape => "Esc",
            KeyCode.UpArrow => "↑",
            KeyCode.DownArrow => "↓",
            KeyCode.LeftArrow => "←",
            KeyCode.RightArrow => "→",
            >= KeyCode.Alpha0 and <= KeyCode.Alpha9 => ((int)(k - KeyCode.Alpha0)).ToString(),
            >= KeyCode.Keypad0 and <= KeyCode.Keypad9 => "Num " + (int)(k - KeyCode.Keypad0),
            _ => k.ToString(),
        };

        // ------------------------------------------------------------------ reading (no allocation)
        public static bool Held(Act a) => Pressed(KeyOf(a)) || Sim(a, 0);
        public static bool Down(Act a) => PressedNow(KeyOf(a), true) || Sim(a, 1);
        public static bool Up(Act a) => PressedNow(KeyOf(a), false) || Sim(a, 2);

        // a binding to one Shift, Ctrl or Alt counts either side's key (the old checks read both Ctrl keys)
        private static KeyCode Twin(KeyCode k) => k switch
        {
            KeyCode.LeftShift => KeyCode.RightShift,
            KeyCode.LeftControl => KeyCode.RightControl,
            KeyCode.LeftAlt => KeyCode.RightAlt,
            _ => KeyCode.None,
        };

        private static bool Pressed(KeyCode k) => k != KeyCode.None && (Input.GetKey(k) || Twin(k) is var t && t != KeyCode.None && Input.GetKey(t));

        private static bool PressedNow(KeyCode k, bool down)
        {
            if (k == KeyCode.None) return false;
            var t = Twin(k);
            return down ? Input.GetKeyDown(k) || t != KeyCode.None && Input.GetKeyDown(t)
                        : Input.GetKeyUp(k) || t != KeyCode.None && Input.GetKeyUp(t);
        }

        // ------------------------------------------------------------------ the smoke's hands on the keys
        private static readonly bool[] SimNow = new bool[Infos.Length], SimBefore = new bool[Infos.Length];
        private static int _simFrame = -1;
        private static bool _simAny;

        /// <summary>The smoke holds (true) or lets go (false) an action's key: Held from now, Down for the first frame
        /// after the press, Up for the first frame after the release.</summary>
        public static void Simulate(Act a, bool held)
        {
            Step();
            SimNow[(int)a] = held;
            _simAny = true;
        }

        /// <summary>Lets go of every simulated key.</summary>
        public static void SimulateNone()
        {
            Array.Clear(SimNow, 0, SimNow.Length);
            Array.Clear(SimBefore, 0, SimBefore.Length);
            Array.Clear(SimFrameState, 0, SimFrameState.Length);
            _simAny = false;
        }

        private static void Step()
        {
            if (_simFrame == Time.frameCount) return;
            // the frame moved on: what was held in the last frame read becomes "before"
            if (_simFrame >= 0)
                Array.Copy(SimFrameState, SimBefore, SimBefore.Length);
            Array.Copy(SimNow, SimFrameState, SimNow.Length);
            _simFrame = Time.frameCount;
        }

        private static readonly bool[] SimFrameState = new bool[Infos.Length];

        private static bool Sim(Act a, int what)
        {
            if (!_simAny) return false;
            Step();
            int i = (int)a;
            return what switch
            {
                0 => SimFrameState[i],
                1 => SimFrameState[i] && !SimBefore[i],
                _ => !SimFrameState[i] && SimBefore[i],
            };
        }

        // ------------------------------------------------------------------ rebinding
        /// <summary>
        /// Gives <paramref name="a"/> the key <paramref name="key"/>; an action of the same moment that had it gets
        /// <paramref name="a"/>'s old key (a swap). Refused (false, <paramref name="why"/>) for the fixed actions and the
        /// reserved keys.
        /// </summary>
        public static bool Rebind(Act a, KeyCode key, out string why)
        {
            Ensure();
            why = "";
            if (IsLocked(a))
            {
                why = $"„{NameOf(a)}” ma stały klawisz ({Key(a)}).";
                return false;
            }
            if (Reserved(key))
            {
                why = $"{KeyName(key)} jest zarezerwowany.";
                return false;
            }
            var old = Keys[(int)a];
            if (old == key)
                return true;
            for (int i = 0; i < Keys.Length; i++)
                if (i != (int)a && Keys[i] == key && Infos[i].When == Infos[(int)a].When)
                {
                    Keys[i] = old;
                    why = $"Zamiana: „{Infos[i].Name}” ma teraz {KeyName(old)}.";
                }
            Keys[(int)a] = key;
            Version++;
            Save();
            return true;
        }

        /// <summary>Every action back on its default key.</summary>
        public static void ResetAll()
        {
            for (int i = 0; i < Keys.Length; i++)
                Keys[i] = Infos[i].Default;
            _loaded = true;
            Version++;
            Save();
        }

        /// <summary>The actions that share a key at the same moment (none after any rebind: the smoke checks it).</summary>
        public static string Clashes()
        {
            Ensure();
            var sb = new StringBuilder();
            for (int i = 0; i < Keys.Length; i++)
                for (int j = i + 1; j < Keys.Length; j++)
                    if (Keys[i] == Keys[j] && Infos[i].When == Infos[j].When)
                        sb.Append((Act)i).Append('/').Append((Act)j).Append(' ');
            return sb.ToString();
        }

        private static void Ensure()
        {
            if (!_loaded)
                Load();
        }

        /// <summary>Reads the saved keys (missing or unknown lines keep the default; a reserved key or a clash is dropped).</summary>
        public static void Load()
        {
            for (int i = 0; i < Keys.Length; i++)
                Keys[i] = Infos[i].Default;
            _loaded = true;
            Version++;
            string? path = PathNow;
            if (path == null || !File.Exists(path))
                return;
            try
            {
                foreach (var raw in File.ReadAllLines(path))
                {
                    var parts = raw.Split('=');
                    if (parts.Length != 2 || !Enum.TryParse(parts[0].Trim(), out Act a) || IsLocked(a)
                        || !Enum.TryParse(parts[1].Trim(), out KeyCode key) || Reserved(key))
                        continue;
                    // a saved key another action already holds at the same moment: swapped, as a rebind does
                    Rebinding = true;
                    Rebind(a, key, out _);
                    Rebinding = false;
                }
            }
            catch (Exception e)
            {
                Debug.LogWarning($"CONTROLS could not read {path}: {e.Message}");
            }
        }

        private static bool Rebinding;

        private static void Save()
        {
            string? path = PathNow;
            if (path == null || Rebinding)
                return;
            try
            {
                var sb = new StringBuilder("# Fishfold: klawisze (akcja=KeyCode)\n");
                for (int i = 0; i < Keys.Length; i++)
                    if (!Infos[i].Locked)
                        sb.Append((Act)i).Append('=').Append(Keys[i]).Append('\n');
                File.WriteAllText(path, sb.ToString());
            }
            catch (Exception e)
            {
                Debug.LogWarning($"CONTROLS could not save {path}: {e.Message}");
            }
        }

        // ------------------------------------------------------------------ the settings' key capture
        private static KeyCode[]? _all;

        /// <summary>A key or mouse button pressed this frame (the settings' capture), None if none.</summary>
        public static KeyCode PressedThisFrame()
        {
            _all ??= (KeyCode[])Enum.GetValues(typeof(KeyCode));
            foreach (var k in _all)
            {
                if (k == KeyCode.None || k >= KeyCode.JoystickButton0)
                    continue;
                if (Input.GetKeyDown(k))
                    return k;
            }
            return KeyCode.None;
        }
    }
}
