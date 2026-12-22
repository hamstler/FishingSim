using UnityEngine;

namespace FishingSim.Game
{
    public sealed partial class Fishing
    {
        // Only the player's rod reads input. Pool three world-space rigs and tick their
        // normal waiting simulation from here so the fourth line can never be cast.
        private Fishing?[]? _rests;
        private bool _parked, _occupied, _handsEmpty;

        internal bool HandsEmpty => _handsEmpty;
        internal event System.Action<int>? SlotRequested;
        internal bool OnRest(string id)
        {
            if (_rests != null)
                foreach (var r in _rests)
                    if (r is { _occupied:true } && (id == r.Profile.Rod || id == r.Profile.Reel ||
                        id == r.Profile.Leader || id == r.Profile.Line || id == r.Hook?.ItemId || id == r.Profile.Bait)) return true;
            return false;
        }
        // Owned is a set: one reel ID represents a single physical reel.
        // Presets may share it. A deployed rig exclusively reserves it until pickup.
        internal int ReelRest(string id)
        {
            if (_rests != null && !string.IsNullOrEmpty(id))
                for (int i = 0; i < _rests.Length; i++)
                    if (_rests[i] is { _occupied:true } r && r.Profile.Reel == id) return i;
            return -1;
        }

        internal int FindRest(string id)
        {
            if (_rests != null && id.Length != 0)
                for (int i = 0; i < _rests.Length; i++)
                    if (_rests[i] is { _occupied:true } r && r.Profile.Rod == id) return i;
            return -1;
        }
        internal bool FullRack => _rests?[0] is { _occupied:true } && _rests[1] is { _occupied:true } && _rests[2] is { _occupied:true };
        internal void HoldEquipped()
        {
            if (FindRest(Profile.Rod) >= 0 || ReelRest(Profile.Reel) >= 0 || FullRack) return;
            _handsEmpty = false;
            ShowRod(true);
            _mouseArmed = false;
        }
        internal int BeltIndex(string id)
        {
            for (int i = 0; i < 9; i++)
                if (Profile.Belt[i]?.Rod == id) return i;
            return -1;
        }
        internal void RememberRod()
        {
            if (_handsEmpty || Rod == null) return;
            int index = BeltIndex(Profile.Rod);
            if (index < 0) index = System.Array.IndexOf(Profile.Belt,null);
            if (index < 0) return;
            Profile.Belt[index] = new Profile.QuickGear { Rod = Profile.Rod, Reel = Profile.Reel,
                Mode = Profile.Mode, Leader = Profile.Leader, Line = Profile.Line, Hook = SpinRod ? "" : Profile.Hook, Bait = Profile.Bait };
        }
        private string PickKey(int i)
        {
            int k = BeltIndex(_rests![i]!.Profile.Rod);
            return Controls.Key(k < 0 ? Act.Rest : Act.Pick1+k);
        }
        internal string? RestStatus(int i) => _rests?[i] is { _occupied: true } r
            ? r.State switch
            {
                RodState.Bite => "BRANIE!",
                RodState.Nibble => "Skubie…",
                RodState.Idle => "Na podpórce",
                _ => r.SpinRod ? "Przynęta w wodzie" : "Czeka na branie"
            } : null;

        private Fishing CreateRest(int i)
        {
            var r = new GameObject($"Podpórka {i + 1}").AddComponent<Fishing>();
            r.enabled = false;
            r._parked = true;
            r.Player = Player;
            r.World = World;
            r.Day = Day;
            r.Profile = Profile.ForkForRod();
            r.InitializeRig();
            r._rodRoot.SetParent(r.transform, false);
            var along = new Vector3(0, .20f, 1).normalized;
            r.SetFraming(Vector3.up * .82f, Quaternion.LookRotation(Vector3.ProjectOnPlane(Vector3.up, along), along)
                * Quaternion.Inverse(r._frame.localRotation));
            var mesh = new MeshKit();
            var metal = Col.Lin(.32f,.35f,.34f);
            var rubber = Col.Lin(.11f,.15f,.12f);
            foreach (float z in new[] { -.18f, .54f })
            {
                Vector3 top = new(0, .80f + z * .2f, z);
                mesh.Tube(new Vector3(0,-.45f,z),top,.017f,.012f,10,metal,metal,true);
                mesh.Tube(top - Vector3.up * .15f,top - Vector3.up * .10f,.022f,.022f,10,rubber,rubber,true);
                for (int side = -1; side <= 1; side += 2)
                    mesh.Tube(top, top + new Vector3(.055f * side,.078f,0),.011f,.009f,10,rubber,rubber,true);
            }
            Part(r.transform, "Widełki", mesh.ToMesh("Podpórka"), Materials.Lit(.52f,.28f));
            return r;
        }

