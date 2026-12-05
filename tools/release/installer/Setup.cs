// FishingSim's own Windows installer (no third-party installer tool: Inno Setup needs a paid licence for commercial use).
// Compiled with the C# compiler that ships with Windows (.NET Framework 4.x, present on every Windows 10/11):
//   powershell -File tools/release/build_installer.ps1
// setup.exe looks for the game's data parts next to itself (FishingSim-<ver>-Windows-czesc*.zip: GitHub takes files up
// to 2 GB), unpacks them into the chosen folder (Program Files by default), adds Start-menu and desktop shortcuts and an
// entry in "Apps / Uninstall a program". "setup.exe /uninstall" (copied as Odinstaluj.exe into the game's folder) removes it.
// C# 5 only (the compiler in Windows): no string interpolation, no ?. operator.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.IO.Compression;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;
using Microsoft.Win32;

[assembly: AssemblyTitle("Fishfold - instalator")]
[assembly: AssemblyProduct("Fishfold")]
[assembly: AssemblyCopyright("Copyright (c) 2026 Krystian Naskręski")]

namespace FishingSimSetup
{
    static class Info
    {
        public const string Name = "Fishfold";

        /// <summary>The shortcuts' name before 0.14 (the game was called Fishing Sim): removed on install and uninstall.</summary>
        public const string OldName = "Fishing Sim";
        public const string Exe = "FishingSim.exe";
        public const string Publisher = "Krystian Naskręski";
        public const string UninstallKey = @"Software\Microsoft\Windows\CurrentVersion\Uninstall\FishingSim";
        public const string Uninstaller = "Odinstaluj.exe";

        public static string Version
        {
            get
            {
                Version v = Assembly.GetExecutingAssembly().GetName().Version;
                return v.Major + "." + v.Minor + "." + v.Build;
            }
        }

