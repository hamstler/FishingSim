using System;
using System.Collections.Generic;
using System.Linq;
using FishingSim.Core.Methods;
using FishingSim.Data;
using UnityEngine;

namespace FishingSim.Game
{
    public sealed partial class GameRoot
    {
        private RodData? _assemblyRod;
        private RigMode _assemblyMode;
        private int _assemblyField;
        private readonly TackleItem?[] _parts = new TackleItem?[6];
        private readonly List<TackleItem> _options = new();
        private Vector2 _partScroll;
        private static readonly string[] Fields = { "Metoda", "Kołowrotek", "Żyłka", "Przypon", "Haczyk", "Przynęta" };
        private static readonly RigMode[] Modes = (RigMode[])Enum.GetValues(typeof(RigMode));
        private static string ModeName(RigMode mode) => mode switch
        {
            RigMode.Fixed => "Spławik stały",
            RigMode.Slider => "Spławik przelotowy",
            RigMode.Ledger => "Grunt z ciężarkiem",
            RigMode.Feeder => "Feeder z koszyczkiem",
            RigMode.Hair => "Zestaw włosowy",
            RigMode.Metal => "Klasyczny z błystką",
            RigMode.Wobbler => "Wobler",
            RigMode.Jig => "Jig z gumą",
            RigMode.DropShot => "Drop shot",
            RigMode.Fly => "Sztuczna mucha",
            _ => "Wybierz metodę"
        };

        private static string ModeNote(RigMode mode) => mode switch
        {
            RigMode.Fixed => "Lekki zestaw 4,5 g na płytkie łowiska.",
            RigMode.Slider => "Cięższy zestaw 8 g do łowienia na większym gruncie.",
            RigMode.Ledger => "Ciężarek 25 g bez dodatkowego zanęcania.",
            RigMode.Feeder => "Koszyczek 40 g podaje porcję zanęty przy rzucie.",
            RigMode.Hair => "Obciążenie 55 g. Kulka lub kukurydza na włosie.",
            RigMode.Metal => "Błystki obrotowe i wahadłowe z kotwicą.",
            RigMode.Wobbler => "Woblery z fabrycznym uzbrojeniem.",
            RigMode.Jig => "Miękkie przynęty prowadzone w opadzie.",
            RigMode.DropShot => "Guma na przyponie, do 35 cm nad dnem.",
            RigMode.Fly => "Lekka sztuczna mucha na zestawie spinningowym.",
            _ => ""
        };

        private Profile.QuickGear CurrentGear() => new()
        {
            Rod = _profile.Rod, Reel = _profile.Reel, Line = _profile.Line, Hook = _rod.HookItem?.ItemId ?? "",
            Bait = _profile.Bait, Mode = _profile.Mode, Leader = _profile.Leader
        };

        internal void BeginAssembly(RodData blank)
        {
            if (_rod.FindRest(blank.ItemId) >= 0 || !HasInventoryItem(blank) || _rod.State != RodState.Idle) return;
            _assemblyRod = blank;
            ChooseMethod(RigMode.None);
            ReleaseTacklePreview();
        }

        internal void ChooseMethod(RigMode mode)
        {
            if (_assemblyRod == null || mode != RigMode.None && !Method.Supports(_assemblyRod.Kind,mode)) return;
            Array.Clear(_parts,0,_parts.Length);
            _assemblyMode = mode;
            if (mode != RigMode.None && _profile.Assemblies.TryGetValue(_assemblyRod.ItemId,out var previous)
                && previous.Mode == mode)
            {
                _parts[1] = Tackle.Reel(previous.Reel);
                _parts[2] = Tackle.Line(previous.Line);
                _parts[3] = Tackle.Leaders.FirstOrDefault(l => l.ItemId == previous.Leader);
                _parts[4] = Tackle.Hook(previous.Hook);
                _parts[5] = Tackle.Bait(previous.Bait);
                for (int i=1;i<=5;i++)
                    if (_parts[i] is { } p && !AllowedPart(p)) _parts[i]=null;
            }
            SelectPart(mode == RigMode.None ? 0 : 1);
        }

