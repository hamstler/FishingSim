using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Threading;
using Unity.Collections;
using UnityEngine;
using UnityEngine.Experimental.Rendering;
using UnityEngine.Rendering;
using Debug = UnityEngine.Debug;

namespace FishingSim.Game.Marketing
{
    /// <summary>
    /// Records one take: the director's camera renders into a <see cref="RenderTexture"/> of the video's size, every
    /// frame is read back asynchronously and written by a worker thread (piped raw into ffmpeg, or as JPEG files), and
    /// the game's audio mix is captured with <see cref="AudioRenderer"/> into a WAV of exactly the take's length.
    /// The game runs on Time.captureFramerate meanwhile, so the footage is smooth at any rendering cost.
    /// </summary>
    internal sealed class FrameRecorder : IDisposable
    {
        public RenderTexture Target { get; }
        public int Frames => _requested;
        public int Written => _written;

        private readonly int _w, _h, _fps, _jpegQuality;
        private readonly string _dir;
        private readonly Process? _ffmpeg;
        private readonly Stream? _pipe;
        private readonly BlockingCollection<(int Index, byte[] Data)> _queue = new(boundedCapacity: 8);
        private readonly Thread _writer;
        private readonly BinaryWriter? _wav;
        private long _wavSamples;
        private int _requested, _written, _inFlight;
        private volatile string? _error;
        private readonly int _channels;
        private readonly bool _audio;
        private bool _audioOn;
        private readonly System.Text.StringBuilder _ffmpegLog = new();

        public FrameRecorder(int width, int height, int fps, string dir, string? ffmpeg, int jpegQuality, bool audio)
        {
            _w = width;
            _h = height;
            _fps = fps;
            _dir = dir;
            _jpegQuality = jpegQuality;
            Directory.CreateDirectory(dir);
            // sRGB 8-bit: HDRP writes the final, tone-mapped picture into it as it would to the screen
            Target = new RenderTexture(width, height, 24, RenderTextureFormat.ARGB32) { name = "MarketingTake" };
            Target.Create();
            if (!string.IsNullOrEmpty(ffmpeg) && File.Exists(ffmpeg))
            {
                var info = new ProcessStartInfo(ffmpeg!)
                {
                    // the read-back rows run bottom to top: vflip; near-lossless H.264 as the take's master
                    Arguments = $"-hide_banner -loglevel error -y -f rawvideo -pix_fmt rgba -s {width}x{height} -r {fps} -i - " +
                                $"-vf vflip -c:v libx264 -preset slow -crf 10 -pix_fmt yuv420p -g {fps} \"{Path.Combine(dir, "video.mp4")}\"",
                    UseShellExecute = false,
                    RedirectStandardInput = true,
                    RedirectStandardError = true,
                    CreateNoWindow = true,
                };
                _ffmpeg = Process.Start(info);
                if (_ffmpeg != null)
                {
                    // ffmpeg's own complaints go to the take's ffmpeg.log (a closed pipe alone says nothing)
                    _ffmpeg.ErrorDataReceived += (_, e) => { if (e.Data != null) lock (_ffmpegLog) _ffmpegLog.AppendLine(e.Data); };
                    _ffmpeg.BeginErrorReadLine();
                }
                _pipe = _ffmpeg?.StandardInput.BaseStream;
            }
            else
                Directory.CreateDirectory(Path.Combine(dir, "frames"));
            _writer = new Thread(Write) { IsBackground = true, Name = "MarketingWriter" };
            _writer.Start();
            _channels = AudioSettings.speakerMode switch
            {
                AudioSpeakerMode.Mono => 1, AudioSpeakerMode.Quad => 4, AudioSpeakerMode.Surround => 5,
                AudioSpeakerMode.Mode5point1 => 6, AudioSpeakerMode.Mode7point1 => 8, _ => 2,
            };
            _audio = audio;
            if (audio)
            {
                _wav = new BinaryWriter(File.Create(Path.Combine(dir, "audio.wav")));
                WriteWavHeader(_wav, 0, AudioSettings.outputSampleRate, _channels);
            }
        }

        /// <summary>Starts the audio capture: call once Time.captureFramerate is set, right before the first captured
        /// frame (AudioRenderer counts its samples per capture frame from here).</summary>
        public void StartAudio()
        {
            if (!_audio || _audioOn)
                return;
            _audioOn = AudioRenderer.Start();
            if (!_audioOn)
                Debug.LogWarning("MARKETING AudioRenderer.Start refused: the take has no game audio");
            else
                Debug.Log($"MARKETING audio capture on: {AudioSettings.outputSampleRate} Hz, {_channels} ch, {AudioSettings.speakerMode}");
        }