        public static string StartMenuLink
        {
            get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.CommonPrograms), Name + ".lnk"); }
        }

        public static string DesktopLink
        {
            get { return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.CommonDesktopDirectory), Name + ".lnk"); }
        }

        public static void RemoveOldLinks()
        {
            foreach (var folder in new[] { Environment.SpecialFolder.CommonPrograms, Environment.SpecialFolder.CommonDesktopDirectory })
            {
                string old = Path.Combine(Environment.GetFolderPath(folder), OldName + ".lnk");
                if (File.Exists(old)) File.Delete(old);
            }
        }
    }

    static class Program
    {
        [STAThread]
        static int Main(string[] args)
        {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            bool quiet = Array.IndexOf(args, "/quiet") >= 0;
            if (args.Length > 0 && args[0] == "/uninstall")
                return Uninstall.FromGameFolder(quiet);
            if (args.Length > 2 && args[0] == "/uninstall2")
            {
                int parent;
                int.TryParse(args[2], out parent);
                return Uninstall.Run(args[1], parent, quiet);
            }
            if (quiet)
            {
                // unattended install (tests): setup.exe /quiet [folder]
                string dir = DefaultFolder();
                for (int i = 0; i < args.Length; i++)
                    if (args[i] != "/quiet") dir = args[i];
                try
                {
                    Installer.Run(Installer.FindParts(), dir, true, null);
                    return 0;
                }
                catch (Exception e)
                {
                    Console.Error.WriteLine(e.Message);
                    return 1;
                }
            }
            Application.Run(new SetupForm());
            return 0;
        }

        public static string DefaultFolder()
        {
            return Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles), "FishingSim");
        }
    }

    // unpacking, shortcuts, registry
    static class Installer
    {
        public static string Here
        {
            get { return Path.GetDirectoryName(Assembly.GetExecutingAssembly().Location); }
        }

        public const int PartCount = 3;

        public static List<string> FindParts()
        {
            List<string> parts = new List<string>();
            for (int i = 1; i <= PartCount; i++)
            {
                string path = Path.Combine(Here, "FishingSim-" + Info.Version + "-Windows-czesc" + i + ".zip");
                if (File.Exists(path))
                    parts.Add(path);
            }
            return parts;
        }

        // a part's entries start with the release folder ("FishingSim-0.12.0/..."): that prefix is dropped
        static string Relative(string entry)
        {
            entry = entry.Replace('\\', '/');
            int slash = entry.IndexOf('/');
            return slash < 0 ? entry : entry.Substring(slash + 1);
        }

        public delegate void Progress(double share, string text);

        public static void Run(List<string> parts, string dir, bool desktopLink, Progress progress)
        {
            if (parts.Count != PartCount)
                throw new Exception("Brakuje wymaganych części instalacji. Pobierz czesc1.zip, czesc2.zip i czesc3.zip.");
            dir = Path.GetFullPath(dir);
            if (Path.GetPathRoot(dir).TrimEnd(Path.DirectorySeparatorChar) == dir.TrimEnd(Path.DirectorySeparatorChar))
                throw new IOException("Wybierz folder gry na dysku.");
            dir = dir.TrimEnd(Path.DirectorySeparatorChar);
            long total = InstallFiles(parts, dir, progress);

            if (progress != null) progress(1, "Tworzenie skrótów...");
            string exe = Path.Combine(dir, Info.Exe);
            string uninstaller = Path.Combine(dir, Info.Uninstaller);
            Info.RemoveOldLinks();
            Shortcut(Info.StartMenuLink, exe, dir);
            if (desktopLink)
                Shortcut(Info.DesktopLink, exe, dir);
            else if (File.Exists(Info.DesktopLink))
                File.Delete(Info.DesktopLink);

            using (RegistryKey k = Registry.LocalMachine.CreateSubKey(Info.UninstallKey))
            {
                k.SetValue("DisplayName", Info.Name);
                k.SetValue("DisplayVersion", Info.Version);
                k.SetValue("Publisher", Info.Publisher);
                k.SetValue("InstallLocation", dir);
                k.SetValue("DisplayIcon", exe);
                k.SetValue("UninstallString", "\"" + uninstaller + "\" /uninstall");
                k.SetValue("QuietUninstallString", "\"" + uninstaller + "\" /uninstall /quiet");
                k.SetValue("NoModify", 1, RegistryValueKind.DWord);
                k.SetValue("NoRepair", 1, RegistryValueKind.DWord);
                k.SetValue("EstimatedSize", (int)(total / 1024), RegistryValueKind.DWord);
            }
        }

        internal static long InstallFiles(List<string> parts, string dir, Progress progress)
        {
            long total = 0;
            foreach (string p in parts)
                using (ZipArchive archive = ZipFile.OpenRead(p))
                    foreach (ZipArchiveEntry entry in archive.Entries)
                        total = checked(total + entry.Length);

            var drive = new DriveInfo(Path.GetPathRoot(dir));
            if (drive.AvailableFreeSpace < total + (64L << 20))
                throw new IOException("Za mało miejsca na bezpieczną instalację. Potrzeba " +
                    ((total + (64L << 20)) >> 20) + " MiB wolnego miejsca.");

            string stage = dir + ".install-" + Guid.NewGuid().ToString("N");
            string backup = stage + ".backup";
            Directory.CreateDirectory(stage);
            bool retainBackup = false;
            try
            {
                string stageRoot = stage + Path.DirectorySeparatorChar;
                long done = 0;
                byte[] buffer = new byte[1 << 20];
                foreach (string p in parts)
                    using (ZipArchive archive = ZipFile.OpenRead(p))
                        foreach (ZipArchiveEntry entry in archive.Entries)
                        {
                            string rel = Relative(entry.FullName);
                            if (rel.Length == 0) continue;
                            string target = Path.GetFullPath(Path.Combine(stage, rel));
                            if (!target.StartsWith(stageRoot, StringComparison.OrdinalIgnoreCase))
                                throw new IOException("Nieprawidłowa ścieżka w archiwum: " + entry.FullName);
                            if (rel.EndsWith("/"))
                            {
                                Directory.CreateDirectory(target);
                                continue;
                            }
                            Directory.CreateDirectory(Path.GetDirectoryName(target));
                            using (Stream from = entry.Open())
                            using (FileStream to = new FileStream(target, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                            {
                                int n;
                                long copied = 0;
                                while ((n = from.Read(buffer, 0, buffer.Length)) > 0)
                                {
                                    to.Write(buffer, 0, n);
                                    copied += n;
                                    done += n;
                                    if (progress != null) progress(total > 0 ? (double)done / total : 1, "Kopiowanie: " + rel);
                                }
                                if (copied != entry.Length)
                                    throw new IOException("Niepełny plik w archiwum: " + entry.FullName);
                            }
                        }

                if (!File.Exists(Path.Combine(stage, Info.Exe)) || !Directory.Exists(Path.Combine(stage, "FishingSim_Data")))
                    throw new IOException("W archiwach brakuje plików gry.");
                File.Copy(Assembly.GetExecutingAssembly().Location, Path.Combine(stage, Info.Uninstaller), true);
                Directory.CreateDirectory(dir);
                Directory.CreateDirectory(backup);
                var installed = new List<string>();
                var previous = new List<string>();
                try
                {
                    foreach (string source in Directory.GetFileSystemEntries(stage))
                    {
                        string name = Path.GetFileName(source);
                        string target = Path.Combine(dir, name);
                        if (File.Exists(target) || Directory.Exists(target))
                        {
                            MovePath(target, Path.Combine(backup, name));
                            previous.Add(name);
                        }
                        MovePath(source, target);
                        installed.Add(name);
                    }
                }
                catch
                {
                    retainBackup = true;
                    try
                    {
                        foreach (string name in installed)
                            MovePath(Path.Combine(dir, name), Path.Combine(stage, name));
                        foreach (string name in previous)
                            MovePath(Path.Combine(backup, name), Path.Combine(dir, name));
                        retainBackup = false;
                    }
                    catch (Exception e)
                    {
                        throw new IOException("Odzyskiwanie poprzedniej wersji przerwane. Kopia: " + backup, e);
                    }
                    throw;
                }
            }
            finally
            {
                CleanupStage(stage);
                if (!retainBackup) CleanupStage(backup);
            }
            return total;
        }

        static void MovePath(string source, string destination)
        {
            if (Directory.Exists(source)) Directory.Move(source, destination);
            else File.Move(source, destination);
        }

        static void CleanupStage(string path)
        {
            try { if (Directory.Exists(path)) Directory.Delete(path, true); }
            catch (IOException) { }
            catch (UnauthorizedAccessException) { }
        }
        // a .lnk through the Windows Script Host (late bound: no COM reference needed)
        static void Shortcut(string link, string target, string workDir)
        {
            Type shellType = Type.GetTypeFromProgID("WScript.Shell");
            object shell = Activator.CreateInstance(shellType);
            object lnk = shellType.InvokeMember("CreateShortcut", BindingFlags.InvokeMethod, null, shell, new object[] { link });
            Type t = lnk.GetType();
            t.InvokeMember("TargetPath", BindingFlags.SetProperty, null, lnk, new object[] { target });
            t.InvokeMember("WorkingDirectory", BindingFlags.SetProperty, null, lnk, new object[] { workDir });
            t.InvokeMember("IconLocation", BindingFlags.SetProperty, null, lnk, new object[] { target + ",0" });
            t.InvokeMember("Save", BindingFlags.InvokeMethod, null, lnk, null);
        }
    }

    static class Uninstall
    {
        // started from the game's folder: a copy in %TEMP% does the work (a running exe cannot delete its own folder)
        public static int FromGameFolder(bool quiet)
        {
            string dir = Installer.Here;
            if (!quiet && MessageBox.Show("Odinstalować " + Info.Name + " z folderu\n" + dir + "?\n\nZapisy gry i ustawienia "
                                          + "zostają w profilu użytkownika.", Info.Name, MessageBoxButtons.YesNo,
                                          MessageBoxIcon.Question) != DialogResult.Yes)
                return 1;
            string temp = Path.Combine(Path.GetTempPath(), "FishingSimUninstall.exe");
            File.Copy(Assembly.GetExecutingAssembly().Location, temp, true);
            ProcessStartInfo psi = new ProcessStartInfo(temp, "/uninstall2 \"" + dir + "\" " + Process.GetCurrentProcess().Id
                                                              + (quiet ? " /quiet" : ""));
            psi.UseShellExecute = false;
            Process.Start(psi);
            return 0;
        }

        public static int Run(string dir, int parent, bool quiet)
        {
            // the copy in the game's folder must have exited before its exe can go
            try { Process.GetProcessById(parent).WaitForExit(15000); }
            catch (Exception) { }
            Thread.Sleep(300);
            string error = null;
            try
            {
                if (!File.Exists(Path.Combine(dir, Info.Exe)))
                    throw new Exception("W folderze " + dir + " nie ma gry.");
                string exePath = Path.GetFullPath(Path.Combine(dir, Info.Exe));
                foreach (Process g in Process.GetProcessesByName(Path.GetFileNameWithoutExtension(Info.Exe)))
                {
                    string running = null;
                    try { running = g.MainModule.FileName; }
                    catch (Exception) { }
                    if (running == null || string.Equals(Path.GetFullPath(running), exePath, StringComparison.OrdinalIgnoreCase))
                        throw new Exception("Gra jest uruchomiona - zamknij ją i spróbuj ponownie.");
                }
                for (int attempt = 0; ; attempt++)
                {
                    try
                    {
                        Directory.Delete(dir, true);
                        break;
                    }
                    catch (Exception e)
                    {
                        if (!(e is IOException || e is UnauthorizedAccessException) || attempt >= 10) throw;
                        Thread.Sleep(500);
                    }
                }
                Info.RemoveOldLinks();
                if (File.Exists(Info.StartMenuLink)) File.Delete(Info.StartMenuLink);
                if (File.Exists(Info.DesktopLink)) File.Delete(Info.DesktopLink);
                Registry.LocalMachine.DeleteSubKeyTree(Info.UninstallKey, false);
            }
            catch (Exception e)
            {
                error = e.Message;
            }
            try { File.WriteAllText(Path.Combine(Path.GetTempPath(), "FishingSimUninstall.log"), error ?? "OK " + dir); }
            catch (Exception) { }
            if (!quiet)
            {
                if (error == null)
                    MessageBox.Show(Info.Name + " został odinstalowany.", Info.Name, MessageBoxButtons.OK, MessageBoxIcon.Information);
                else
                    MessageBox.Show("Nie udało się odinstalować: " + error, Info.Name, MessageBoxButtons.OK, MessageBoxIcon.Error);
            }
            return error == null ? 0 : 1;
        }
    }

    // the wizard: one page (folder, desktop shortcut, licence), then progress, then "Run the game"
    class SetupForm : Form
    {
        readonly TextBox _folder = new TextBox();
        readonly Button _browse = new Button();
        readonly CheckBox _desktop = new CheckBox();
        readonly CheckBox _accept = new CheckBox();
        readonly CheckBox _launch = new CheckBox();
        readonly Button _install = new Button();
        readonly Button _cancel = new Button();
        readonly ProgressBar _bar = new ProgressBar();
        readonly Label _status = new Label();
        readonly Label _parts = new Label();
        List<string> _found;
        bool _busy, _finished;

        public SetupForm()
        {
            Text = "Instalator - " + Info.Name + " " + Info.Version;
            Font = new Font("Segoe UI", 9.5f);
            FormBorderStyle = FormBorderStyle.FixedDialog;
            MaximizeBox = false;
            StartPosition = FormStartPosition.CenterScreen;
            AutoScaleMode = AutoScaleMode.Dpi;
            ClientSize = new Size(620, 420);
            try { Icon = Icon.ExtractAssociatedIcon(Assembly.GetExecutingAssembly().Location); }
            catch (Exception) { }

            Panel banner = new Panel();
            banner.Bounds = new Rectangle(0, 0, 620, 78);
            banner.BackColor = Color.FromArgb(24, 38, 40);
            Controls.Add(banner);
            Label title = new Label();
            title.Text = Info.Name;
            title.ForeColor = Color.FromArgb(232, 178, 74);
            title.Font = new Font("Segoe UI Semibold", 18f);
            title.Bounds = new Rectangle(20, 10, 560, 36);
            banner.Controls.Add(title);
            Label sub = new Label();
            sub.Text = "Symulator wędkarstwa - wersja " + Info.Version;
            sub.ForeColor = Color.FromArgb(205, 218, 220);
            sub.Bounds = new Rectangle(22, 48, 560, 22);
            banner.Controls.Add(sub);

            Add(new Label(), "Folder instalacji:", new Rectangle(20, 96, 580, 22));
            _folder.Bounds = new Rectangle(20, 120, 480, 26);
            _folder.Text = ExistingFolder() ?? Program.DefaultFolder();
            Controls.Add(_folder);
            _browse.Text = "Zmień...";
            _browse.Bounds = new Rectangle(508, 119, 92, 28);
            _browse.Click += delegate { Browse(); };
            Controls.Add(_browse);

            _parts.Bounds = new Rectangle(20, 154, 580, 40);
            Controls.Add(_parts);

            _desktop.Text = "Skrót na pulpicie";
            _desktop.Checked = true;
            _desktop.Bounds = new Rectangle(20, 198, 580, 24);
            Controls.Add(_desktop);
            _accept.Text = "Akceptuję licencję (gra jest własnością autora, wszelkie prawa zastrzeżone)";
            _accept.Bounds = new Rectangle(20, 224, 520, 24);
            _accept.CheckedChanged += delegate { Refresh(); };
            Controls.Add(_accept);
            LinkLabel licence = new LinkLabel();
            licence.Text = "Pokaż";
            licence.Bounds = new Rectangle(544, 226, 60, 22);
            licence.LinkClicked += delegate { ShowLicence(); };
            Controls.Add(licence);

            _bar.Bounds = new Rectangle(20, 290, 580, 22);
            _bar.Maximum = 1000;
            Controls.Add(_bar);
            _status.Bounds = new Rectangle(20, 316, 580, 40);
            _status.AutoEllipsis = true;
            Controls.Add(_status);

            _launch.Text = "Uruchom grę";
            _launch.Checked = true;
            _launch.Visible = false;
            _launch.Bounds = new Rectangle(20, 372, 200, 26);
            Controls.Add(_launch);
            _install.Text = "Zainstaluj";
            _install.Bounds = new Rectangle(404, 370, 100, 32);
            _install.Click += delegate { Install(); };
            Controls.Add(_install);
            AcceptButton = _install;
            _cancel.Text = "Anuluj";
            _cancel.Bounds = new Rectangle(510, 370, 90, 32);
            _cancel.Click += delegate { Close(); };
            Controls.Add(_cancel);

            _found = Installer.FindParts();
            if (_found.Count == Installer.PartCount)
            {
                long size = 0;
                foreach (string p in _found) size += new FileInfo(p).Length;
                _parts.Text = "Znalezione pliki z danymi: " + _found.Count + " (" + (size >> 20) + " MB).";
            }
            else
            {
                _parts.ForeColor = Color.Firebrick;
                _parts.Text = "Brakuje plików z danymi. Pobierz z wydania setup.exe oraz wszystkie trzy pliki FishingSim-" + Info.Version
                              + "-Windows-czesc*.zip do jednego folderu i uruchom setup.exe ponownie.";
            }
            Refresh();
        }

        void Add(Label l, string text, Rectangle r)
        {
            l.Text = text;
            l.Bounds = r;
            Controls.Add(l);
        }

        static string ExistingFolder()
        {
            using (RegistryKey k = Registry.LocalMachine.OpenSubKey(Info.UninstallKey))
                return k == null ? null : k.GetValue("InstallLocation") as string;
        }

        new void Refresh()
        {
            _install.Enabled = !_busy && (_finished || (_accept.Checked && _found.Count == Installer.PartCount));
        }

        void Browse()
        {
            using (FolderBrowserDialog d = new FolderBrowserDialog())
            {
                d.Description = "Wybierz folder, w którym zostanie zainstalowana gra";
                if (d.ShowDialog(this) == DialogResult.OK)
                    _folder.Text = d.SelectedPath.EndsWith("FishingSim", StringComparison.OrdinalIgnoreCase)
                        ? d.SelectedPath : Path.Combine(d.SelectedPath, "FishingSim");
            }
        }

        void ShowLicence()
        {
            string text = "Copyright (c) 2026 " + Info.Publisher + ". Wszelkie prawa zastrzeżone.";
            string file = Path.Combine(Installer.Here, "LICENSE.txt");
            if (File.Exists(file)) text = File.ReadAllText(file);
            MessageBox.Show(this, text, "Licencja", MessageBoxButtons.OK, MessageBoxIcon.Information);
        }

        void Install()
        {
            if (_finished)
            {
                if (_launch.Checked)
                {
                    ProcessStartInfo psi = new ProcessStartInfo(Path.Combine(_folder.Text, Info.Exe));
                    psi.WorkingDirectory = _folder.Text;
                    Process.Start(psi);
                }
                Close();
                return;
            }
            _busy = true;
            Refresh();
            _folder.Enabled = _browse.Enabled = _desktop.Enabled = _accept.Enabled = false;
            _cancel.Enabled = false;
            string dir = _folder.Text;
            bool desktop = _desktop.Checked;
            DateTime last = DateTime.MinValue;
            Thread worker = new Thread(delegate ()
            {
                string error = null;
                try
                {
                    Installer.Run(_found, dir, desktop, delegate (double share, string text)
                    {
                        if ((DateTime.UtcNow - last).TotalMilliseconds < 80 && share < 1) return;
                        last = DateTime.UtcNow;
                        BeginInvoke((MethodInvoker)delegate
                        {
                            _bar.Value = (int)Math.Max(0, Math.Min(1000, share * 1000));
                            _status.Text = text;
                        });
                    });
                }
                catch (Exception e)
                {
                    error = e.Message;
                }
                BeginInvoke((MethodInvoker)delegate { Finished(error); });
            });
            worker.IsBackground = true;
            worker.Start();
        }

        void Finished(string error)
        {
            _busy = false;
            _cancel.Enabled = true;
            if (error != null)
            {
                _status.ForeColor = Color.Firebrick;
                _status.Text = "Błąd: " + error;
                _folder.Enabled = _browse.Enabled = _desktop.Enabled = _accept.Enabled = true;
                Refresh();
                return;
            }
            _finished = true;
            _bar.Value = 1000;
            _status.Text = "Gotowe. " + Info.Name + " jest zainstalowany w " + _folder.Text + ".";
            _install.Text = "Zakończ";
            _cancel.Visible = false;
            _launch.Visible = true;
            Refresh();
        }

        protected override void OnFormClosing(FormClosingEventArgs e)
        {
            if (_busy) e.Cancel = true;   // half-unpacked game: let it finish
            base.OnFormClosing(e);
        }
    }
}