        private bool AllowedPart(TackleItem item) => _assemblyRod != null && _assemblyMode != RigMode.None
            && (item.ItemId == "brak" || HasInventoryItem(item))
            && Method.Accepts(_assemblyRod.Kind,_assemblyMode,item);
        private bool Needs(int i) => i != 4 || _assemblyRod?.Kind != RodKind.Spinning;
        private bool Complete()
        {
            if (_assemblyRod == null || _assemblyMode == RigMode.None || !HasInventoryItem(_assemblyRod)) return false;
            for (int i=1;i<=5;i++) if (Needs(i) && (_parts[i] is not { } p || !AllowedPart(p))) return false;
            return true;
        }

        internal void SelectPart(int i)
        {
            _assemblyField = i;
            _partScroll = Vector2.zero;
            _options.Clear();
            IEnumerable<TackleItem> all = i switch
            {
                1 => Tackle.Reels, 2 => Tackle.Lines, 3 => Tackle.Leaders,
                4 => Tackle.Hooks, 5 => Tackle.Baits, _ => Array.Empty<TackleItem>()
            };
            foreach (var item in all) if (AllowedPart(item)) _options.Add(item);
        }

        internal bool PickPart(string id)
        {
            foreach (var item in _options)
                if (item.ItemId == id)
                {
                    _parts[_assemblyField] = item;
                    for (int i=1;i<=5;i++)
                        if (Needs(i) && _parts[i] == null) { SelectPart(i); break; }
                    return true;
                }
            return false;
        }

        internal bool SaveAssembly(bool hold)
        {
            if (!Complete() || _assemblyRod == null || _rod.FindRest(_assemblyRod.ItemId) >= 0 ||
                _rod.State != RodState.Idle || hold && _rod.FullRack) return false;
            var kit = new Profile.QuickGear { Rod=_assemblyRod.ItemId, Mode=_assemblyMode, Reel=_parts[1]!.ItemId,
                Line=_parts[2]!.ItemId, Leader=_parts[3]!.ItemId, Hook=_parts[4]?.ItemId ?? "", Bait=_parts[5]!.ItemId };
            if (hold && !ReelAvailable(kit.Reel)) return false;
            _profile.Assemblies[kit.Rod] = kit;
            int index = _rod.BeltIndex(kit.Rod);
            if (index >= 0) BindSlot(index,kit);
            _assemblyRod = null;
            if (hold)
            {
                WearKit(kit);
                ClosePanel();
            }
            else _profile.Save();
            Say(hold ? "Zestaw w ręku." : "Zestaw zapisany przy wędce.");
            return true;
        }

        private bool ReelAvailable(string id)
        {
            int rest = _rod.ReelRest(id);
            if (rest < 0) return true;
            Say($"Kołowrotek jest na podpórce {rest+1}. Wybierz inny lub podnieś wędkę.");
            return false;
        }

        private void WearKit(Profile.QuickGear kit)
        {
            if (!ReelAvailable(kit.Reel)) return;
            _rod.Reset();
            _profile.Rod=kit.Rod;
            _profile.Reel=kit.Reel;
            _profile.Line=kit.Line;
            _profile.Hook=kit.Hook;
            _profile.Bait=kit.Bait;
            _profile.Mode=kit.Mode;
            _profile.Leader=kit.Leader;
            _rod.ApplyTackle();
            _rod.HoldEquipped();
            _rod.RememberRod();
            FrameRod();
        }

