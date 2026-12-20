using FishingSim.Core.Methods;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// The line clip on the spool, the cast's cancel and what the HUD's tackle icons read (version 0.23, the user:
    /// "ikonografiki reprezentujące grunt, klips na kołowrotku, ilość żyłki na szpuli, oraz stan sprzętu").
    /// </summary>
    public sealed partial class Fishing
    {
        // ------------------------------------------------------------------ the line clip
        // The clip on the spool's rim (Act.Clip, Q): with the end tackle in the water it holds the line at the line out
        // now; a later cast stops there, the end tackle dropping on the taut line (TickFlight -> ClipFlight), so the same
        // spot is cast to again. A fish that runs past it pulls the line out of the clip (the clip lets go, as real ones
        // do under load). Kept for the session, not saved (the clip is let go when the line is respooled or changed).

        /// <summary>The line sits in the spool's clip.</summary>
        public bool ClipOn { get; private set; }

        /// <summary>The line out the clip holds (m, from the rod's tip).</summary>
        public float ClipDistance { get; private set; }

        /// <summary>The last cast was stopped by the clip (the HUD and the smoke).</summary>
        public bool StoppedByClip { get; private set; }

        private string? _clipLine;

        private void TickClip(bool canAct)
        {
            // a changed or respooled line comes off the clip
            if (ClipOn && _clipLine != Profile.Line)
                ClipOn = false;
            if (canAct && Controls.Down(Act.Clip))
                ToggleClip();
            if (!ClipOn)
                return;
            if (State == RodState.Fight && Fight != null && Fight.LineOut > ClipDistance + 0.3f)
            {
                ClipOn = false;
                Cue?.Invoke(Core.Audio.OneShot.Click, 0.7f);
                Said?.Invoke("Ryba wyciągnęła żyłkę z klipsa.");
            }
            else if (State is RodState.Waiting or RodState.Nibble or RodState.Bite && _lineLength > ClipDistance && TipDistance() <= ClipDistance)
                _lineLength = ClipDistance;       // the landing's slack ends at the clip too
        }

        /// <summary>Q: the line into the clip at the line out now (end tackle in the water), or out of it.</summary>
        public void ToggleClip()
        {
            if (ClipOn)
            {
                ClipOn = false;
                Cue?.Invoke(Core.Audio.OneShot.Click, 0.5f);
                Said?.Invoke("Klips odpięty: rzut bez ogranicznika.");
                return;
            }
            if (State is RodState.Waiting or RodState.Nibble or RodState.Bite)
            {
                ClipOn = true;
                _clipLine = Profile.Line;
                ClipDistance = Mathf.Max(_lineLength, 3f);
                Cue?.Invoke(Core.Audio.OneShot.Click, 0.6f);
                Said?.Invoke($"Żyłka w klipsie: {ClipDistance:0.0} m. Następny rzut zatrzyma się tutaj.");
            }
            else if (State == RodState.Idle)
                Said?.Invoke($"Klips zapnij ({Controls.Key(Act.Clip)}) po rzucie, z zestawem w wodzie na odległości do powtarzania.");
        }

        /// <summary>In the flight: the line cannot leave the clipped spool, so the end tackle stops on a taut line and drops.</summary>
        private void ClipFlight()
        {
            if (!ClipOn || _lineLength <= ClipDistance)
                return;
            var tip = _tip.position;
            var d = _bobber.position - tip;
            float max = ClipDistance / 1.04f;
            if (d.magnitude > max)
            {
                var n = d.normalized;
                _bobber.position = tip + n * max;
                float outward = Vector3.Dot(_velocity, n);
                if (outward > 0f)
                    _velocity -= n * outward;
                if (!StoppedByClip)
                {
                    StoppedByClip = true;
                    Cue?.Invoke(Core.Audio.OneShot.Click, 0.8f);
                    Twitch(-0.35f);         // the line snapping tight on the clip kicks the tip
                }
            }
            _lineLength = ClipDistance;
        }

        /// <summary>The smoke: the line in the clip at <paramref name="metres"/> (null: out of it).</summary>
        internal void SmokeClip(float? metres)
        {
            ClipOn = metres != null;
            _clipLine = Profile.Line;
            ClipDistance = metres ?? 0f;
        }

        // ------------------------------------------------------------------ the cast's cancel
        /// <summary>RMB while the cast charges: no cast, the rod back in the hold (the bail shuts with the Idle state).</summary>
        private void CancelCast()
        {
            CastPower = 0f;
            Set(RodState.Idle);
            CastCancelled++;
            Cue?.Invoke(Core.Audio.OneShot.Click, 0.4f);
            Said?.Invoke("Rzut anulowany.");
        }

        /// <summary>How many casts were cancelled (the smoke).</summary>
        internal int CastCancelled { get; private set; }

        // ------------------------------------------------------------------ what the HUD's icons read
        /// <summary>The end tackle lies in the water (cast and not yet in the fight).</summary>
        public bool TackleInWater => State is RodState.Waiting or RodState.Nibble or RodState.Bite;

        /// <summary>
        /// The bait on the bottom: the float rig's hook resting on the bed (the float's depth set deeper than the water),
        /// the feeder (always, once it lands), a lure drawn along the bottom or snagged on it.
        /// </summary>
        public bool TackleOnBottom => TackleInWater && Method switch
        {
            FishingMethod.Float => _floatRig.OnBottom,
            FishingMethod.Bottom => true,
            _ => Snagged || _bobber.position.y <= -DepthHere + 0.06f,
        };

        /// <summary>The bait's height over the bottom where the end tackle is (m; 0 on the bottom).</summary>
        public float BaitOverBottom => !TackleInWater || TackleOnBottom ? 0f : Method switch
        {
            FishingMethod.Float => Mathf.Max(DepthHere - FloatDepth, 0f),
            FishingMethod.Bottom => 0f,
            _ => Mathf.Max(_bobber.position.y + DepthHere, 0f),
        };

        /// <summary>The water's depth at the end tackle (m), as the rod last read it.</summary>
        public float DepthAtTackle => DepthHere;

        /// <summary>The spool's full load of this line (m) and what is left on it now (<see cref="SpoolLeft"/>).</summary>
        public float SpoolCapacity => SpoolCapacityNow;

        /// <summary>The line's condition, 1 new .. 0 worn out: its wear (LineWear, 0.6 = worn out) or its twist
        /// (LineTwist: "mocno skręcona" at 2.5 loops' worth), whichever is worse.</summary>
        public float LineHealth => Mathf.Clamp01(1f - Mathf.Max(Profile.WearOf(Profile.Line) / LineWear.Max,
            Profile.TwistOf(Profile.Line) / (LineTwist.Loops * 2.5f)));

        /// <summary>The hook's condition, 1 sharp and straight .. 0: dullness (HookWear, 0.6 = blunt) or the fights' bend
        /// (HookQuality, 1 = worn out), whichever is worse.</summary>
        public float HookHealth => SpinRod ? 1f : Mathf.Clamp01(1f - Mathf.Max(Profile.DullOf(Profile.Hook) / HookWear.Max,
            Profile.BentOf(Profile.Hook) / HookQuality.WornOut));

        /// <summary>The rod has no wear in the game: what it carries now against its strength (1 unloaded .. 0 at breaking).</summary>
        public float RodHealth => Mathf.Clamp01(1f - LoadKg / Mathf.Max(RodLimit, 0.05f));

        /// <summary>The reel has no wear in the game: the pull on it now against its drag's maximum (1 unloaded .. 0 at the
        /// drag's limit).</summary>
        public float ReelHealth => Mathf.Clamp01(1f - (State == RodState.Fight && Fight != null ? Fight.Tension : 0f)
                                                 / Mathf.Max(Reel?.DragMax ?? 3f, 0.05f));
    }
}
