# V0.4 — wędkarz fabryczny w grze (Unity HDRP)

Etap V0.4: ciało V0.3 (`angler_v03.glb`, 65 kości) i klipy V0.5 (`angler_anim_v05.glb`) w grze Unity zamiast
modeli Meshy. Stare modele zostają jako fallback i nic nie zostało usunięte.

## Podmiana plików (jedno polecenie)

```
python -I tools/unity/angler_import.py [--v03 KATALOG] [--v05 KATALOG] [--out KATALOG] [--max 2048]
```

Domyślne źródła:
- V0.3: najnowszy katalog `X:/Gra/angler-factory-builds/v03*` (wg daty `angler_v03.glb`);
- V0.5: `X:/Gra/angler-factory-builds/v05`.

Wynik trafia do `unity/Assets/StreamingAssets/Models/angler/`. Skrypt potrzebuje numpy i Pillow (`build/venv`).
Po podmianie wystarczy przebudować grę; kod niczego nie zakłada o liczbie trójkątów ani długości klipów.

Co robi skrypt:
- **`angler_v03.glb`:**
  - scena nazywa się `AnglerScene` (tak samo jak w pliku klipów, bo klipy wskazują ścieżki od niej);
  - albedo bez alfy idzie do JPEG 92, normal mapy i alfa zostają w PNG; obrazy są zmniejszane do `--max`;
  - dochodzą skórowane LOD-y `<Mesh>_LOD1` (~40 %) i `<Mesh>_LOD2` (~15 %), robione grupowaniem wierzchołków z zachowaniem wysp UV;
  - LOD1 nie ma zębów ani języka, LOD2 nie ma też oczu, brwi ani rzęs.
- **`angler_v03.json`:** json źródła plus `lods`, `lod_triangles` i `source`.
- **`angler_anim_v05.glb`:** same animacje (węzły bez siatek, 15 klipów, ~2 MB).
- **`angler_anim_v05.json`:** dla każdego klipu:
  - `length`, `loop`, `events` (`release`), `physics`;
  - korba: `crank_turns_total`, `crank_turns_curve` (30 fps, + = do przodu);
  - wędka: `rod_pitch_curve`;
  - `bail_open_s`, `feet_lowest_m`;
  - dla rzutów `back_s` i `back_pitch_deg`.

Wymagania wobec przyszłych wydań V0.3/V0.5, czyli czego kod używa po nazwie:
- **Kości:** `upperarm_*`, `lowerarm_*`, `hand_*`, `neck_01`, `Head`.
- **Węzły napędu w klipach:** `Rod`, `Rod_Seg0..9`, `Reel`, `Reel_Body/Spool/DragKnob/Rotor/Bail/Crank`.
- **Klipy:**
  - `hold_idle`, `reel_loop`, `cast_prep`;
  - `cast_overhead_p35/p70/p100`;
  - `bail_close_crank`, `strike`, `fight_hold`, `fight_pump`, `land_hand`;
  - `drag_tighten`, `drag_loosen`.
- **Sloty materiałów:** `skin`, `eyes`, `hair`, `brows`, `lashes`, `shirt`, `trousers`, `vest`, `hat` (pozostałe dostają FS/LitTex).

Zmiana tych nazw wymaga zmiany w `AnglerMotion.cs`.

## Kod

`unity/Assets/Scripts/Game/AnglerMotion.cs` (nowa klasa, bez równoległego systemu):
- Gracz: `GameRoot.MakeArms` woła `AnglerMotion.CreatePlayer`, gdy pliki są. W przeciwnym razie albo przy
  `FISHSIM_ANGLER=old` zostają `GripArms` / `AnglerArms`.
- Wędkarze nad wodą: `Anglers.Build` woła `AnglerMotion.CreateNpc` jako pierwszą próbę. Jeśli się nie uda, zostają
  postaci z Retrieve, a po nich Meshy. `Anglers.ModelIds` ładuje tylko zestaw, który będzie użyty.
- **Maszyna stanów:** klipy są legacy, bo glTFast nie tworzy klipów Mecanim w czasie gry. Dlatego automat to sama
  klasa: w każdej klatce ustawia czasy i wagi stanów `Animation` (speed 0) i robi przenikanie.

