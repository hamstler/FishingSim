# Generator przynęt na haczyk (bait factory) v0.1

Stan na 2026-12-09: etap 1, czyli haczyki i 6 benchmarków. **Niezaakceptowane przez użytkownika** i niepodpięte w Unity.

Wymiary mają oznaczenia jak w [CAD_STANDARDS.md](CAD_STANDARDS.md):
- **(G)** wartość z tabel gry (FloatRig.Dress, generate_hooks.py, dane przynęt);
- **(S)** szacunek z typowych wymiarów (katalogi, literatura wędkarska, bez jednego konkretnego produktu);
- **(P)** wybór generatora (kształt, szum, rozkład).

Żaden wymiar nie pochodzi z karty konkretnego produktu.

## Architektura

| Plik | Rola |
|---|---|
| `tools/equipment_factory/cad/bait_hook.py` | Haczyk jako bryła B-rep (build123d 0.14 / OCCT). Daje STEP, GLB master, GLB LOD0 i JSON (linia środkowa drutu, części, punkty, masa). Uruchamiany bez Blendera. |
| `tools/equipment_factory/specs/bait_hooks.json` | Wzory haczyków (proporcje względem L i d) i 8 egzemplarzy. |
| `tools/equipment_factory/efactory/bait_common.py` | Wczytanie JSON-a haczyka (`HookData.at(s)`: punkt i styczna na drucie), krzywe (Catmull-Rom, transport równoległy), powierzchnie z siatki numpy → bmesh z UV, „Motion” i kolorem „Col”, linijka. |
| `tools/equipment_factory/efactory/bait_shapes.py` | Kształty przynęt i sposoby zakładania (`BUILDERS`). |
| `tools/equipment_factory/efactory/bait_mat.py` | Materiały Cycles (wykończenia haczyka, robak, czerwiak, kukurydza, kulka, chleb, plecionka) i uproszczony materiał do GLB. |
| `tools/equipment_factory/efactory/bait_build.py` | Wejście Blendera: budowa, rendery (clay, mat, makra, skala, siatka), eksport GLB i JSON. |
| `tools/equipment_factory/cad/bait_run.sh` | Haczyki, a potem każda przynęta po kolei przez kolejkę ciężkich zadań. |
| `tools/equipment_factory/specs/bait_*.json` | Jeden plik na przynętę. |

Wspólnych modułów fabryki (`geo.py`, `mat.py`, `clay.py`, `build_cad.py`) nie zmieniałem. Z `studio.py` i `cad/glb.py` tylko korzystam.

### Układ odniesienia haczyka (mm)

- +Z w górę trzonka, ku oczku.
- +X w poprzek prześwitu, ku ostrzu.
- +Y na bok.
- Płaszczyzna haczyka to XZ.

GLB:
- jednostki w metrach, +Y w górę;
- **środek (0,0,0) = LineAttach**, czyli węzeł żyłki (środek oczka albo miejsce tuż pod łopatką);
- ostrze w stronę +X.

## Haczyki

L to długość haczyka:
- dla rozmiaru #n (n > 0): L = 31·0,925ⁿ mm **(G)**;
- dla rozmiaru n/0: L = 30 + 4·n mm **(G)**.

Drut d = 0,16 + 0,84·t^1,3 mm, gdzie t to indeks rozmiaru z `generate_hooks.py` **(G)**.

W tabeli niżej L jest zmierzone na bryle (od dna łuku do szczytu oczka lub łopatki). Oczko-pierścień kończy się do ok. 1 mm poniżej L z tabeli gry (np. 1/0: 33,08 wobec 34 mm), bo jego wysokość liczona jest ze współczynnikiem 0,98 i odgięciem.

Proporcje wzoru są względem L i d **(S)**:
- `gape`, `throat`, `bend_depth`;
- `bend_square`: superelipsa łuku;
- `bend_tilt`;
- `beak_deg` (ostrze podgięte do środka), `kirb_deg` (ostrze odgięte w bok);
- `forged`: spłaszczenie łuku do owalu;
- `point_taper`: długość szlifu ostrza w d;
- zadzior: `barb_from_tip`, `barb_len`, `barb_lift`;
- oczko: `eye` ring/spade, `eye_inner`, `eye_turn_deg`;
- łopatka: `spade_len`, `spade_width`, `spade_thick`;
- `shank_barbs`: nacięcia na trzonku baitholdera;
- `wire_scale`.

