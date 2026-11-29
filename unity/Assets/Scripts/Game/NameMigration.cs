using System;
using System.IO;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// The game became Fishfold in 0.14 (the product name, so Unity's data folder and PlayerPrefs moved with it): at the
    /// first start under the new name, the old "Fishing Sim" data folder (accounts, profiles, the texture cache, logs;
    /// on Linux also the settings) is copied to the new one and, on Windows, the old settings' registry key (graphics,
    /// controls) to the new key. The old copies stay where they were.
    /// </summary>
    internal static class NameMigration
    {
        private const string OldProduct = "Fishing Sim";
        private const string Marker = "fishfold_migrated";

        [RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.BeforeSceneLoad)]
        private static void Run()
        {
            if (Application.productName == OldProduct)
                return;
            try
            {
                CopyFolder();
            }
            catch (Exception e)
            {
                Debug.LogWarning("NameMigration: the old data folder could not be copied: " + e.Message);
            }
            if (Application.platform == RuntimePlatform.WindowsPlayer)
                try
                {
                    CopyRegistry();
                }
                catch (Exception e)
                {
                    Debug.LogWarning("NameMigration: the old settings could not be copied: " + (e.InnerException ?? e).Message);
                }
        }

        private static void CopyFolder()
        {
            string now = Application.persistentDataPath;
            string? parent = Path.GetDirectoryName(now);
            if (parent == null)
                return;
            string old = Path.Combine(parent, OldProduct);
            if (!Directory.Exists(old))
                return;
            // only while the new name has no player data yet (Unity itself makes the folder and its "Unity" cache first)
            if (File.Exists(Path.Combine(now, "profile.json")) || Directory.Exists(Path.Combine(now, "accounts")))
                return;
            int files = Copy(old, now, true);
            Debug.Log($"NameMigration: {files} files copied from {old}");
        }

        /// <summary>The caches (texcache: about 1 GB of baked textures, Unity's own) are moved, not copied: instant on the
        /// same disk, and only the old version would have to bake them again.</summary>
        private static readonly string[] Moved = { "texcache", "meshcache", "Unity" };

        private static int Copy(string from, string to, bool top)
        {
            Directory.CreateDirectory(to);
            int n = 0;
            foreach (var f in Directory.GetFiles(from))
            {
                string target = Path.Combine(to, Path.GetFileName(f));
                if (File.Exists(target))
                    continue;
                File.Copy(f, target, false);
                n++;
            }
            foreach (var d in Directory.GetDirectories(from))
            {
                string target = Path.Combine(to, Path.GetFileName(d));
                if (top && Array.IndexOf(Moved, Path.GetFileName(d)) >= 0)
                {
                    // a cache the new name already began is kept (it fills itself again); else the old one moves over
                    if (Directory.Exists(target))
                        continue;
                    try
                    {
                        Directory.Move(d, target);
                        continue;
                    }
                    catch (IOException)
                    {
                        // another disk or in use: copied below
                    }
                }
                n += Copy(d, target, false);
            }
            return n;
        }

        /// <summary>HKCU\Software\company\Fishing Sim -> ...\Fishfold, through reflection (the scripts build against
        /// .NET Standard, which has no registry; the Windows player's runtime does).</summary>
        private static void CopyRegistry()
        {
            var registry = Type.GetType("Microsoft.Win32.Registry, mscorlib");
            var keyType = Type.GetType("Microsoft.Win32.RegistryKey, mscorlib");
            var kindType = Type.GetType("Microsoft.Win32.RegistryValueKind, mscorlib");
            if (registry == null || keyType == null || kindType == null)
                return;
            var user = registry.GetField("CurrentUser")?.GetValue(null);
            if (user == null)
                return;
            string basePath = $"Software\\{Application.companyName}\\";
            var open = keyType.GetMethod("OpenSubKey", new[] { typeof(string) });
            var create = keyType.GetMethod("CreateSubKey", new[] { typeof(string) });
            var names = keyType.GetMethod("GetValueNames", Type.EmptyTypes);
            var get = keyType.GetMethod("GetValue", new[] { typeof(string) });
            var kind = keyType.GetMethod("GetValueKind", new[] { typeof(string) });
            var set = keyType.GetMethod("SetValue", new[] { typeof(string), typeof(object), kindType });
            var close = keyType.GetMethod("Close", Type.EmptyTypes);
            if (open == null || create == null || names == null || get == null || kind == null || set == null)
                return;
            var oldKey = open.Invoke(user, new object[] { basePath + OldProduct });
            if (oldKey == null)
                return;
            // every old setting the new key does not have yet, once (Unity writes its own window values under the new
            // name before any script runs, so the key is never empty)
            var newKey = create.Invoke(user, new object[] { basePath + Application.productName });
            if (newKey == null)
                return;
            var have = new System.Collections.Generic.HashSet<string>((string[])names.Invoke(newKey, null)!);
            if (!have.Contains(Marker))
            {
                int n = 0;
                foreach (var name in (string[])names.Invoke(oldKey, null)!)
                {
                    if (have.Contains(name))
                        continue;
                    try
                    {
                        set.Invoke(newKey, new[] { name, get.Invoke(oldKey, new object[] { name }), kind.Invoke(oldKey, new object[] { name }) });
                        n++;
                    }
                    catch (System.Reflection.TargetInvocationException e)
                    {
                        Debug.LogWarning($"NameMigration: setting {name} not copied: {e.InnerException?.Message}");
                    }
                }
                var dword = Enum.Parse(kindType, "DWord");
                set.Invoke(newKey, new[] { Marker, (object)1, dword });
                Debug.Log($"NameMigration: {n} settings copied from the old registry key");
            }
            close?.Invoke(newKey, null);
            close?.Invoke(oldKey, null);
        }
    }
}