Mapowanie stanów wędki na klipy:

| Stan wędki (`Fishing`) | Klip |
|---|---|
| Idle | `hold_idle` |
| Charging | `cast_overhead_p35/p70/p100` zmieszane wg `CastPower`; zamach do `back_s` |
| Charging, po puszczeniu (`Swinging`) | wymach do `release` w czasie zamachu gry (`Fishing.SwingSeconds`, tempo 1–3×), potem dokończenie |
| Flying → Waiting | `bail_close_crank` (zamknięcie kabłąka korbą) |
| Waiting, zwijanie | `reel_loop` zsynchronizowany z korbą gry |
| Nibble/Bite → Fight | `strike` |
| Fight | `fight_pump` (PPM, szczyt podniesienia trzymany), `reel_loop` przy zwijaniu, inaczej `fight_hold` |
| Landed | `land_hand` |
| zmiana `DragSetting` bez zwijania | `drag_tighten` / `drag_loosen` |
| (tylko NPC) przed rzutem | `cast_prep` |

Sprzężenie z fizyką:
- **Korba:** czas `reel_loop` dobierany jest tak, by gałka klipu stała pod tym samym kątem wokół osi korby (w ramie
  wędki) co gałka gry. Ręka obraca się więc dokładnie z nawijaną żyłką: gra liczy obroty × `MetresPerTurn`
  (przełożenie i promień nawoju), a kierunek idzie za kierunkiem korby gry, czyli do przodu.
- **Kabłąk:** gra otwiera go przy Charging/Flying i zamyka po rzucie. Klipy mają tę samą kolejność, a u NPC kabłąk
  fabrycznego kołowrotka obraca klip.
- **Hamulec:** `Fishing` obraca węzeł `DragKnob` modelu kołowrotka o DragSetting × 3 obroty, jeśli taki węzeł jest.
  Obecne modele Meshy i fabryczny `reel_spin_3000` nie mają osobnej gałki hamulca, więc dziś obraca się tylko gałka
  w klipach `drag_*` (dłoń). Hak zadziała sam, gdy fabryka wyda kołowrotek z częścią `DragKnob`.

Pierwsza osoba:
- Wędka zostaje grą: kadrowanie zatwierdzone przez użytkownika (`GripArms.FrameOnly`) i zginanie z RodBendModel.
- Ciało stoi pod graczem (sam obrót poziomy), oczy ~6 cm za kamerą, a głowa jest schowana przez skalę kości `Head`.
- Każde ramię liczy dwukościowe IK od barku do nadgarstka z klipu, przeniesionego z ramy wędki klipu do ramy wędki
  gry (G·C⁻¹). Prawa dłoń trafia na rękojeść przy stopce. Lewa, gdy w klipie jest przy gałce, trafia na gałkę gry
  z tym samym przesunięciem co w klipie.
- Kadrowanie gry trzyma stopkę wyżej i dalej od prawego barku, niż sięga ramię klipu (bark–cel 603–614 mm przy
  ramieniu 521 mm). Dlatego ciało poziomo podchodzi do wędki o tyle, by bark był w 0,97 długości ramienia, najwyżej
  12 cm (`MaxStep`). Stopy zostają na ziemi.
- Biegun łokci jest 35 cm pod łokciem klipu (`ElbowDrop`), prawy 35 cm na zewnątrz (`ElbowOut`), lewy 15 cm. Bez
  tego łokieć klipu, podniesiony z wędką, wchodził w kadr.
- Lewa dłoń: gałka klipu jest liczona po podejściu ciała. Wcześniej podejście (~10 cm) dodawało się do przesunięcia
  dłoni i palce mijały gałkę.
- Skóra ramion pod rękawami jest ukryta (`HideUnderSleeves`): trójkąty `Body` i `Body_LOD1/2` ważone w całości do
  kości ramienia i przedramienia, dalej niż 7 cm od nadgarstka. Kopia siatki powstaje raz na siatkę źródłową, dla
  gracza i NPC (174 / 170 / 115 trójkątów). Gdy IK zginał ramię inaczej niż klip, skóra przebijała przez koszulę.
