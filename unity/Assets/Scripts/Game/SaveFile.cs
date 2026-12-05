using System;
using System.IO;
using System.Text;
using Newtonsoft.Json;

namespace FishingSim.Game;

internal static class SaveFile
{
    public static bool Exists(string path) =>
        File.Exists(path) || File.Exists(path + ".bak") || File.Exists(path + ".tmp");

    public static T? Read<T>(string path) where T : class
    {
        Exception? error = null;
        // The last suffix also recovers a save interrupted by the old delete-then-move writer.
        foreach (var candidate in new[] { path, path + ".bak", path + ".tmp" })
        {
            try
            {
                return JsonConvert.DeserializeObject<T>(File.ReadAllText(candidate))
                    ?? throw new InvalidDataException("Empty save file.");
            }
            catch (FileNotFoundException) { }
            catch (DirectoryNotFoundException) { }
            catch (Exception e) when (e is IOException or UnauthorizedAccessException or JsonException)
            {
                error = e;
            }
        }
        if (error != null)
            throw new InvalidDataException("No readable save file or backup.", error);
        return null;
    }

    public static void Write<T>(string path, T value) where T : class
    {
        Directory.CreateDirectory(Path.GetDirectoryName(path)!);
        var bytes = Encoding.UTF8.GetBytes(JsonConvert.SerializeObject(value, Formatting.Indented));
        string tmp = path + "." + Guid.NewGuid().ToString("N") + ".tmp";
        try
        {
            using (var stream = new FileStream(tmp, FileMode.CreateNew, FileAccess.Write, FileShare.None))
            {
                stream.Write(bytes, 0, bytes.Length);
                stream.Flush(true);
            }
            if (File.Exists(path))
            {
                // Preserve the last good backup when the primary file was recovered on load.
                string? backup = path + ".bak";
                try
                {
                    if (JsonConvert.DeserializeObject<T>(File.ReadAllText(path)) == null)
                        backup = null;
                }
                catch (JsonException)
                {
                    backup = null;
                }
                File.Replace(tmp, path, backup);
            }
            else
                File.Move(tmp, path);
        }
        finally
        {
            try { File.Delete(tmp); } catch (IOException) { } catch (UnauthorizedAccessException) { }
        }
    }
}