        private void CopyRigFrom(Fishing src)
        {
            if (_hanging) ClearHanging();
            Profile.Mode = src.Profile.Mode;
            Profile.Leader = src.Profile.Leader;
            Profile.Rod = src.Profile.Rod;
            Profile.Reel = src.Profile.Reel;
            Profile.Line = src.Profile.Line;
            Profile.Hook = src.Profile.Hook;
            Profile.Bait = src.Profile.Bait;
            DragSetting = src.DragSetting;
            FloatDepth = src.FloatDepth;
            ClipDistance = src.ClipDistance;
            ClipOn = src.ClipOn;
            _clipLine = src._clipLine;
            ApplyTackle();
            Set(src.State);
            _stateTime = !_parked && State == RodState.Bite ? 0f : src._stateTime;
            Species = src.Species;
            Weight = src.Weight;
            Lure = src.Lure;
            DepthHere = src.DepthHere;
            _origin = src._origin;
            _lineSlack = src._lineSlack;
            _baitFresh = src._baitFresh;
            _baitOn = src._baitOn;
            _seasonPace = src._seasonPace;
            _biteTimer = src._biteTimer;
            _nibbleLeft = src._nibbleLeft;
            _tilt = src._tilt;
            _dip = src._dip;
            _run = src._run;
            _crankAngle = src._crankAngle;
            _bailManual = src._bailManual;
            _bailOpen = src._bailOpen;
            _ropeLive = false;
            if (State != RodState.Idle)
            {
                _bobber.SetPositionAndRotation(src._bobber.position,src._bobber.rotation);
                _bobber.gameObject.SetActive(true);
                _line.gameObject.SetActive(true);
                _lineLength = Mathf.Max(src._lineLength, TipDistance());
            }
            src.Reset();
            src._floatRig.Hide();
            if (src._lure != null) src._lure.SetActive(false);
            src.Species = null;
        }

        internal bool ParkRod()
        {
            if (_handsEmpty || FindRest(Profile.Rod) >= 0 || ReelRest(Profile.Reel) >= 0 || State is not (RodState.Idle or RodState.Waiting or RodState.Nibble or RodState.Bite)
                || Snagged || Rod == null) return false;
            _rests ??= new Fishing?[3];
            int i = 0;
            while (i < 3 && _rests[i] is { _occupied: true }) i++;
            if (i == 3) return false;
            RememberRod();
            var r = _rests[i] ??= CreateRest(i);
            Vector3 forward = Flat(Player.Camera.transform.forward).normalized;
            Vector3 pos = Player.transform.position + forward * .84f + Vector3.Cross(Vector3.up,forward) * ((i-1)*1.12f);
            pos.y = Lake.OnPier(pos.x,pos.z) ? WorldView.PierDeck : World.Lake.HeightAt(pos.x,pos.z);
            if (World.Lake.TryBridgeDeck(pos.x,pos.z,out float deck)) pos.y = deck;
            r.transform.SetPositionAndRotation(pos, Quaternion.LookRotation(forward));
            r.gameObject.SetActive(true);
            r.ShowRod(true);
            r.CopyRigFrom(this);
            r.SmokeNoBites = SmokeNoBites;
            r._occupied = true;
            _handsEmpty = true;
            ShowRod(false);
            Said?.Invoke($"Podpórka {i+1}  ·  {PickKey(i)} – podnieś wędkę");
            return true;
        }

        private void StowRest()
        {
            _occupied = false;
            Reset();
            ShowRod(false);
            _floatRig.Hide();
            if (_lure != null) _lure.SetActive(false);
            gameObject.SetActive(false);
        }

        internal bool TakeRod(int i)
        {
            if (_rests?[i] is not { _occupied:true } r) return false;
            if (State != RodState.Idle && !ParkRod()) return false;
            _handsEmpty = false;
            ShowRod(true);
            CopyRigFrom(r);
            r.StowRest();
            _mouseArmed = false;
            Said?.Invoke($"Wędka {i+1} w ręku");
            return true;
        }

        internal void ClearRests()
        {
            if (_rests == null) return;
            foreach (var r in _rests)
                if (r != null) r.StowRest();
            _handsEmpty = false;
        }

        private bool UpdateRests(float dt)
        {
            int best = -1;
            if (_rests != null)
                for (int i = 0; i < 3; i++)
                {
                    if (_rests[i] is not { _occupied:true } r) continue;
                    r.Profile.Clock = Profile.Clock;
                    r.RefreshModels();
                    if (!Blocked && r.State != RodState.Idle)
                    {
                        var before = r.State;
                        r._stateTime += dt;
                        r.TickConditions(dt);
                        r.TickWaiting(dt,false,false);
                        if (before != RodState.Bite && r.State == RodState.Bite)
                            Said?.Invoke($"Branie! {PickKey(i)} – podnieś wędkę");
                    }
                    r.UpdateVisuals(dt);
                    if (best < 0 || r.State >= _rests[best]!.State) best = i;
                }
            if (Blocked || Cursor.lockState != CursorLockMode.Locked) return false;
            for (int i = 0; i < 9; i++)
                if (Controls.Down(Act.Pick1+i))
                {
                    SlotRequested?.Invoke(i);
                    return true;
                }
            if (!Controls.Down(Act.Rest)) return false;
            if (best >= 0 && _handsEmpty) return TakeRod(best);
            if (!ParkRod()) Said?.Invoke("Zakończ rzut, zaczep lub hol przed odłożeniem wędki.");
            return true;
        }
    }
}