- Każdy renderer skórowany liczy 4 kości na wierzchołek (`SkinQuality.Bone4`), niezależnie od poziomu jakości.
- Odchyłki są w logu (`AnglerMotion.Report`, smoke `angler`):
  - przesunięcie gałki klipu względem gałki gry, w mm (to różnica kołowrotków);
  - reszta IK każdej ręki w mm;
  - prawy nadgarstek względem `GripRight`.

Wędkarze nad wodą (NPC):
- Klip prowadzi wszystko. Model wędki gry (`rods/spin_kaminari`, dopasowany do 2,70 m) wisi na `Rod_Seg0..9`.
- Części fabrycznego `reel_spin_3000` wiszą na `Reel_*`. Materiały są proceduralne wg nazwy części: gunmetal,
  rubber, steel, copper, graphite, satin.
- Cykl własny: postój, `cast_prep`, rzut o losowej sile, zamknięcie kabłąka, zwijanie, czasem branie, hol i
  podebranie, czasem korekta hamulca.
- LODGroup: ciało LOD0/1/2 i kołowrotek L0/L1/L2. Stopy stoją na ziemi: najniższy punkt butów w pozie stojącej
  (BakeMesh) trafia na teren.
- `pelvis_scale` z json V0.3 (1,0677) służy cudzym animacjom (Quaternius). Klipy V0.5 zrobiono na tym samym
  szkielecie, więc ich miednica nie potrzebuje skali, a stopy ustawia `Ground()`.

## Materiały HDRP

Nowe Shader Graphy (`tools/hdrp/shadergraphs.py Skin Hair Eye Cloth`, HLSL w `Resources/Shaders/HD/FSCharacter.hlsl`):

| Graf | Na czym | Co robi |
|---|---|---|
| **FS/Skin** | skóra | subsurface scattering z profilem dyfuzji Skin z HDRP; pory proceduralne wygaszane z odległością (fwidth); grubość z krzywizny |
| **FS/Hair** | włosy, brwi, rzęsy | anizotropia wzdłuż pasm, alpha clip, dwustronne |
| **FS/Eye** | oczy | tęczówka przesunięta paralaksą refrakcji przez rogówkę (n = 1,336), pierścień limbusa, clear coat |
| **FS/Cloth** | koszula, spodnie, kamizelka, kapelusz | splot proceduralny jako detail normal (płócienny, skośny, kanwa) i połysk włókien pod kątem |

`HdrpProject` zapisuje warianty i sprawdza słowa kluczowe: Skin `_MATERIAL_FEATURE_SUBSURFACE_SCATTERING`,
Hair `_MATERIAL_FEATURE_ANISOTROPY` + `_DOUBLESIDED_ON`, Eye `_MATERIAL_FEATURE_CLEAR_COAT`. Gdy grafu brak,
materiał spada do FS/LitTex.

## Weryfikacja

Smoke: `FISHSIM_SMOKE_ONLY=angler` (`Smoke.Angler.cs`). Robi zrzuty:
- FPP: trzymanie, zwijanie (12 klatek i 4 zbliżenia dłoni), hol, rzut;
- ciało gracza z boku;
- NPC: 28 klatek co 0,5 s od rzutu na sygnał i zbliżenie dłoni z przodu;
- liczby trójkątów LOD;
- pomiar wydajności z ciałem i bez.

Wyniki z 2026-12-10 (build 7, 2560×1440, RTX 3080; smoke OK):