        private void DrawAssembly(float w,float h,RodData blank)
        {
            GUI.DrawTexture(new Rect(0,0,w,h),_dim!);
            float width=Mathf.Min(w-S(80),S(1340)), height=Mathf.Min(h-S(80),S(850));
            float x=(w-width)/2, y=(h-height)/2, pad=S(26), left=width*.39f;
            GUI.Box(new Rect(x,y,width,height),GUIContent.none,_inventorySurface);
            GUI.Label(new Rect(x+pad,y+pad,width-S(230),S(52)),"Złóż zestaw",_title);
            GUI.Label(new Rect(x+pad,y+S(83),width-2*pad,S(48)),blank.DisplayName,_text);
            if (GUI.Button(new Rect(x+width-S(179),y+pad,S(153),S(44)),"Anuluj",_button))
            { _assemblyRod=null; return; }
            float top=y+S(146), foot=y+height-S(92), rx=x+left+pad, rw=width-left-2*pad;
            float row=Mathf.Min(S(88),(foot-top)/6f);
            for (int i=0;i<6;i++)
            {
                var rect=new Rect(x+pad,top+i*row,left-pad,row-S(6));
                GUI.enabled=i==0 || _assemblyMode!=RigMode.None && Needs(i);
                if (GUI.Button(rect,GUIContent.none,_assemblyField==i?_inventorySelected:_inventoryCard)) SelectPart(i);
                GUI.Label(new Rect(rect.x+S(14),rect.y+S(5),rect.width-S(28),S(24)),Fields[i],_small);
                string value=i==0 ? ModeName(_assemblyMode) : !Needs(i) ? "Uzbrojenie przynęty" : _parts[i]?.DisplayName ?? "Wybierz";
                GUI.Label(new Rect(rect.x+S(14),rect.y+S(29),rect.width-S(28),row-S(36)),Shorten(value,40),_text);
                GUI.enabled=true;
            }
            GUI.Label(new Rect(rx,top,rw,S(38)),_assemblyField==0 ? "Wybierz metodę" : Fields[_assemblyField]+"   ·   pasujące z ekwipunku",_text);
            var view=new Rect(rx,top+S(49),rw,foot-top-S(55));
            if (_assemblyField==0)
            {
                float dy=view.y;
                foreach (var mode in Modes)
                {
                    if (!Method.Supports(blank.Kind,mode)) continue;
                    float rh=Mathf.Min(S(91),view.height/5f);
                    var box=new Rect(rx,dy,rw,rh-S(6));
                    bool click=GUI.Button(box,GUIContent.none,mode==_assemblyMode?_inventorySelected:_inventoryCard);
                    GUI.Label(new Rect(rx+S(18),dy+S(9),rw-S(30),S(31)),ModeName(mode),_text);
                    GUI.Label(new Rect(rx+S(18),dy+S(42),rw-S(30),S(28)),ModeNote(mode),_small);
                    if (click) { ChooseMethod(mode); break; }
                    dy+=rh;
                }
            }
            else
            {
                if (_options.Count==0)
                    GUI.Label(view,"Brak pasujących elementów. Kup je w sklepie i wróć do montażu.",_text);
                float rh=S(78);
                _partScroll=GUI.BeginScrollView(view,_partScroll,new Rect(0,0,rw-S(26),rh*_options.Count));
                string? choice=null;
                for (int i=0;i<_options.Count;i++)
                {
                    var item=_options[i];
                    float dy=rh*i;
                    if (dy+rh<_partScroll.y || dy>_partScroll.y+view.height) continue;
                    var box=new Rect(0,dy,rw-S(28),rh-S(5));
                    if (GUI.Button(box,GUIContent.none,item==_parts[_assemblyField]?_inventorySelected:_inventoryCard)) choice=item.ItemId;
                    InventoryIcon(new Rect(S(9),dy+S(4),S(64),S(64)),item,EquipmentCategory(item));
                    GUI.Label(new Rect(S(85),dy+S(8),rw-S(124),S(30)),Shorten(item.DisplayName,58),_text);
                    int reserved = item is ReelData ? _rod.ReelRest(item.ItemId) : -1;
                    GUI.Label(new Rect(S(85),dy+S(41),rw-S(124),S(28)),reserved >= 0 ?
                        $"Podpórka {reserved+1}  ·  tylko zapis projektu" : Shorten(Stats(item),64),_small);
                }
                GUI.EndScrollView();
                if (choice!=null) PickPart(choice);
            }
            bool ready=Complete();
            int busy = _parts[1] is ReelData reel ? _rod.ReelRest(reel.ItemId) : -1;
            GUI.Label(new Rect(x+pad,foot+S(10),left-pad,S(56)), busy >= 0 ? $"Kołowrotek na podpórce {busy+1}" : ready ? "Zestaw gotowy" :
                _assemblyMode==RigMode.None ? "Najpierw wybierz metodę." : "Uzupełnij wszystkie pola.",_small);
            GUI.enabled=ready;
            if (GUI.Button(new Rect(rx,foot+S(10),rw*.46f,S(53)),"Zapisz przy wędce",_button)) SaveAssembly(false);
            GUI.enabled=ready && busy < 0 && !_rod.FullRack;
            if (GUI.Button(new Rect(rx+rw*.49f,foot+S(10),rw*.51f,S(53)),"Złóż i weź do ręki",_inventoryAction)) SaveAssembly(true);
            GUI.enabled=true;
        }
    }
}