Jak powstaje bryła:
- Drut to jeden loft (`BRepOffsetAPI_ThruSections`) przez przekroje kołowe albo eliptyczne. Kończy się wierzchołkiem, więc ostrze jest prawdziwym szpicem.
- Przekroje: co 0,35 d przy końcach, co 0,9 d lub co 7° zakrętu w pozostałej części. Większy skok gęstości dawał zagięcie „S” pod oczkiem 1/0.
- Każdy przekrój ma szew na tej samej stronie (+n). Elipsa łopatki, leżąca w poprzek, jest więc wymiernym B-splinem z przesuniętym początkiem. Zwykła elipsa OCC skręcała loft i trzonek falował.
- Oczko-pierścień powstaje z tego samego drutu (łuki „żółwia”). Koniec drutu zatrzymuje się 1,15 d od trzonka (szczelina jak w prawdziwym oczku).
- Zadziory to osobne lofty, sklejone z drutem.

Wszystkie 8 brył przechodzi `is_valid`. Masa liczona jest dla stali 7,85 g/cm³.

| id | Rozmiar | Wzór | L mm (G) | d mm (G×S) | Prześwit mm (S) | Oczko | Wykończenie | Master tr. | LOD0 tr. | Masa g |
|---|---|---|---|---|---|---|---|---|---|---|
| hook_sode_16_red | #16 | sode | 8,58 | 0,299 | 3,56 | łopatka | czerwony | 57 tys. | 3 304 | 0,0073 |
| hook_sode_12_red | #12 | sode | 11,71 | 0,395 | 4,87 | łopatka | czerwony | 39 tys. | 3 794 | 0,0173 |
| hook_chinu_10_blacknickel | #10 | chinu | 13,70 | 0,447 | 5,69 | pierścień | black nickel | 49 tys. | 3 574 | 0,0295 |
| hook_chinu_10_spade_nickel | #10 | chinu_spade | 14,24 | 0,447 | 5,69 | łopatka | nikiel | 47 tys. | 5 670 | 0,0276 |
| hook_iseama_6_ptfe | #6 | iseama | 19,49 | 0,613 | 9,51 | pierścień 22° do środka | PTFE | 51 tys. | 3 278 | 0,0784 |
| hook_baitholder_4_bronze | #4 | baitholder | 22,00 | 0,616 | 8,17 | pierścień | brąz | 65 tys. | 4 016 | 0,0849 |
| hook_livebait_2_nickel | #2 | livebait | 25,82 | 0,575 | 11,67 | pierścień | nikiel | 66 tys. | 4 662 | 0,0952 |
| hook_chinu_1_0_bronze | 1/0 | chinu | 33,08 | 0,801 | 13,60 | pierścień | brąz | 64 tys. | 4 076 | 0,2249 |

LOD0 (tolerancja 0,06 d, kąt 0,5 rad) jest w `hooks/<id>_lod0.glb`; ten sam haczyk wchodzi do GLB przynęty.

