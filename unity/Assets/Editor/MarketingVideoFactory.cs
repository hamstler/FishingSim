using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Text;
using UnityEditor;
using UnityEngine;
using Debug = UnityEngine.Debug;

namespace FishingSim.EditorTools
{
    /// <summary>
    /// Tools > Marketing > Video Factory: the editor's front of tools/marketing/factory.py (the campaign, storyboards,
    /// camera paths, timelines, recording on the built game, captions, voiceover, rendering, QA and the social media
    /// package). Every step is a factory command; "Run Everything" runs them in order. Steps run in the background and
    /// stream their output to the Console; the window lists the campaign's videos for "Record Selected Video".
    /// </summary>
    public sealed class MarketingVideoFactory : EditorWindow
    {
        private const string Menu = "Tools/Marketing/Video Factory/";
        private static Process? _running;
        private static readonly StringBuilder Output = new();
        private static string _status = "idle";

        private Vector2 _scroll;
        private readonly List<(string Id, string Title)> _videos = new();
        private int _selected;
        private string _campaign = "Campaign_01";

        private static string Root => Path.GetFullPath(Path.Combine(Application.dataPath, "..", ".."));
        private static string Python => Environment.GetEnvironmentVariable("FISHSIM_PYTHON") is { Length: > 0 } p ? p : "python";

        [MenuItem(Menu + "Open Window", priority = 0)]
        public static void Open() => GetWindow<MarketingVideoFactory>("Video Factory").Show();

        [MenuItem(Menu + "Generate Campaign", priority = 20)] public static void Campaign() => Run("campaign");
        [MenuItem(Menu + "Generate Storyboards", priority = 21)] public static void Storyboards() => Run("storyboards");
        [MenuItem(Menu + "Generate Camera Paths", priority = 22)] public static void CameraPaths() => Run("camera-paths");
        [MenuItem(Menu + "Generate Video Timelines", priority = 23)] public static void Timelines() => Run("timelines");
        [MenuItem(Menu + "Build Recording Player", priority = 40)] public static void Build() => Run("build");
        [MenuItem(Menu + "Record Selected Video", priority = 41)] public static void RecordSelected()
        {
            string id = EditorPrefs.GetString("FishingSim.Marketing.Selected", "");
            if (id.Length == 0)
            {
                Debug.LogWarning("Video Factory: open the window and pick a video first (Tools > Marketing > Video Factory > Open Window).");
                Open();
                return;
            }
            Run($"record --video {id}");
        }
        [MenuItem(Menu + "Record All Videos", priority = 42)] public static void RecordAll() => Run("record --all");
        [MenuItem(Menu + "Generate Captions", priority = 60)] public static void Captions() => Run("captions");
        [MenuItem(Menu + "Generate Voiceover", priority = 61)] public static void Voiceover() => Run("voiceover");
        [MenuItem(Menu + "Render Final Videos", priority = 62)] public static void Render() => Run("render --all");
        [MenuItem(Menu + "Run Quality Assurance", priority = 63)] public static void Qa() => Run("qa --all");
        [MenuItem(Menu + "Export Social Media Package", priority = 64)] public static void Package() => Run("package");
        [MenuItem(Menu + "Run Everything (campaign to package)", priority = 80)] public static void All() => Run("all");
        [MenuItem(Menu + "Run Pilots (3 videos)", priority = 81)] public static void Pilots() => Run("all --pilots");
        [MenuItem(Menu + "Stop Running Step", priority = 100)] public static void Stop()
        {
            if (_running is { HasExited: false })
                _running.Kill();
        }

        /// <summary>Runs one factory command in the background (one at a time; heavy steps also wait for the PC's queue).</summary>
        public static void Run(string command)
        {
            if (_running is { HasExited: false })
            {
                Debug.LogWarning($"Video Factory: still running ({_status}); wait or Stop Running Step.");
                return;
            }
            string script = Path.Combine(Root, "tools", "marketing", "factory.py");
            var info = new ProcessStartInfo(Python, $"-I \"{script}\" {command}")
            {
                WorkingDirectory = Root,
                UseShellExecute = false,
                RedirectStandardOutput = true,
                RedirectStandardError = true,
                CreateNoWindow = true,
                StandardOutputEncoding = Encoding.UTF8,
                StandardErrorEncoding = Encoding.UTF8,
            };
            info.EnvironmentVariables["PYTHONIOENCODING"] = "utf-8";
            _status = command;
            Output.Clear();
            Debug.Log($"Video Factory: {command}");
            try
            {
                _running = new Process { StartInfo = info, EnableRaisingEvents = true };
                _running.OutputDataReceived += (_, e) => Line(e.Data, false);
                _running.ErrorDataReceived += (_, e) => Line(e.Data, true);
                _running.Exited += (_, _) => EditorApplication.delayCall += () =>
                {
                    int code = _running?.ExitCode ?? -1;
                    if (code == 0)
                        Debug.Log($"Video Factory: {command} done");
                    else
                        Debug.LogError($"Video Factory: {command} failed (exit {code})");
                    _status = $"{command}: exit {code}";
                };
                _running.Start();
                _running.BeginOutputReadLine();
                _running.BeginErrorReadLine();
            }
            catch (Exception e)
            {
                Debug.LogError($"Video Factory: cannot start {Python} ({e.Message}). Set FISHSIM_PYTHON to python.exe.");
                _status = "idle";
            }
        }

