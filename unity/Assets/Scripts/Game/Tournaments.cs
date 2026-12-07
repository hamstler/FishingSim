using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using DataStore = FishingSim.Compat.DataStore;
using FishingSim.Core;
using FishingSim.Tournaments;
using UnityEngine;

namespace FishingSim.Game;

public sealed partial class GameRoot
{
    private IReadOnlyList<TournamentData>? _tournaments;
    private TournamentSession? _tournament;

    private IReadOnlyList<TournamentData> TournamentsForNoticeBoard()
    {
        if (_tournaments != null)
            return _tournaments;
        var folder = Path.Combine(DataStore.Root, "tournaments");
        _tournaments = Directory.Exists(folder)
            ? Directory.GetFiles(folder, "*.json").OrderBy(file => file, StringComparer.Ordinal)
                .Select(file => DataStore.Load<TournamentData>("tournaments/" + Path.GetFileName(file)))
                .OfType<TournamentData>().ToArray()
            : Array.Empty<TournamentData>();
        return _tournaments;
    }

    private string? TournamentEntryProblem(TournamentData data)
    {
        if (_tournament != null)
            return "Zawody już trwają.";
        if (_rod.State != RodState.Idle)
            return "Zwiń zestaw, by wystartować.";
        if (_world.Lake.Location.DisplayName != data.LocationName)
            return $"Udaj się na {data.LocationName}.";
        if (_profile.Level < data.RequiredLevel)
            return $"Wymagany poziom {data.RequiredLevel}.";
        if (_profile.Money < data.EntryFee)
            return $"Brakuje pieniędzy na wpisowe ({data.EntryFee} zł).";
        return null;
    }

    private void EnterTournament(TournamentData data)
    {
        if (TournamentEntryProblem(data) is { } problem)
        {
            Say(problem);
            return;
        }
        _tournament = new TournamentSession(data, Tackle.AllSpecies, _world.Lake.Location, new SystemRng());
        _profile.Spend(data.EntryFee);
        _profile.Save();
        ClosePanel();
        Say($"Start zawodów: {data.DisplayName}.");
    }

    private void TickTournament(float seconds)
    {
        if (_tournament is not { } session)
            return;
        session.Advance(seconds);
        if (session.Finished)
            SettleTournament(early: false);
    }

    /// <summary>
    /// Ends the running tournament and pays what its standings earn; early (the angler travels or logs out) it is
    /// judged on the catches so far, the bots' and the angler's alike, so the entry fee is never simply lost.
    /// </summary>
    private void SettleTournament(bool early)
    {
        if (_tournament is not { } session)
            return;
        var result = session.Result(session.Standings());
        _tournament = null;
        _profile.LastTournament = result;
        _profile.Earn(result.PrizeMoney);
        _profile.GainXp(result.PrizeXp);
        _profile.Save();
        Say($"{result.Name}{(early ? " (przerwane)" : "")}: miejsce {result.Rank}/{result.Entrants}, wynik {result.Score:0.00} kg.");
    }

    private static string TournamentTime(float remaining)
    {
        int seconds = Mathf.CeilToInt(remaining);
        return $"{seconds / 60:00}:{seconds % 60:00}";
    }

    private void DrawTournamentClock(float width)
    {
        if (_panel == Panel.None && _tournament is { } session)
            Shadowed(new Rect(width / 2f - S(98), S(23), S(196), S(25)),
                $"Zawody · {TournamentTime(session.Remaining)}", _text!);
    }

    private void DrawTournaments(float width, float height)
    {
        var r = Centre(width, height, S(820), S(650));
        GUI.Label(new Rect(r.x, r.y, r.width, S(48)), "ZAWODY WĘDKARSKIE", _title);
        float y = r.y + S(60);
        if (_tournament is { } session)
        {
            GUI.Label(new Rect(r.x, y, r.width, S(36)),
                $"{session.Data.DisplayName} · {TournamentTime(session.Remaining)}", _text!);
            foreach (var row in session.Standings())
            {
                y += S(32);
                GUI.Label(new Rect(r.x, y, r.width, S(29)),
                    $"{row.Rank}. {row.Name}     {row.Fish} szt.     {row.Score:0.00} kg", _text);
            }
        }
        else
        {
            foreach (var data in TournamentsForNoticeBoard())
            {
                GUI.Label(new Rect(r.x, y, r.width - S(170), S(28)), data.DisplayName, _text);
                GUI.Label(new Rect(r.x, y + S(27), r.width - S(170), S(25)),
                    $"{data.LocationName} · {data.DurationMinutes:0.#} min · {data.CountedFish} najcięższych ryb · {data.EntryFee} zł", _small);
                string? problem = TournamentEntryProblem(data);
                GUI.Label(new Rect(r.x, y + S(51), r.width - S(170), S(25)),
                    problem ?? $"Pierwsze miejsce: {data.PrizeMoneyFor(1)} zł i {data.PrizeXpFor(1)} XP.", _small);
                if (problem == null && GUI.Button(new Rect(r.xMax - S(155), y + S(14), S(155), S(40)), "Wystartuj", _accentButton))
                {
                    EnterTournament(data);
                    return;
                }
                y += S(87);
            }
            if (_profile.LastTournament is { } result)
            {
                GUI.Label(new Rect(r.x, y + S(12), r.width, S(30)),
                    $"Ostatni wynik · {result.Name} · miejsce {result.Rank}/{result.Entrants} · {result.Score:0.00} kg", _text);
                y += S(38);
            }
            GUI.Label(new Rect(r.x, y + S(12), r.width, S(40)),
                "Podróż lub wyjście z gry przerywa start. Wpisowe przepada.", _small);
        }

        if (GUI.Button(new Rect(r.x, r.yMax - S(48), r.width, S(42)), "Wróć do ogłoszeń", _button))
            OpenPanel(Panel.Notices);
    }
}