**Rozbieżność z grą:** `HookData.WeightG` jest ok. 3 razy większe niż masa tych brył (np. #10: 0,113 g w grze wobec 0,0295 g tutaj). Prawdziwe haczyki #10 ważą ok. 0,03–0,05 g **(S)**, więc to tabela gry jest zawyżona. Do decyzji przy integracji; tabeli gry nie zmieniałem.

Marki są wymyślone i już występują w grze: Kaminari, Ironwood. Nazwy wzorów (sode, chinu, iseama, baitholder) to tradycyjne, ogólne nazwy kształtów, a nie znaki towarowe.

## Przynęty (benchmarki v0.1)

Wszystkie powierzchnie przynęt to siatki z funkcji. Każda niesie dwa atrybuty:
- **UV „UVMap”**: u wokół ciała, v = mm/100 wzdłuż.
- **Kolor „Col”** (liniowy): pierścienie, pręga, siodełko, kiełek ziarna, cienie w porach chleba. Używa go zarówno materiał Cycles, jak i materiał gry.

| id | Haczyk | Gra (bait id) | Kształt i założenie | Wymiary |
|---|---|---|---|---|
| bait_rosowka_threaded | baitholder #4 | rosowka | Rosówka nawleczona na trzonek: głowa 1,5 mm pod oczkiem, wyjście przy ostrzu (ostrze i zadzior odsłonięte), reszta zwisa z nieregularnym skrętem i podwiniętym ogonem. 140 segmentów z bruzdami, siodełko na segmentach 31–37, prostomium, spłaszczony ogon. | 125 × 5,4 mm **(S)** |
| bait_maggots_3 | sode #16 | maggot | 3 czerwie założone za tępy koniec (pod skórą, mimośrodowo). Rozkład szukany losowo z ziarnem: 400 prób obrotu i odchylenia, aż zachodzenie ≤ 0,35 mm. Potem miękki kontakt: oba ciała spłaszczone do wspólnej płaszczyzny. 12 bruzd segmentów, ostra głowa z czarnymi haczykami gębowymi, tarczki przetchlinek na tylnej ściance, cień jelita. | 17 × 3,7 mm **(S)** |
| bait_corn_2 | chinu #10 | corn | 2 ziarna kukurydzy konserwowej: klin z zaokrąglonym trzonkiem, kopułą korony z dołkiem i kiełkiem po jednej stronie. Przekłute przy trzonku, korona na zewnątrz; drugie ziarno na ostrzu. | 8,6 × 7,4 × 4,4 mm **(S)** |
| bait_boilie_hair | iseama #6 | boilie | Kulka 15 mm na włosie: przypon z plecionki 0,3 mm przez oczko, węzeł bezwęzłowy (7 zwojów na trzonku), włos 3,5 mm za łukiem, kulka nawiercona 1,1 mm, stoper 6 mm. Kulka z cętkami (zaburzony woronoj) i ziarnem. | Ø 15 mm **(S)** |
| bait_bread_flake | chinu spade #10 | bread | Płatek miąższu ściśnięty na trzonku: otwarta piana (dwie skale woronoja, pory jako zagłębienia przy krawędziach komórek), postrzępiony brzeg, garby. | 10 × 4,6 × 10,5 mm **(S)** |
| bait_livebait_ukleja | livebait #2 | livebait | Ukleja z gry (model Meshy użytkownika `assets/fish/meshy/ukleja.glb`, 30 tys. tr.) przeskalowana do 90 mm i zaczepiona przez wargę: ostrze wychodzi 2,4 mm za pyskiem. Wariant przez grzbiet jest w kodzie (`"hook": "dorsal"`), ale jeszcze bez renderu. | 90 mm **(S)** |

## Ruch miękkich przynęt (plan, zgodny z grą)

Każda miękka przynęta eksportuje drugie UV (glTF `TEXCOORD_1`, w Blenderze „Motion”):
- x = długość łuku od miejsca, w którym haczyk trzyma ciało (mm/100);
- y = swoboda 0..1, gdzie 0 to część trzymana przez haczyk, a 1 to wolny koniec.

Zaplanowany vertex shader w grze (HDRP Shader Graph, bez kości):
- `offset = N_side · A · y² · sin(2π(x/λ − f·t) + φ)`;
- dodatkowo wolny ogon kołysze się z grawitacją jako wolniejsza fala.

Parametry:
- A, λ, f na przynętę (np. rosówka A 2 mm, λ 25 mm, f 0,6 Hz; czerwiak A 0,6 mm, λ 9 mm; chleb A 0,15 mm „trzepot”);
- skala amplitudy z `BaitWear.Appeal` (świeża przynęta rusza się żywo, zużyta prawie wcale);
- 0 dla kukurydzy, kulki i ziaren.

Shader jest tańszy od kości i nie wymaga skinningu dla setek przynęt. Kości (4–6 na rosówkę) miałyby sens tylko przy przynęcie trzymanej w dłoni z bliska. Żywiec używa ruchu z istniejącego `fish_bend` (fala pływania), z dziobem przypiętym do haczyka.

## Punkty montażowe (JSON obok GLB)

Każdy punkt jest zapisany w mm w układzie haczyka i w m glTF względem LineAttach:
- `LineAttach`: węzeł żyłki, czyli początek GLB;
- `EyeCentre`;
- `PointTip`;
- `BarbTip`;
- `BendBottom`;
- `BaitHeld`: miejsce, w którym przynęta jest najmocniej trzymana;
- dla kulki dodatkowo `HairExit` i `BoilieCentre`.

Gra potrzebuje:
- LineAttach, do przypięcia żyłki i przyponu;
- PointTip, do testu przebicia i wyświetlania;
- BaitHeld, do skubania i zsuwania przynęty.

## Budżety (gra, LOD0)

| Przynęta | Haczyk LOD0 (tr.) | Przynęta (tr.) | Razem |
|---|---|---|---|
| rosówka | 4 012 | 4 000 | 8,0 tys. |
| czerwie ×3 | 3 302 | 3 316 (budżet 3 000 przekroczony) | 6,6 tys. |
| kukurydza ×2 | 3 572 | 3 000 | 6,6 tys. |
| kulka na włosie | 3 276 | 3 497 (z przyponem i włosem) | 6,8 tys. |
| chleb | 5 668 | 3 500 | 9,2 tys. |
| żywiec | 4 660 | 30 000 (ukleja z gry bez zmian) | 34,7 tys. |

Haczyk LOD0 bywa cięższy niż przynęta (łopatka chinu #10: 5,7 tys.). Do v0.2: LOD0 haczyka liczony od długości haczyka, nie od średnicy drutu, i cel ≤ 2 tys.

Przynęta jest widoczna z bliska tylko w wodzie przy haczyku i w ręku, więc LOD1 (≤ 800 tr.) wystarczy w odległości powyżej 1 m. Jeszcze nie jest zrobiony.

## Jak uruchomić

```
bash tools/equipment_factory/cad/bait_run.sh X:/Gra/equipment-factory-builds/bait clay,mat,scale,wire 1400x1050 128
SKIP_HOOKS=1 bash tools/equipment_factory/cad/bait_run.sh X:/Gra/equipment-factory-builds/bait clay,mat 1400x1050 128 hook:hook_chinu_10_blacknickel
```

Haczyki budują się w Pythonie z build123d w ok. 1 min na wszystkie. Każda przynęta to osobne zadanie Blendera 5.3 bez okna w kolejce `heavy-queue`, ok. 1–3 min z renderami 128 próbek.

Wyjście trafia do `X:/Gra/equipment-factory-builds/bait/<id>/`:
- `renders/*.png`;
- `<id>.glb` i `<id>.json`;
- `stats.json`.

## Na następną wersję (v0.2)

1. **Bake tekstur do GLB**: kolor, normalne i chropowatość z materiałów Cycles na UV przynęty (1024 px). Dziś GLB niesie kolor wierzchołków i stałe współczynniki, więc pory chleba, cętki kulki i mokry połysk robaka istnieją tylko w renderach.
2. **Brakujące przynęty**: czerwony robak (dendrobena), ochotka (pinkie), ochotka-larwa (bloodworm), konopie, groch, kasza/pęczak, ciasto, pellet, kulka pop-up (z ciężarkiem na włosie, unosząca się), skórka chleba, pędrak, jętka, chrabąszcz i martwa rybka z danych gry.
3. **Sposoby zakładania robaka**: `head_twice` (dwa przebicia) i `once` (raz przez siodełko) są w kodzie, ale bez renderów. Do tego pęczek kilku robaków.
4. **Żywiec przez grzbiet**: render i QA, sprawdzenie, czy ostrze nie wchodzi w kręgosłup.
5. **LOD1** dla każdej przynęty i haczyka. Lżejszy LOD0 haczyka (dziś 3,3–5,7 tys. trójkątów, cel ≤ 2 tys.).
6. **Czerwie**: miękki kontakt zostawia ok. 0,7 mm zachodzenia. Docelowo powinny to być iteracyjne lub fizyczne (soft body) ugięcia zamiast jednej płaszczyzny.
7. **Kukurydza**: półprzezroczystość okrywy (perikarp) i ciemniejszy, mączysty środek widoczny w miejscu przekłucia.
8. **Stoper kulki**: dziś czyta się jak bursztynowa kropla. Ma być płaski „dumbbell” lub kość z wypustkami.
9. **Tabela `HookData.WeightG`** w grze (patrz wyżej): do korekty po decyzji użytkownika.
10. **Integracja w Unity** (po akceptacji renderów): `FloatRig.Dress(realSize, baitId)` wczytuje GLB w miejsce przynęty z MeshKit, przypina go do LineAttach, dostaje materiał z „Col” i vertex shader „Motion”.
