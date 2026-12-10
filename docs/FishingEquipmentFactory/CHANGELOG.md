# Changelog fabryki

## Przynęty spinningowe 0.8.0 (2026-12-10): otwarte punkty LOD z 0.7.1, nowe rodziny metalu

- Blachy na LOD2–3: mapa normalnych wypalana z mastera (`LURE_PLATE_NFM`, domyślnie włączone); łańcuch przenosi flagi `lod_*` części, więc paletki na kółku (tail-spinner) też są przebudowywane. Wahadłówka i obrotówka okrągła schodzą z LOD1 na LOD2–3 (VISUAL_QA v0.8).
- Haki: pojedyncze haki co najmniej 6 boków na każdym LOD-zie (`SINGLE_HOOK_MIN_SIDES`), na LOD1–3 szorstszy materiał `game_hook_*_far` (`LOD_HOOK_ROUGH` 0,5: czworokątny drut odbijał softbox płaską ścianką i czarny hak wychodził jasny). Sprężynka główki offsetowej: tyle punktów helisy, żeby nie robiła zygzaka.
- Spódniczki i włos: paski leżą płasko na kołnierzu także w masterze (do 0.7.1 stały na sztorc, a wstążki LOD-ów leżały: obrys spinnerbaita LOD2 13 → 6 %); na LOD2–3 skrzyżowane wstążki (płaska + pasek grubości, szersza o 2/π grubości); 1,5 raza więcej rzędów wzdłuż paska; włos kotwicy jako wstążki od LOD1. Własny układ UV pasków (`strand_layout`: kolumna na pasek) zamiast `smart_project`, który nakładał wyspy i mieszał kolory pasków na LOD-ach.
- Poprawka awarii Blendera przy wypalaniu (nieaktualna referencja `uv_layers` po zmianie trybu).
- Decymacja mieści się w budżecie (wcześniej dopuszczała 2 % ponad); koraliki na LOD3 4 boki.
- Budżety: obrotówka z ołowianą główką LOD2 / LOD3 2900 / 1550, obrotówka z chwostem 3300 / 2100.
- Nowe serie metalu z katalogu gry: obrotówki `spinner_long`, `spinner_tail`, `spinner_headed`, wahadłówki `spoon_narrow`, `spoon_wide`, pilker `spoon_jig` (23 rozmiary, arkusze katalogu).

## Przynęty spinningowe 0.7.1 (2026-12-09): budżety LOD, kontrola z odległości gry

- Budżety LOD: wszystkie 92 geometrie w budżecie na każdym poziomie (było 52 poziomy ponad). Druty LOD2–3 z płaskimi końcami, bez zadziorów na hakach jigowych i offsetowych; kółko łącznikowe 1 zwój płaskownika; pierścienie gum niezależne od długości; LOD3 gum 12 boków; spódniczki z podzbiorem pasków mastera, podmieniane na każdym LOD-zie; kopczyki oczu żaby lżejsze na LOD2–3.
- Budżety: zestawy offsetowe LOD2 +250 / LOD3 +100, żaba 3000 / 1900, spinnerbait 4800 / 2700, tail-spinner LOD3 1500.
- Kontrola z odległości gry dla nowych rodzin (VISUAL_QA v0.7.1). Hipotezy dla blach (większa tekstura LOD2–3, gęstsza czasza) sprawdzone i odrzucone pomiarem.
- `rounded_rect2d(..., 0)`: prosty prostokąt.

## Przynęty spinningowe 0.7.0 (2026-12-09): serie, rozmiary, kolorystyki, nowe rodziny
- Serie (`cad/lure_series.py`, `specs/series/`):
  - model = spec bazowy + 3–4 rozmiary + do 10 kolorystyk;
  - rozmiary skalują wymiary tabelą wykładników, osprzęt (kotwice, kółka, haki, ołów) biorą z tabel rozmiarów;
  - rozwinięte specy trafiają do `BUILD/specs/`.
- 20 serii, 92 geometrie (74 rozmiary + 18 gum na główce offsetowej):
  - 14 istniejących modeli w 3–4 rozmiarach;
  - główka offsetowa ×4, tail-spinner ×4, cykada ×4, spinnerbait ×4, rak ×4, żaba ×3.