        private static void Line(string? text, bool error)
        {
            if (string.IsNullOrEmpty(text))
                return;
            lock (Output)
                Output.AppendLine(text);
            EditorApplication.delayCall += () =>
            {
                if (error && text!.Contains("ERROR"))
                    Debug.LogError("Video Factory: " + text);
                else
                    Debug.Log("Video Factory: " + text);
            };
        }

        private void OnEnable() => Reload();

        private void Reload()
        {
            _videos.Clear();
            string manifest = Path.Combine(Root, "Marketing", _campaign, "campaign_manifest.json");
            if (!File.Exists(manifest))
                return;
            // the manifest's videos: "id" and "title" pairs (a small scan; the factory owns the format)
            string json = File.ReadAllText(manifest);
            int at = 0;
            while ((at = json.IndexOf("\"id\": \"", at, StringComparison.Ordinal)) >= 0)
            {
                at += 7;
                int end = json.IndexOf('"', at);
                string id = json.Substring(at, end - at);
                int t = json.IndexOf("\"title\": \"", end, StringComparison.Ordinal);
                string title = "";
                if (t >= 0)
                {
                    t += 10;
                    title = json.Substring(t, json.IndexOf('"', t) - t);
                }
                if (id.Length is > 0 and <= 4)
                    _videos.Add((id, title));
                at = end;
            }
            string sel = EditorPrefs.GetString("FishingSim.Marketing.Selected", "");
            _selected = Math.Max(0, _videos.FindIndex(v => v.Id == sel));
        }

        private void OnGUI()
        {
            EditorGUILayout.LabelField("Marketing Video Factory", EditorStyles.boldLabel);
            _campaign = EditorGUILayout.TextField("Campaign", _campaign);
            EditorGUILayout.LabelField("Status", _status);
            if (GUILayout.Button("Reload campaign"))
                Reload();
            EditorGUILayout.Space();
            if (_videos.Count == 0)
                EditorGUILayout.HelpBox("No campaign yet: Generate Campaign.", MessageType.Info);
            else
            {
                var labels = _videos.ConvertAll(v => $"{v.Id}  {v.Title}").ToArray();
                int pick = EditorGUILayout.Popup("Video", _selected, labels);
                if (pick != _selected || !EditorPrefs.HasKey("FishingSim.Marketing.Selected"))
                {
                    _selected = pick;
                    EditorPrefs.SetString("FishingSim.Marketing.Selected", _videos[_selected].Id);
                }
            }
            EditorGUILayout.Space();
            using (new EditorGUILayout.HorizontalScope())
            {
                if (GUILayout.Button("Campaign")) Campaign();
                if (GUILayout.Button("Storyboards")) Storyboards();
                if (GUILayout.Button("Camera Paths")) CameraPaths();
                if (GUILayout.Button("Timelines")) Timelines();
            }
            using (new EditorGUILayout.HorizontalScope())
            {
                if (GUILayout.Button("Build Player")) Build();
                if (GUILayout.Button("Record Selected")) RecordSelected();
                if (GUILayout.Button("Record All")) RecordAll();
            }
            using (new EditorGUILayout.HorizontalScope())
            {
                if (GUILayout.Button("Captions")) Captions();
                if (GUILayout.Button("Voiceover")) Voiceover();
                if (GUILayout.Button("Render")) Render();
                if (GUILayout.Button("QA")) Qa();
                if (GUILayout.Button("Package")) Package();
            }
            using (new EditorGUILayout.HorizontalScope())
            {
                if (GUILayout.Button("Run Pilots")) Pilots();
                if (GUILayout.Button("Run Everything")) All();
                if (GUILayout.Button("Stop")) Stop();
            }
            EditorGUILayout.Space();
            _scroll = EditorGUILayout.BeginScrollView(_scroll);
            string text;
            lock (Output)
                text = Output.ToString();
            EditorGUILayout.TextArea(text, GUILayout.ExpandHeight(true));
            EditorGUILayout.EndScrollView();
            if (_running is { HasExited: false })
                Repaint();
        }
    }
}
