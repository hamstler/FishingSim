#nullable enable
using System;
using System.Runtime.InteropServices;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// The smoke test runs at full speed whatever the screen and the window's focus: without vertical sync or a frame
    /// limit (with the monitor asleep at night, vertical sync held the loading screen at 4 fps: the map's models took
    /// 300-350 s to load instead of 42-47 s and the smoke ran out of its 240 s, while the smoke's measurements, which
    /// turn vertical sync off, stayed normal), running in the background, loading at high priority, and asking Windows
    /// not to throttle the process (EcoQoS, for a window not in front). Only for the smoke (FISHSIM_SMOKE=1): the game
    /// itself keeps its settings and Windows' normal behaviour. FISHSIM_SMOKE_THROTTLE=1 leaves the smoke as the game is
    /// (to compare).
    /// </summary>
    public static class BackgroundRun
    {
        [StructLayout(LayoutKind.Sequential)]
        private struct PowerThrottlingState
        {
            public uint Version, ControlMask, StateMask;
        }

        private const int ProcessPowerThrottling = 4;
        private const uint ThrottlingVersion = 1, ExecutionSpeed = 0x1, IgnoreTimerResolution = 0x4;

        [DllImport("kernel32.dll")]
        private static extern IntPtr GetCurrentProcess();

        [DllImport("kernel32.dll", SetLastError = true)]
        private static extern bool SetProcessInformation(IntPtr process, int infoClass, ref PowerThrottlingState info, uint size);

        /// <summary>The smoke without vertical sync or a frame limit (Settings.Apply).</summary>
        public static bool Free => Smoke.Enabled && Environment.GetEnvironmentVariable("FISHSIM_SMOKE_THROTTLE") != "1";

        public static void ForSmoke()
        {
            if (Free)
            {
                QualitySettings.vSyncCount = 0;
                Application.targetFrameRate = -1;
            }
            Application.runInBackground = true;
            Application.backgroundLoadingPriority = ThreadPriority.High;
            string throttling = "kept (FISHSIM_SMOKE_THROTTLE=1)";
            if (Environment.GetEnvironmentVariable("FISHSIM_SMOKE_THROTTLE") != "1")
            {
                throttling = "not available";
                if (Application.platform == RuntimePlatform.WindowsPlayer || Application.platform == RuntimePlatform.WindowsEditor)
                {
                    try
                    {
                        // the process asks Windows never to slow it down: control both bits, state 0 = off
                        var state = new PowerThrottlingState
                        {
                            Version = ThrottlingVersion,
                            ControlMask = ExecutionSpeed | IgnoreTimerResolution,
                            StateMask = 0,
                        };
                        throttling = SetProcessInformation(GetCurrentProcess(), ProcessPowerThrottling, ref state,
                            (uint)Marshal.SizeOf<PowerThrottlingState>())
                            ? "off"
                            : $"not changed (error {Marshal.GetLastWin32Error()})";
                    }
                    catch (Exception e)
                    {
                        throttling = $"not changed ({e.Message})";
                    }
                }
            }
            Debug.Log($"SMOKE background: vsync {QualitySettings.vSyncCount}, fps limit {Application.targetFrameRate}, run in background {Application.runInBackground}, loading priority {Application.backgroundLoadingPriority}, " +
                      $"Windows power throttling {throttling}, focused {Application.isFocused}");
        }
    }
}