- Kolorystyki:
  - `specs/series/palettes.json`: grupy `hard`, `plate`, `blade`, `soft`, `lead`, `spinnerbait`, kolory sRGB;
  - 8–10 kolorystyk na model, każdy przedmiot gry z tych modeli ma swoją;
  - `lure_game.py` wypala kolorystyki na wspólny atlas (`<id>_textures/<klucz>/`, manifest `<id>_colourways.json` z kolorami części bez tekstur);
  - `lure_blender.py --colourways 1` renderuje wszystkie, `--dist` ustawia stałą odległość kamery;
  - `cad/lure_catalog.py` składa arkusz serii.
- Materiały:
  - wzory blach `metal`, `halves`, `stripes`, `edge`, `dots` (także na paletkach: `finish.blade_paint`);
  - `face_rough`;
  - `factor_colours` (kolor części bez tekstury na kolorystykę);
  - `skirt`, `lead_body`, `lead_plate`, `soft_hollow`;
  - ołów: `head_rough`, `head_coat`.
- Nowe rodziny: `offset_head`, `tailspinner`, `bladebait`, `spinnerbait`, `frog`, rak w `softbait_jig`; część `skirt`, `blade_part`; `offset_hook(neck)`; `JIG_HOOKS` #6, #4.
- Żaba przerobiona na uwagę użytkownika: korpus-kropla z płaskim brzuchem, oczy na kopczykach na czubku głowy, dwie nogi z tylnych narożników, ciemny grzbiet w plamy i jasny brzuch (`soft_belly`, `soft_spots`, `skin_mm` w `soft_plastic`).
- Gumy na główce offsetowej (`softbait_offset`, na prośbę użytkownika): rak, ripper, twister, robak i stick nawleczone bezzaczepowo na główkę offsetową. 18 wariantów `<id>_offset` z pola serii `rigs`. Hak dobierany automatycznie do długości i grubości gumy, grot pod skórą grzbietu albo na grzbiecie (Texposed). `OFFSET_HOOKS` #4, #2. Wspólny kod gumy (`_soft_body`) i główki (`_offset_head_parts`); istniejące gumy i główki budują się identycznie (sprawdzone: trójkąty, wymiary, masa).
- Poprawione:
  - kropki blach: promień w mm porównywany z odległością voronoi liczoną w komórkach dawał kropkę na całą blachę;
  - kropki na malowanej paletce leżały na gołym metalu zamiast na farbie;
  - profil korpusu obrotówki i koraliki nie skalowały się z rozmiarem (nr 1 ważył 4,4 g zamiast 3).

## Przynęty spinningowe 0.6.0 (2026-12-09), lista v0.6 i nowe rodziny
- Kontrola z odległości gry (`cad/lure_lodcheck.py`):
  - `lure_blender.py --sizes 320,160,80,40` renderuje widok w szerokościach, w jakich gra pokazuje przynętę (bez odszumiania, przezroczyste tło);
  - `--frame PLIK`: render hero zapisuje środek i odległość kamery, poziomy LOD je czytają; osobny kadr każdego poziomu przesuwał obraz o piksel i wyglądał jak błąd obrysu;
  - błąd koloru (średnia |RGB| na pikselach obiektu) i obrysu (XOR / suma masek z kanału alfa) każdego poziomu względem hero tej samej szerokości; tolerancja 4 % / 8 %; najtańszy poziom, który przechodzi razem ze wszystkimi bogatszymi; arkusz z pikselami powiększonymi bez wygładzania.
- `lure_blender.py --bend DEG`: gnie każdą kość miękkiej części (poza korzeniem, który trzyma ją na haku) o DEG w bok. Kontrola wag skóry na każdym LOD.
- Poprawione błędy znalezione tymi kontrolami:
  - `weigh_chain` zakładała kości ułożone malejąco: przód gumy dostawał ostatnią kość, reszta pierwszą, a wagi skakały na stykach. Teraz każdy wierzchołek ma pozycję wzdłuż łańcucha (rzut na łamaną kości) i płynne przejście między sąsiednimi kośćmi. Ripper i swimbait zginały się dotąd z rozdarciem gumy, także na hero.
  - `lure_bodies.blank()`: build123d wyciąga zarys w kierunku −Z, więc blacha wahadłówki, paletka i ster leżały o jedną grubość niżej niż ich otwory, kółka i kieszeń (z = [−t, 0] zamiast [0, t]). LOD2–3 przebudowane poprawnie wychodziły przez to inne niż hero (błąd 10–24 %).