        /// <summary>Called at the end of each recorded frame: the picture to the writer, the frame's audio to the WAV.</summary>
        public void Capture()
        {
            if (_error != null)
                return;
            // never more than a few frames in flight: the writer sets the pace (the game waits rather than piling up)
            if (_inFlight > 3)
                AsyncGPUReadback.WaitAllRequests();
            int index = _requested++;
            Interlocked.Increment(ref _inFlight);
            AsyncGPUReadback.Request(Target, 0, TextureFormat.RGBA32, request =>
            {
                Interlocked.Decrement(ref _inFlight);
                if (request.hasError)
                {
                    _error = $"read-back failed at frame {index}";
                    return;
                }
                var data = request.GetData<byte>().ToArray();
                _queue.Add((index, data));
            });
            if (_wav != null && _audioOn)
            {
                // Render must run every frame, also when the count is 0 (Unity drops the audio of a skipped frame)
                int samples = AudioRenderer.GetSampleCountForCaptureFrame();
                var buffer = new NativeArray<float>(samples * _channels, Allocator.Temp);
                AudioRenderer.Render(buffer);
                foreach (float s in buffer)
                    _wav.Write((short)Mathf.Clamp(Mathf.RoundToInt(s * 32767f), -32768, 32767));
                _wavSamples += samples;
                buffer.Dispose();
            }
        }

        private void Write()
        {
            var waiting = new SortedDictionary<int, byte[]>();
            int next = 0;
            foreach (var (index, data) in _queue.GetConsumingEnumerable())
            {
                try
                {
                    if (_pipe != null)
                    {
                        // the pipe needs the frames in order: hold early arrivals back
                        waiting[index] = data;
                        while (waiting.TryGetValue(next, out var frame))
                        {
                            _pipe.Write(frame, 0, frame.Length);
                            waiting.Remove(next++);
                            Interlocked.Increment(ref _written);
                        }
                    }
                    else
                    {
                        var jpg = ImageConversion.EncodeArrayToJPG(data, GraphicsFormat.R8G8B8A8_SRGB, (uint)_w, (uint)_h, 0, _jpegQuality);
                        File.WriteAllBytes(Path.Combine(_dir, "frames", $"{index:D6}.jpg"), jpg);
                        Interlocked.Increment(ref _written);
                    }
                }
                catch (Exception e)
                {
                    _error = e.Message;
                }
            }
        }

        /// <summary>Waits for every frame to be written; returns an error or null.</summary>
        public string? Finish()
        {
            AsyncGPUReadback.WaitAllRequests();
            _queue.CompleteAdding();
            _writer.Join();
            if (_wav != null)
            {
                if (_audioOn)
                    AudioRenderer.Stop();
                _wav.Flush();
                _wav.Seek(0, SeekOrigin.Begin);
                WriteWavHeader(_wav, _wavSamples, AudioSettings.outputSampleRate, _channels);
                _wav.Dispose();
            }
            if (_pipe != null)
            {
                try { _pipe.Flush(); } catch (IOException) { }
                try { _pipe.Dispose(); } catch (IOException) { }
                _ffmpeg!.WaitForExit();
                string text;
                lock (_ffmpegLog) text = _ffmpegLog.ToString();
                if (text.Length > 0)
                    File.WriteAllText(Path.Combine(_dir, "ffmpeg.log"), text);
                if (_ffmpeg.ExitCode != 0)
                    _error = $"ffmpeg exit {_ffmpeg.ExitCode}: {text.Trim()} ({_error})";
                else if (_error != null && text.Length > 0)
                    _error += " | ffmpeg: " + text.Trim();
            }
            if (_wav != null)
                Debug.Log($"MARKETING audio {_wavSamples} samples for {_requested} frames");
            if (_written != _requested)
                _error ??= $"{_written} of {_requested} frames written";
            return _error;
        }

        public void Dispose()
        {
            Target.Release();
            UnityEngine.Object.Destroy(Target);
            _queue.Dispose();
        }

        private static void WriteWavHeader(BinaryWriter w, long frames, int rate, int channels)
        {
            long bytes = frames * channels * 2;
            w.Write(new[] { (byte)'R', (byte)'I', (byte)'F', (byte)'F' });
            w.Write((int)(36 + bytes));
            w.Write(new[] { (byte)'W', (byte)'A', (byte)'V', (byte)'E', (byte)'f', (byte)'m', (byte)'t', (byte)' ' });
            w.Write(16);
            w.Write((short)1);
            w.Write((short)channels);
            w.Write(rate);
            w.Write(rate * channels * 2);
            w.Write((short)(channels * 2));
            w.Write((short)16);
            w.Write(new[] { (byte)'d', (byte)'a', (byte)'t', (byte)'a' });
            w.Write((int)bytes);
        }
    }
}