| Co | Wynik |
|---|---|
| Lewa dłoń w FPP przy zwijaniu i holu | palec wskazujący 27–28 mm od gałki gry (klip 27), kciuk 46 mm (klip 46); reszta IK 0 mm |
| Prawa dłoń w FPP | reszta IK 0 mm po podejściu ciała 100–109 mm; nadgarstek 48 mm od `GripRight` (to punkt chwytu starych rąk, nie cel) |
| Gałka klipu wobec gałki gry | 34–68 mm (różnica kołowrotka fabrycznego i modelu Meshy w FPP) |
| Korba | 1,10 obr./s, 0,450 m na obrót (przełożenie startowego kołowrotka); dłoń w fazie z gałką gry |
| Stopy NPC | podeszwy −1 mm od terenu, przesunięte na teren |
| LOD NPC (ciało, wędka, kołowrotek) | LOD0 367 776 trójkątów, LOD1 165 317, LOD2 118 491; samo ciało 38,5k / 12,4k / 4,4k |
| Wydajność (FPP, scena nad wodą) | z ciałem 12,47–12,55 ms (80 FPS), bez ciała 12,26 ms (82 FPS): ciało kosztuje ok. 0,2–0,3 ms GPU i CPU |
| Odtwarzanie klipów | poza w Unity = SampleAnimation (0,0° na wszystkich kościach); lewy nadgarstek 151 mm od gałki, jak w FK pliku glTF |

Przegląd zrzutów: Codex (lokalna aplikacja ChatGPT/Codex, `codex exec -i ...`, tylko odczyt), dwie rundy, na prośbę
użytkownika. Naprawione po rundzie 1:
- **Lewa dłoń nie trzymała gałki (~11 cm obok).** Pozycję gałki klipu liczono przed podejściem ciała.
- **Skóra przebijała przez rękawy:** w FPP na prawym przedramieniu, u NPC na lewym.

Build v03h (model-catalog, bec1da3, jeszcze nie ostateczny), wczytany tym samym poleceniem; build 9, smoke OK:
- **Włosy i brwi:** karty pasm z alfą. LOD-y powstają przez pomijanie całych kart (`thin_cards`). Włosy mają 105 744 / 53 148 / 21 096 trójkątów (50 % / 20 % z 8812 kart). Klasterowanie wierzchołków zgniotłoby karty. Próg alfy jest brany z glTF.
- **Oko:** jedna tęczówka na środku obrazka, `angler_import` wykrywa ją sam (dla v03g wykrywanie zgadza się z ręcznymi wartościami z dokładnością 0,005 UV). Gałka ma tęczówkę cofniętą o 0,7 mm, więc FS/Eye nie dodaje paralaksy (`_IrisDepth` 0, słabszy limbus).
- **Rogówka:** nowy graf FS/Cornea, przezroczysty z zachowanym odbiciem (alfa 0,06, gładkość 0,97). Bez grafu rogówka jest ukrywana.
- **Skóra:** FS/Skin czyta teraz normal mapę modelu oraz `Body_mr` (R okluzja, G szorstkość), gdy jest. Na zbliżeniach widać knykcie i zmarszczki.
- **Głowa w FPP:** włosy, brwi, rzęsy, oczy, rogówka, zęby, język i kapelusz są w FPP wyłączone razem z głową.
- **Trójkąty ciała:** 186 902 / 75 557 / 25 049 na LOD0/1/2.
- **Wydajność z ciałem w FPP:** 11,18 ms wobec 11,02 ms bez ciała.
- **Otwarte w v03h:** brwi na zbliżeniu twarzy są bardzo rzadkie. Karty z progiem alfy tracą pokrycie w mniejszych mipach; potrzebne alpha-to-coverage albo podniesienie alfy w mipach.

Nadal otwarte (runda 2):
- **FPP:** prawe przedramię zasłania część korpusu kołowrotka. Kadrowanie trzyma rękojeść ok. 20 cm pod oczami, więc
  każde ramię, które tam sięga, jest blisko kamery. Pomogłoby niższe kadrowanie wędki (`GripArms.FrameOnly`), ale to
  decyzja użytkownika.
- **Prawy chwyt luźny:** palce nie obejmują ciasno rękojeści gry. Palce idą z klipu, zrobionego pod fabryczną
  rękojeść. Potrzebne domykanie palców do przeszkód, jak `ArmIK` w Godot.
- **Skóra dłoni zbyt jednolita:** mało kontrastu na knykciach i zgięciach. Do strojenia FS/Skin (kolor bazowy,
  chropowatość, siła SSS).
- **NPC od przodu:** prawy łokieć wysoko, na wysokości piersi przed tułowiem. Tak jest w klipach V0.5 `hold_idle` i
  `reel_loop` (arkusze `v05/sheets` pokazują to samo), więc zmiana należy do fabryki animacji.