- Woblery, nowe rodziny (rodzina `wobbler`, nowe pola):
  - crank: `line_tie.at = "lip"`, oczko wtopione w ster (`s` mm od podbródka); ster 22°, długi;
  - jerk: bez steru, dwie kotwice pod brzuchem;
  - vib: bez steru, oczko na grzbiecie (`line_tie.at = "back"`, `t`, `lean`);
  - pencil: bez steru, oczko w nosie;
  - shad: krótki wysoki korpus, ster 38°.
- Gumy, nowe rodziny:
  - `softbait_jig` z polem `tail.kind`: `paddle` (jak dotąd), `curl` (`lure_bodies.curl_tail`: sierp twistera, wstęga zakręcająca w dół i do przodu, przekrój soczewki; kości biegną po zakręcie), `none` (robak kończy się zaokrągleniem);
  - `softbait_texas` (stick): guma na haku offsetowym (`lure_hardware.offset_hook`, tabela `OFFSET_HOOKS` #1–4/0) za przelotową oliwką (średnica z 5 g ołowiu, przegub `slide`); grot leży 1,5 mm pod skórą grzbietu.
- Kolory gum w specach są liniowe (kolor bazowy Blendera); pierwsze rendery z kolorami sRGB wychodziły wyblakłe.
- Twister na LOD2–3: ogon 28 × 8 punktów (LOD2), 20 × 6 (LOD3); budżet LOD3 twistera i sticka 1000 (sam hak ma ~490).

## Przynęty spinningowe 0.5.0 (2026-12-09), lista v0.5
- Miękkie części na LOD2–3 budowane od nowa zamiast decymacji (węzły z `lod_rebuild`, `lod_normal_from_master`):
  - guma rippera i ogon swimbaita: `soft_lod_size` (ripper 36 × 14 na LOD2, 14 × 8 na LOD3; ogon w proporcji do długości), kopyto z min. 3 rzędami przez grubość;
  - guma bez żeber w geometrii; żebra wracają w mapie normalnych wypiekanej z mastera (klatka 1 mm, zasięg 3 mm: gruba guma, inaczej niż blacha, mieści cięciwy grubych pierścieni);
  - wagi skóry liczone od nowa po podmianie siatki (`lure_blender.weigh_soft` / `weigh_chain`): grupy wierzchołków są w siatce (Blender 3+), więc podmiana gubiła skórę.
- Obrotówka na LOD2–3: korpus i koraliki toczone z profilu po długości łuku (`turned_lod`, bez rowków), strzemiączko reaguje na `LURE_TESS` (cieńsza ścieżka, prostsze przekroje, na LOD3 bez pierścieni na drucie).
- Oczy na główce jigowej na LOD2–3: 16 punktów i 2 pierścienie, na LOD3 wachlarz z 10.
- Normal mapy poziomów: piksele, w które promień nie trafił, zostają płaskie (wcześniej czarne).
- Budżety LOD3: obrotówka 1400 (było 1200), wahadłówki 1000 (było 900): osprzęt i blacha zajmują już tyle.

## Przynęty spinningowe 0.4.0 (2026-12-09), lista v0.4
- Naklejka holo:
  - wycięta po obrysie blachy z marginesem (`finish.sticker.outline`, `inset` = margines jako udział szerokości), z prostym cięciem przed otworami (`v0`, `v1`);
  - tęcza mocniejsza przy skośnym widoku: nasycenie rośnie, a domieszka srebra maleje z kątem (`grazing`), odcień obraca się szybciej (`hue_turn`).
  - `lure_bodies.OUTLINES` / `outline_halfwidth`: jedna tabela obrysów dla generatora i materiału.
- LOD2–3 bez decymacji dla blach i główek (`LURE_TESS` ≤ 0,1, węzły z `lod_rebuild`):
  - blacha wahadłówki i paletka obrotówki: `lb.blank_lod`, obrys próbkowany po długości łuku, pierścienie do środka, wąski pierścień fazki przy obrysie, prosty rant, bez otworów;
  - główka jigowa: profil próbkowany po długości łuku (8–10 punktów), 12–16 boków;
  - `lure_game.py` podmienia te części z buildu `LURE_TESS` i wypieka im własne tekstury poziomu (`<część>_<kanał>_lodN.png`) z materiałów proceduralnych na nowej siatce. Wypiek selected-to-active z mastera przebijał głęboko wygiętą blachę: cięciwy siatki LOD leżą pod licem mastera, promienie trafiały w drugą stronę i obrzeże wychodziło czarne.
- Korpusy dzielą to, co zostaje po drutach, z min. 25 % budżetu (było 35 %).
- Ripper: budżet LOD3 900 (było 500; sam hak jigowy ma 492).
- `lure_blender.py --floor 0.2`: jaśniejsza dolna połowa świata studia w odbiciach (lustra krętlików i blach); `studio.py` bez zmian.

## Przynęty spinningowe 0.3.0 (2026-12-09), lista v0.3
- `HardBody.add_slot` / `apply_slots`: kieszenie wciśnięte w powierzchnię korpusu.
  - Kieszeń steru w woblerach (`lip_pose`, `lip_slot`; `lip.pocket`, `lip.pocket_depth`).
  - Kieszeń ogniwa w nosie segmentu swimbaita (`cut["slot"]` w czapce `segment_mesh`, `link_slot_clearance`).
- Wahadłówka z naklejką holo: nowy spec `lure_spoon_classic_18_holo`, `finish.sticker` i `bar_opacity` w `lure_mat.plate_paint`.
- Osprzęt:
  - krętlik łożyskowy z kółkami zgrzewanymi (`bearing_swivel`, `BEARING_SWIVELS` #1–#4);
  - przypon stalowy (`steel_leader`, `LEADER_WIRES`, tulejki zaciskowe), nowa rodzina `leader` i spec `lure_leader_steel_20_12kg`;
  - drut agrafki wydzielony do `snap_wire` (agrafka z krętlikiem bez zmian);
  - materiały `leader_coated` (powłoka nad splotem 7×7), `crimp_black`;
  - arkusz osprzętu z krętlikami #3 i #1.
- Eksport do gry:
  - normal mapa wypalana na każdy poziom high→low (kopia mastera, Cycles selected-to-active, `<część>_normal_lodN.png`);
  - decymacja poprawia współczynnik według zmierzonej liczby trójkątów (do 3 razy), min. 24 trójkąty na część;
  - kółka łącznikowe na LOD3 z jednym zwojem.
- `lure_blender.py --yaw DEG`: wygina segmenty swimbaita do renderu.
- Naprawiona ścieżka `lures\tess\tNNN\` w LURE_GENERATOR_SPEC.md (znaki `\t` zamieniły się w tabulatory).

## Przynęty spinningowe 0.2.0 (2026-12-09), poprawki według listy v0.2
- Swimbait:
  - segmenty budowane przez `HardBody.segment_mesh`;
  - czoło tylnego segmentu to walec wokół osi zawiasu, gniazdo przedniego to walec większy o szczelinę, więc szczelina 1,2 mm jest stała przy każdym skręcie;
  - zaokrąglona krawędź czoła;
  - ogniwa na osi zawiasu;
  - ciemniejszy grzbiet ogona, SSS 0,3.
- Korpusy twarde:
  - wypukła pokrywa skrzelowa (`body.gill`: łuk wypukły ku ogonowi, malowana linia na tej samej krawędzi);
  - kołnierze oczek drutowych i uszka holu (`boss`);
  - linia podziału formy (rowek 0,3 mm w bumpie);
  - folia jako nieregularne łuski (Voronoi z jasnym przodem i cieniem pod krawędzią poprzedniej łuski) zamiast rombów.
- Wahadłówka:
  - farba kończy się przed fazką, więc brzeg jest goły;
  - lakier szorstkość 0,24, warstwa 1,0 / 0,015.
- Agrafka z krętlikiem od nowa:
  - oczko górne;
  - baryłka toczona z profilu;
  - oczko dolne w drugiej płaszczyźnie;
  - drut agrafki z pętlą, nogami, zgięciem i zatrzaskiem zakręconym wokół nogi.
- Nowe `efactory/lure_game.py` i `cad/lure_game.sh`:
  - wypalanie materiałów proceduralnych do tekstur (albedo, ORM, normal) na nowym układzie Smart UV;
  - materiały czynnikowe z transmisją dla przezroczystego plastiku;
  - decymacja do budżetów;
  - LOD1–3 z drutami z buildów o mniejszej gęstości (`LURE_TESS` w `cad/lure_mesh.py`: ścieżka, boki, czapki, kółka łącznikowe, zadziory pominięte poniżej 0,3);
  - skóra ogonów;
  - raport `<id>_game.json` z odczytu GLB.
- `lure_blender.py`:
  - tryb `game` (render GLB z gry z jego materiałami) i `--glb`;
  - usuwa kształty kości, które importer glTF Blendera 5.x dokłada jako „Icosphere” 1 m;
  - `main()` pod `__main__`.
- Specy:
  - `textures.game` 1024 (swimbait 2048);
  - budżety LOD2–3 podniesione: sam osprzęt (2 kotwice, 3 kółka) w najprostszej formie ma ok. 2 tys. trójkątów.

## Przynęty spinningowe 0.1.0 (2026-12-09), generator przynęt: benchmark etapu 1
- Nowy generator `tools/equipment_factory/cad/lure_*.py` (siatki numpy + blacha B-rep build123d), opis w [LURE_GENERATOR_SPEC.md](LURE_GENERATOR_SPEC.md).
- Osprzęt z tabel rozmiarów (S):
  - kotwice z trzech lutowanych drutów z grotem i zadziorem;
  - kółka łącznikowe (2 zwoje płaskiego drutu ze ściętymi końcami);
  - oczka drutowe i pętle owijane, trzonek obrotówki, strzemiączko;
  - hak jigowy 90°, agrafka z krętlikiem (prototyp).
- Rodziny:
  - wobler (minnow, popper z miseczką);
  - swimbait łamany (przeguby, ogniwa, miękki ogon z kośćmi);
  - wahadłówka (wykrój B-rep, tłoczenie na czaszę);
  - obrotówka (paletka na strzemiączku, oś obrotu, korpus toczony);
  - guma na główce jigowej (średnica kuli z masy ołowiu).
- Specy: 6 benchmarków i arkusz kontrolny osprzętu. GLB z drzewem pivotów, przegubami i punktami `pt_*`. Manifest JSON z trójkątami, punktami, kośćmi i kontrolą masy z objętości.
- `efactory/lure_blender.py` i `lure_mat.py`: materiały proceduralne Cycles (lakier z folią holograficzną, blacha młotkowana, guma z brokatem i SSS, przezroczysty ster), rendery clay, materiałowe, makra i ujęcie w skali, eksport GLB ze skórą ogona.

## 0.2.0 (2026-12-09), przebudowa geometrii: B-rep zamiast siatek z primitive'ów
- V0.1 zabezpieczone: tag `factory-reel-v0.1`, generator v0.1 bez zmian w `efactory/`.
- Nowy generator `tools/equipment_factory/cad/` (build123d / OpenCASCADE), spec `specs/reel_spin_3000_v02.json`:
  - skrzynia z loftu przez przekroje boczne (krzywe B-spline, odsunięcia z transformaty odległości, zwężenie ku górze);
  - szyjka z loftu przekrojów-profili wzdłuż krzywej Béziera, z rozszerzeniami przy skrzyni i stopce;
  - stopka jako płaska soczewka przycięta siedziskiem (walec) i walcem odchudzającym końce;
  - pokrywy boczne jako osobne bryły z prawdziwą szczeliną podziału;
  - piasty korbki toczone ze stopniami;
  - pusta szpula (metalowy rdzeń, wargi, fartuch z otworami) bez żyłki;
  - rotor (miska toczona plus ramiona loftowane po krzywej), kabłąk (drut przeciągany), rolka z rowkiem;
  - korbka (ramię loftowane), gałka toczona.
- `cad/glb.py`: własny zapis GLB z teselacji w układzie globalnym. `export_gltf` z build123d obracał części z `Location` o 90°.
- `cad/clay.py` i `clay_run.sh`: rendery „clay” w jednolitej szarości (widoki, makra, rozstrzał, siatka), przez kolejkę `heavy-queue`.
- `cad/winding.py` (Python) i `unity/Assets/Scripts/Game/LineWindingMesh.cs` (Unity): dynamiczny nawój. Siatka obrotowa z parametrów szpuli i wypełnienia 0–1, wyłączona przy 0. Pojemność według prawa objętości `SpoolCapacity` z gry.
- REFERENCE_STUDY.md: zdjęcia z Commons z licencjami i pomiar proporcji.

## 0.1.0 (2026-12-09)
- Fabryka założona: `tools/equipment_factory/` (build.py, check_glb.py, efactory/geo.py, mat.py, studio.py, reel_spinning.py).
- Generator kołowrotka z przednim hamulcem i spec benchmarku `reel_spin_3000_bench` (KAMINARI RAIDEN 3000, 5,2:1).
- Studio Cycles, 14 ujęć produktowych, eksport GLB hero (180 tys. trójkątów) z drzewem pivotów i JSON-em montażu, kontrola GLB po imporcie.
- Dwie iteracje QA (światła, puste sloty materiałów po booleanach, obrys korpusu, żeberka pokrętła, kadr makra rolki).
- Dokumentacja docs/FishingEquipmentFactory/ (14 plików).
