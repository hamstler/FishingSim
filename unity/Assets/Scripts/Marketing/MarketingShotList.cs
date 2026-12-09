using System;

namespace FishingSim.Game.Marketing
{
    /// <summary>
    /// One video's recording plan, written by tools/marketing (factory.py) and read by <see cref="VideoDirector"/>
    /// (FISHSIM_MARKETING=path to this JSON). Plain fields: JsonUtility reads them.
    /// </summary>
    [Serializable]
    public sealed class MarketingShotList
    {
        public string video = "";
        /// <summary>Folder for the shots' frames, audio and logs (RawFootage/&lt;video&gt;).</summary>
        public string output = "";
        public int width = 1080, height = 1920, fps = 60;
        /// <summary>Graphics preset (Settings.QualityNames index: 5 = Fotorealistyczna) and view distance (2 = Daleki).</summary>
        public int quality = 5, view = 2;
        /// <summary>Optional ffmpeg.exe: frames are piped to it (one lossless-ish mp4 per shot); empty = JPEG frames.</summary>
        public string ffmpeg = "";
        public int jpegQuality = 96;
        public MarketingShot[] shots = Array.Empty<MarketingShot>();
    }

    /// <summary>
    /// One continuous camera take. The camera styles (<see cref="type"/>) and the gameplay actions (<see cref="action"/>)
    /// are the director's vocabulary; every number is a plain field so the Python side can write any shot.
    /// </summary>
    [Serializable]
    public sealed class MarketingShot
    {
        public string id = "";
        /// <summary>landscape, first_person, macro, orbit, underwater, tracking, dolly, timelapse, water_surface.</summary>
        public string type = "landscape";
        /// <summary>gameplay (the game's own systems and camera) or cinematic (free camera over the running game).</summary>
        public string kind = "cinematic";
        /// <summary>Seconds of finished footage.</summary>
        public float seconds = 4f;
        /// <summary>Seconds the action runs before the take (the fight under way, the float settled).</summary>
        public float preroll;
        /// <summary>Location id (jezioro, staw, zatoka, gory, starorzecze, jezioro_brzosz, wyrobisko, pojezierze, rozlewisko, zapora).</summary>
        public string map = "jezioro";
        public float hour = 12f;
        /// <summary>Clear, Cloudy, Rain.</summary>
        public string weather = "Clear";
        /// <summary>Graphics preset for this shot (-1 = the list's): before/after pairs record one shot twice.</summary>
        public int quality = -1;

        /// <summary>What the camera looks at: lake, reel, rod, tip, float, fish, held_fish, angler_view, boat, village, point.</summary>
        public string subject = "lake";
        /// <summary>none, idle_float, cast, bite_fight, fight, land, reel_in, row, lightning.</summary>
        public string action = "none";
        public string species = "Szczupak";
        public float weight = 2.5f;
        /// <summary>Line id for the take (Profile.Line), "" = the profile's; reel_in uses a thick line so the spool's level moves a lot.</summary>
        public string line = "";
        /// <summary>Metres out for casts and the end tackle.</summary>
        public float castDistance = 14f;
        /// <summary>A real cast's power (0..1) for the cast action.</summary>
        public float castPower = 0.85f;
        /// <summary>Reeling speed for the take (Fishing.ReelSpeedSetting 0..1: 0.4 = 1.1 turns a second, 1 = 3), -1 = the player's.</summary>
        public float reelSpeed = -1f;

        /// <summary>Slow motion factor (2 = half speed: the game runs at 1/2 speed, every frame rendered).</summary>
        public float slowmo = 1f;
        /// <summary>Timelapse: game hours per second of footage (0 = real time).</summary>
        public float timelapse;

        public float fov = 50f, fovEnd = -1f;
        /// <summary>Camera distance from the subject at the start and the end (metres; 0 = the style's default).</summary>
        public float distance, distanceEnd = -1f;
        /// <summary>Camera direction round the subject (degrees; 0 = from the angler's side looking out, 180 = from beyond the subject looking back), start and end.</summary>
        public float yaw, yawEnd = float.NaN;
        /// <summary>Camera height over the subject (metres) at the start and the end.</summary>
        public float height = 0.5f, heightEnd = float.NaN;
        /// <summary>Depth of field (auto focus on the subject) and its strength (an f-number: lower = softer background).</summary>
        public bool dof;
        public float aperture = 2.8f;
        /// <summary>Point subject / landscape vantage (world metres; empty = chosen from the map).</summary>
        public float[] at = Array.Empty<float>();
        public float[] look = Array.Empty<float>();
        /// <summary>Angler stand: start (the map's start point), pier (the pier's end), boat.</summary>
        public string stand = "start";
        /// <summary>The angler's rod and arms hidden (views over the angler's place: the first-person body has no head).</summary>
        public bool hideAngler;
        public int seed = 1;
    }
}
