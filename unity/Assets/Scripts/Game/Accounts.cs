using System;
using System.Collections.Generic;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using UnityEngine;

namespace FishingSim.Game
{
    /// <summary>
    /// Local player accounts (Godot: Accounts/UserStore, now with registration): each account has its own saved profile
    /// (accounts/&lt;name&gt;/profile.json under the game's data folder). Passwords are never stored, only a random salt and
    /// an iterated SHA-256 of salt and password; a login is checked in constant time against that hash.
    /// </summary>
    public static class Accounts
    {
        public const int Iterations = 5000;

        private sealed class Record
        {
            public string Salt = "", Hash = "", Created = "";
        }

        private sealed class Store
        {
            public Dictionary<string, Record> Users = new();
            public string Last = "";
        }

        public static string Root => Path.Combine(Application.persistentDataPath, "accounts");
        private static string FilePath => Path.Combine(Root, "users.json");

        /// <summary>The account last logged in (to fill the name on the login screen).</summary>
        public static string LastUser => LoadForDisplay().Last;

        public static int Count => LoadForDisplay().Users.Count;

        /// <summary>Where the account's progress is saved.</summary>
        public static string ProfilePath(string user) => Path.Combine(Root, Key(user), "profile.json");

        private static string Key(string user) => user.Trim().ToLowerInvariant();

        private static Store Load() => SaveFile.Read<Store>(FilePath) ?? new Store();

        private static Store LoadForDisplay()
        {
            try
            {
                return Load();
            }
            catch (Exception e)
            {
                Debug.LogWarning($"Accounts file unreadable: {e.Message}");
            }
            return new Store();
        }

        private static string? Save(Store s)
        {
            try { SaveFile.Write(FilePath, s); return null; }
            catch (Exception e)
            {
                Debug.LogError($"Accounts save failed: {e.Message}");
                return "Nie udało się zapisać danych konta.";
            }
        }

        private static string Hex(byte[] b)
        {
            var sb = new StringBuilder(b.Length * 2);
            foreach (byte x in b)
                sb.Append(x.ToString("x2"));
            return sb.ToString();
        }

        private static string Hash(string salt, string password)
        {
            using var sha = SHA256.Create();
            string h = salt + ":" + password;
            for (int i = 0; i < Iterations; i++)
                h = Hex(sha.ComputeHash(Encoding.UTF8.GetBytes(salt + h)));
            return h;
        }

        private static bool SameText(string a, string b)
        {
            if (a.Length != b.Length)
                return false;
            int diff = 0;
            for (int i = 0; i < a.Length; i++)
                diff |= a[i] ^ b[i];
            return diff == 0;
        }

        /// <summary>
        /// The one local profile the game plays now (the user: no accounts to make, the game goes to Steam later and its
        /// account will name the profile): the last account played if it has progress, else any account with progress
        /// (older builds had several), else "gracz".
        /// </summary>
        public static string LocalUser()
        {
            var s = LoadForDisplay();
            if (s.Last.Length > 0 && File.Exists(ProfilePath(s.Last)))
                return s.Last;
            foreach (var name in s.Users.Keys)
                if (File.Exists(ProfilePath(name)))
                    return name;
            return "gracz";
        }

        /// <summary>Remembers the local profile as the last one played (no password: the computer's own user is the account).</summary>
        public static void Touch(string user)
        {
            try
            {
                var s = Load();
                s.Last = user.Trim();
                if (!s.Users.ContainsKey(Key(user)))
                    s.Users[Key(user)] = new Record { Created = DateTime.UtcNow.ToString("o") };
                Save(s);
            }
            catch (Exception e)
            {
                Debug.LogWarning($"Accounts: {e.Message}");
            }
        }

        /// <summary>Why a name cannot be an account's (null = it can).</summary>
        public static string? NameProblem(string name)
        {
            name = name.Trim();
            if (name.Length < 3 || name.Length > 20)
                return "Nazwa konta: od 3 do 20 znaków.";
            foreach (char c in name)
                if (!(char.IsLetterOrDigit(c) || c == '_' || c == '-' || c == '.'))
                    return "Nazwa konta: litery, cyfry, kropka, myślnik i podkreślenie.";
            return null;
        }

        /// <summary>Creates an account; null on success, else what is wrong.</summary>
        public static string? Register(string name, string password, string repeat)
        {
            if (NameProblem(name) is { } bad)
                return bad;
            if (password.Length < 4)
                return "Hasło: co najmniej 4 znaki.";
            if (password != repeat)
                return "Hasła się różnią.";
            Store s;
            try { s = Load(); }
            catch (InvalidDataException e)
            {
                Debug.LogError(e.Message);
                return "Nie udało się odczytać danych kont.";
            }
            if (s.Users.ContainsKey(Key(name)))
                return "Takie konto już istnieje.";
            var salt = new byte[16];
            using (var rng = RandomNumberGenerator.Create())
                rng.GetBytes(salt);
            string saltHex = Hex(salt);
            s.Users[Key(name)] = new Record { Salt = saltHex, Hash = Hash(saltHex, password), Created = DateTime.UtcNow.ToString("o") };
            s.Last = name.Trim();
            return Save(s);
        }

        /// <summary>Checks a login; null on success, else what is wrong.</summary>
        public static string? Login(string name, string password)
        {
            Store s;
            try { s = Load(); }
            catch (InvalidDataException e)
            {
                Debug.LogError(e.Message);
                return "Nie udało się odczytać danych kont.";
            }
            if (!s.Users.TryGetValue(Key(name), out var rec))
                return "Nie ma takiego konta.";
            if (!SameText(rec.Hash, Hash(rec.Salt, password)))
                return "Złe hasło.";
            s.Last = name.Trim();
            return Save(s);
        }
    }
}
