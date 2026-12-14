#nullable enable
using System;
using System.Runtime.InteropServices;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// The graphics card's memory as Windows sees it for this process (DXGI: IDXGIAdapter3.QueryVideoMemoryInfo): the
    /// dedicated memory in use and the budget the system gives the game on the card ("local"), and what has spilled
    /// over the PCIe bus into the PC's RAM ("non-local"). Past the budget Windows moves resources out to RAM and the
    /// frame rate falls hard: the smoke's performance part logs it (Smoke.Perf). Windows only; elsewhere Query is false.
    /// </summary>
    public static class VideoMemory
    {
        [StructLayout(LayoutKind.Sequential)]
        public struct Info
        {
            public ulong Budget, CurrentUsage, AvailableForReservation, CurrentReservation;
        }

        [DllImport("dxgi.dll")]
        private static extern int CreateDXGIFactory1(ref Guid riid, out IntPtr factory);

        [UnmanagedFunctionPointer(CallingConvention.StdCall)]
        private delegate int QueryInterfaceFn(IntPtr self, ref Guid riid, out IntPtr obj);

        [UnmanagedFunctionPointer(CallingConvention.StdCall)]
        private delegate uint ReleaseFn(IntPtr self);

        [UnmanagedFunctionPointer(CallingConvention.StdCall)]
        private delegate int EnumAdapters1Fn(IntPtr self, uint index, out IntPtr adapter);

        [UnmanagedFunctionPointer(CallingConvention.StdCall)]
        private delegate int GetDesc1Fn(IntPtr self, IntPtr desc);

        [UnmanagedFunctionPointer(CallingConvention.StdCall)]
        private delegate int QueryVideoMemoryInfoFn(IntPtr self, uint node, int group, out Info info);

        private static bool _tried;
        private static IntPtr _adapter;
        private static QueryVideoMemoryInfoFn? _query;

        /// <summary>The adapter's name (the one with the most dedicated memory).</summary>
        public static string Adapter { get; private set; } = "";

        private static T Fn<T>(IntPtr obj, int slot) where T : Delegate
        {
            var table = Marshal.ReadIntPtr(obj);
            return Marshal.GetDelegateForFunctionPointer<T>(Marshal.ReadIntPtr(table, slot * IntPtr.Size));
        }

        private static void Release(IntPtr obj)
        {
            if (obj != IntPtr.Zero)
                Fn<ReleaseFn>(obj, 2)(obj);
        }

        private static void Init()
        {
            _tried = true;
            if (Application.platform != RuntimePlatform.WindowsPlayer && Application.platform != RuntimePlatform.WindowsEditor)
                return;
            IntPtr factory = IntPtr.Zero, best = IntPtr.Zero, desc = IntPtr.Zero;
            try
            {
                var factoryId = new Guid("770aae78-f26f-4dba-a829-253c83d1b387");   // IDXGIFactory1
                if (CreateDXGIFactory1(ref factoryId, out factory) < 0)
                    return;
                var enumerate = Fn<EnumAdapters1Fn>(factory, 12);
                desc = Marshal.AllocHGlobal(512);
                long bestMemory = -1;
                for (uint i = 0; i < 16 && enumerate(factory, i, out var adapter) >= 0; i++)
                {
                    long memory = 0;
                    string name = "";
                    // DXGI_ADAPTER_DESC1: WCHAR Description[128], 4 UINTs, then SIZE_T DedicatedVideoMemory (offset 272)
                    if (Fn<GetDesc1Fn>(adapter, 10)(adapter, desc) >= 0)
                    {
                        memory = Marshal.ReadInt64(desc, 272);
                        name = Marshal.PtrToStringUni(desc) ?? "";
                    }
                    if (memory > bestMemory)
                    {
                        Release(best);
                        best = adapter;
                        bestMemory = memory;
                        Adapter = name;
                    }
                    else
                        Release(adapter);
                }
                var adapter3Id = new Guid("645967a4-1392-4310-a798-8053ce3e93fd");   // IDXGIAdapter3
                if (best != IntPtr.Zero && Fn<QueryInterfaceFn>(best, 0)(best, ref adapter3Id, out var adapter3) >= 0)
                {
                    _adapter = adapter3;
                    _query = Fn<QueryVideoMemoryInfoFn>(adapter3, 14);
                }
            }
            catch (Exception e)
            {
                Debug.Log($"VRAM: DXGI not available ({e.GetType().Name}: {e.Message})");
                _query = null;
            }
            finally
            {
                if (desc != IntPtr.Zero)
                    Marshal.FreeHGlobal(desc);
                Release(best);
                Release(factory);
            }
        }

        /// <summary>The dedicated (local) and the spilled (non-local) memory of this process, in bytes.</summary>
        public static bool Query(out Info local, out Info nonLocal)
        {
            local = nonLocal = default;
            if (!_tried)
                Init();
            if (_query == null)
                return false;
            return _query(_adapter, 0, 0, out local) >= 0 && _query(_adapter, 0, 1, out nonLocal) >= 0;
        }

        /// <summary>"usage 8123 / budget 9300 MB, in RAM 120 MB" (or "?").</summary>
        public static string Describe()
        {
            if (!Query(out var local, out var nonLocal))
                return "VRAM ?";
            return $"VRAM {local.CurrentUsage / 1048576.0:0} / budget {local.Budget / 1048576.0:0} MB, spilled to RAM {nonLocal.CurrentUsage / 1048576.0:0} MB";
        }
    }
}
