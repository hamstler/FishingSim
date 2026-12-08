using UnityEditor;
using UnityEngine;

namespace FishingSim.EditorTools
{
    /// <summary>
    /// Import settings for the game's recorded sounds (Assets/Resources/Sounds, built by tools/audio/build_sounds.py):
    /// the long ambience loops stay Vorbis-compressed in memory (decoded as they play: a minute of stereo would take
    /// ~10 MB decompressed, and RAM is tight), the short one-shots and the drag's ratchet grains are decompressed on
    /// load (instant, and Sound reads the grains' samples with GetData).
    /// </summary>
    public sealed class SoundImport : AssetPostprocessor
    {
        private void OnPreprocessAudio()
        {
            if (!assetPath.Replace('\\', '/').Contains("/Resources/Sounds/"))
                return;
            var importer = (AudioImporter)assetImporter;
            string name = System.IO.Path.GetFileNameWithoutExtension(assetPath);
            bool loop = name.StartsWith("amb_") || name.StartsWith("loop_");
            var settings = importer.defaultSampleSettings;
            settings.compressionFormat = AudioCompressionFormat.Vorbis;
            settings.quality = loop ? 0.55f : 0.7f;
            settings.loadType = loop ? AudioClipLoadType.CompressedInMemory : AudioClipLoadType.DecompressOnLoad;
            settings.sampleRateSetting = AudioSampleRateSetting.PreserveSampleRate;
            settings.preloadAudioData = true;
            importer.defaultSampleSettings = settings;
            importer.forceToMono = false;
            importer.loadInBackground = false;
        }
    }
}
