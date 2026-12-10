# Generator przynęt na haczyk (bait factory) v0.2

Stan na 2026-12-09: v0.2. Etap 1 (haczyki i 6 benchmarków) zaakceptowany przez użytkownika. v0.2 dodaje bake tekstur, lżejsze LOD0 haczyków, LOD1 przynęt, 17 nowych przynęt i podpięcie w Unity (FloatRig). v0.2 **czeka na ocenę użytkownika**.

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
| `tools/equipment_factory/efactory/bait_more.py` | v0.2: ziarna (konopie, groch, pęczak, pellet), ciasto, skórka chleba, pędrak, jętka, chrabąszcz. Każda część budowana we własnym układzie i nakładana na drut jako bryła sztywna (punkt przebicia A, kierunek drutu D, „góra” U). |
| `tools/equipment_factory/efactory/bait_bake.py` | v0.2: bake z mastera (materiał Cycles) na lekką siatkę gry: kolor, normalne (tangent), chropowatość → ORM; nowe UV bez nakładek, „Motion” zostaje jako drugie UV. |
| `tools/equipment_factory/cad/bait_install.py` | v0.2: kopiuje wybrane GLB do `assets/models/baits/<id przynęty w grze>.glb` (+ JSON). |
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
| bait_boilie_hair | iseama #6 | boilie | Kulka 15 mm na włosie: przypon z plecionki 0,3 mm przez oczko, węzeł bezwęzłowy (7 zwojów na trzonku), włos 3,5 mm za łukiem, kulka nawiercona 1,1 mm, stoper 6 mm (v0.2: 7 mm, w poprzek). Kulka z cętkami (zaburzony woronoj) i ziarnem. | Ø 15 mm **(S)** |
| bait_bread_flake | chinu spade #10 | bread | Płatek miąższu ściśnięty na trzonku: otwarta piana (dwie skale woronoja, pory jako zagłębienia przy krawędziach komórek), postrzępiony brzeg, garby. | 10 × 4,6 × 10,5 mm **(S)** |
| bait_livebait_ukleja | livebait #2 | livebait | Ukleja z gry (model Meshy użytkownika `assets/fish/meshy/ukleja.glb`, 30 tys. tr.) przeskalowana do 90 mm i zaczepiona przez wargę: ostrze wychodzi 2,4 mm za pyskiem. Wariant przez grzbiet jest w kodzie (`"hook": "dorsal"`), ale jeszcze bez renderu. | 90 mm **(S)** |

## Przynęty v0.2

Poprawki benchmarków v0.1:
- **kukurydza**: prostszy, wyraźniej zwężony klin (czubek 24 % szerokości korony), prawie płaska korona o ostrzejszej krawędzi (r 1,2 mm), 4,0 mm grubości. W v0.1 czytała się jak dzwonek albo żelka;
- **kulka**: ciemniejsza mączka rybna (v0.1 wyglądała na łososiową pastelę); stoper 7 mm jako hantel w poprzek pętli włosa, zielony matowy (w v0.1 leżał wzdłuż Y, więc z boku wyglądał jak bursztynowa kropla);
- **czerwie**: miękki kontakt liczony dla każdego wierzchołka osobno, w 3 przejściach (w v0.1 jedna płaszczyzna na pierścień). Miara zachodzenia to teraz głębokość pod prawdziwą, spłaszczoną powierzchnią sąsiada: **0,18 mm** po kontakcie (3 czerwie) i 0,03 mm (2 pinkie). Liczba z v0.1 (0,67 mm) była liczona do 92 % okrągłego promienia sąsiada i zawyżała poprawny płaski styk.

Nowe przynęty (17 specyfikacji). Sposób budowy: `bait_more.py`, każda część we własnym układzie, nałożona na drut jako bryła sztywna.

| id | Haczyk | Gra (bait id) | Kształt i założenie | Wymiary |
|---|---|---|---|---|
| bait_dendrobena_head_twice | baitholder #4 | worm | Dendrobena przebita dwa razy przez głowę, reszta wolna. Purpurowoczerwona z jasnymi pierścieniami między segmentami, siodełko 25–32. | 82 × 4,2 mm **(S)** |
| bait_dendrobena_bunch | chinu 1/0 | (worm) | Pęczek 3 dendroben, każda przebita raz (42/50/58 % długości), różne odchylenia. Kontaktu ciał nie sprawdzam. | 72 × 4,2 mm **(S)** |
| bait_ochotka | sode #16 | ochotka | Larwa ochotki (Chironomus), jedno przebicie przez koniec głowowy (nowy sposób `head_once`), 12 segmentów, krwistoczerwona. Od 0.3.2: puszka głowowa z plamkami ocznymi, posuwki z pazurkami, rureczki analne i brzuszne, wyrostki z pędzelkami szczecinek (`bloodworm`). | 15 × 1,1 mm **(S)** |
| bait_pinkie_2 | sode #16 | (maggot) | 2 pinkie (Lucilia), różowawe, jak czerwie. | 11 × 2,3 mm **(S)** |
| bait_konopie | sode #16 | konopie | Gotowane ziarno konopi: soczewka z kilem, pęknięta od góry, biały środek w szczelinie, siateczka żyłek na łusce. Łuk w szczelinie, ostrze na wierzchu. | 4,6 × 3,9 × 3,3 mm **(S)** |
| bait_groch | chinu #10 | groch | Namoczony i ugotowany groch: nieregularna kula z wgłębieniem, znaczek (hilum) z jasną obwódką, pęknięcie skórki. | Ø 7,6 mm **(S)** |
| bait_kasza_3 | sode #12 | kasza | 3 ziarna pęczaku: jajowate, z ciemną bruzdą brzuszną, bielsze napęczniałe końce. | 5,8 × 3,9 × 3,4 mm **(S)** |
| bait_pellet_8 | iseama #6 | (brak w grze) | Miękki pellet haczykowy 8 mm: walec z zaokrągloną krawędzią, pory, ziarna mączki. | Ø 8 × 7,5 mm **(S)** |
| bait_ciasto | chinu #10 | ciasto | Kulka ciasta ulepiona na łuku: dwa spłaszczenia od palców, garby, drobinki. QA: grot na 1,16 promienia kulki (lekko wystaje), oczko daleko poza. | 10 × 8 × 10 mm **(S)** |
| bait_skorka_chleba | chinu #10 | (bread) | Rwany kawałek skórki z miąższem, przebity przez róg i zwisający pod łukiem: skórka złotobrązowa z pęcherzykami i rysami, miąższ porowaty. | 11 × 10 × 6 mm, skórka 1,3 mm **(S)** |
| bait_pedrak | baitholder #4 | pedrak | Pędrak chrabąszcza (L3): ciało zwinięte w C (255°), 3 + 10 segmentów, fałdy na grzbiecie, ciemny worek tylny, przetchlinki, pomarańczowa puszka głowowa z czarnymi żuwaczkami, 3 pary nóg. Przebity raz z boku. | 34 × 8,6 mm **(S)** |
| bait_jetka | sode #12 | jetka | Jętka (Ephemera danica): tułów, 10 segmentów odwłoka zagiętego w górę, 3 długie przysadki, pionowe skrzydła z żyłkami i plamami, małe skrzydła tylne, 6 nóg, duże oczy. Przebita przez tułów w poprzek. | ciało 20 mm, skrzydło 17 mm **(S)** |
| bait_chrabaszcz | iseama #6 | chrabaszcz | Chrabąszcz majowy (samiec): rudobrązowe pokrywy ze szwem, żeberkami i nalotem, czarne boki z białymi trójkątami, spiczaste pygidium, czarne przedplecze i głowa, czułki z 7 blaszkami, 6 nóg (golenie przednie z zębami, stopy 5-członowe). Przebity przez tułów w poprzek. | 26 mm **(S)** |
| bait_konik | chinu #10 | insect | Konik polny (Chorthippus, samica): siodłowate przedplecze z jasnymi listewkami, głowa ze skośną twarzą, duże oczy, czułki nitkowate, głaszczki, skórzaste pokrywy wzdłuż grzbietu, tylne uda maczugowate z jodełką i ciemnym kolanem, złożona goleń z kolcami, 4 mniejsze nogi. Przebity przez tułów pod przedpleczem w poprzek. | 20 mm **(S)** |
| bait_kulka_czosnkowa | iseama #6 | kulka_czosnkowa | Kulka 15 mm czosnkowa (kremowa) na włosie. | Ø 15 mm **(S)** |
| bait_kulka_plywajaca | iseama #6 | kulka_plywajaca | Pop-up 12 mm, fluo żółta, gładsza. JSON: `buoyant: true`. W wodzie zestaw jest odwrócony: kulka na górze, haczyk pod nią. Ciężarka na przyponie nie modeluję. | Ø 12 mm **(S)** |
| bait_livebait_ukleja_dorsal | livebait #2 | (livebait) | Ukleja przez grzbiet: dno łuku 2,2 mm pod grzbietem przed płetwą grzbietową, haczyk stoi na rybie, ostrze wychodzi przez grzbiet (powyżej kręgosłupa). | 90 mm **(S)** |
| bait_martwa_rybka | chinu 1/0 | martwa_rybka | Płoć z gry (model Meshy użytkownika) 80 mm przez wargi. JSON: `dead: true`, czyli gra jej nie „pływa”. | 80 mm **(S)** |

Przynęta `insect` (konik polny) z gry nie ma jeszcze modelu.

## Ruch miękkich przynęt (plan, zgodny z grą)

Każda miękka przynęta eksportuje drugie UV (glTF `TEXCOORD_1`, w Blenderze „Motion”):
- x = długość łuku od miejsca, w którym haczyk trzyma ciało (mm/100);
- y = swoboda 0..1, gdzie 0 to część trzymana przez haczyk, a 1 to wolny koniec.

Ruch w grze (0.3.3, `BaitMotion.Tick` na CPU, bez kości i bez Shader Graph; pierwotny plan był shaderem):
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

## Bake tekstur (v0.2, `efactory/bait_bake.py`)

W eksporcie wszystkie części przynęty łączą się w jedną siatkę. Owad ma ok. 40 części, a gra dostaje jeden zestaw tekstur i jeden materiał na przynętę. Potem:
1. kopia pełnej rozdzielczości (master z materiałem Cycles) zostaje do bake'u;
2. siatka gry jest decymowana do budżetu i dostaje nowe UV bez nakładek („UVMap”, smart project + pack). „Motion” zostaje jako drugie UV, więc w glTF TEXCOORD_0 to bake, a TEXCOORD_1 to ruch;
3. Cycles „selected to active” z mastera: kolor (tylko barwa rozproszona), normalne (tangent: kształt mastera i jego bump), chropowatość. Klatka 2 % rozmiaru przynęty;
4. chropowatość trafia do obrazu ORM (R = 1, G = chropowatość, B = metaliczność); materiał glTF: kolor, ORM i mapa normalnych;
5. kolor wierzchołków nie jest eksportowany po bake'u (importery mnożą COLOR_0 przez kolor tekstury). PNG 8-bitowe, kopie w `textures/` obok GLB.

Rozdzielczość: 512 px (`bake_px`), 1024 px dla skórki chleba i owadów. Bez bake'u (żywiec, części poniżej 200 tr.) zostaje stary materiał z „Col”.

**LOD1** (`<id>_lod1.glb`, te same tekstury i punkty): siatka przynęty dalej decymowana do 800 tr. (owady 1 500). Żywiec nie ma LOD1 (model ryby z gry).

**LOD0 haczyka** (`bait_hook.lod0_mesh`): teraz rura po linii środkowej drutu, a nie teselacja bryły: 8 boków, pierścień co 14° łuku, co 2,5 d na prostych, co 0,7 d przy końcach; zadziory jako ostrosłupy. 454–758 tr. (było 3,3–5,7 tys.).

## Budżety (gra, v0.2)

Trójkąty: haczyk LOD0, przynęta master, przynęta LOD0 (budżet), przynęta LOD1; rozmiar GLB LOD0 z teksturami.

| id | Gra | Haczyk | Haczyk LOD0 | Master | LOD0 | LOD1 | MB |
|---|---|---|---|---|---|---|---|
| bait_rosowka_threaded | rosowka | #4 | 738 | 43624 | 4000 | 800 | 0.64 |
| bait_maggots_3 | maggot | #16 | 454 | 27880 | 3000 | 796 | 0.68 |
| bait_corn_2 | corn | #10 | 694 | 9408 | 3000 | 800 | 0.40 |
| bait_boilie_hair | boilie | #6 | 662 | 34982 | 3499 | 798 | 0.64 |
| bait_bread_flake | bread | #10 | 470 | 50400 | 3500 | 800 | 0.98 |
| bait_livebait_ukleja | livebait | #2 | 758 | 30000 | 30000 | – | 2.69 |
| bait_dendrobena_head_twice | worm | #4 | 738 | 26728 | 4000 | 800 | 1.00 |
| bait_dendrobena_bunch | worm | 1/0 | 742 | 70564 | 8000 | 800 | 1.24 |
| bait_ochotka | ochotka | #16 | 454 | 11816 | 2600 | 800 | 0.78 |
| bait_pinkie_2 | maggot | #16 | 454 | 8928 | 2200 | 800 | 0.47 |
| bait_konopie | konopie | #16 | 454 | 2400 | 1500 | 800 | 0.37 |
| bait_groch | groch | #10 | 694 | 3456 | 1500 | 800 | 0.27 |
| bait_kasza_3 | kasza | #12 | 454 | 7200 | 1800 | 800 | 0.44 |
| bait_pellet_8 | pellet | #6 | 662 | 4480 | 1500 | 800 | 0.42 |
| bait_ciasto | ciasto | #10 | 694 | 8064 | 2500 | 800 | 0.46 |
| bait_skorka_chleba | bread | #10 | 694 | 50400 | 3000 | 800 | 1.71 |
| bait_pedrak | pedrak | #4 | 738 | 20472 | 5000 | 1500 | 1.47 |
| bait_jetka | jetka | #12 | 454 | 42208 | 5000 | 1500 | 1.25 |
| bait_chrabaszcz | chrabaszcz | #6 | 662 | 20136 | 6000 | 1500 | 1.48 |
| bait_konik | insect | #10 | 694 | 19060 | 6000 | 1500 | 1.60 |
| bait_kulka_czosnkowa | kulka_czosnkowa | #6 | 662 | 34962 | 3500 | 800 | 0.71 |
| bait_kulka_plywajaca | kulka_plywajaca | #6 | 662 | 33866 | 3500 | 800 | 0.68 |
| bait_livebait_ukleja_dorsal | livebait | #2 | 758 | 30000 | 30000 | – | 2.69 |
| bait_martwa_rybka | martwa_rybka | 1/0 | 742 | 30000 | 30000 | – | 2.87 |

Żywiec i martwa rybka to model ryby z gry bez zmian (30 tys. tr., jego własne tekstury).

## Jak uruchomić

Automatyczne QA po buildzie (exit 1, gdy coś nie przechodzi; `--sheet` robi arkusz renderów do wysłania zbiorczo):
```
python -I tools/equipment_factory/cad/bait_qa.py X:/Gra/equipment-factory-builds/bait [id...] [-v] [--sheet OUT.jpg]
```

```
bash tools/equipment_factory/cad/bait_run.sh X:/Gra/equipment-factory-builds/bait clay,mat,scale,wire 1400x1050 128
SKIP_HOOKS=1 bash tools/equipment_factory/cad/bait_run.sh X:/Gra/equipment-factory-builds/bait clay,mat 1400x1050 128 hook:hook_chinu_10_blacknickel
```

Haczyki budują się w Pythonie z build123d w ok. 1 min na wszystkie. Każda przynęta to osobne zadanie Blendera 5.3 bez okna w kolejce `heavy-queue`, ok. 1–3 min z renderami 128 próbek.

Instalacja w grze (po przejrzeniu renderów):
```
python -I tools/equipment_factory/cad/bait_install.py X:/Gra/equipment-factory-builds/bait
```

Wyjście trafia do `X:/Gra/equipment-factory-builds/bait/<id>/`:
- `renders/*.png`;
- `<id>.glb`, `<id>_lod1.glb`, `<id>.json` i `textures/*.png`;
- `stats.json`.

## v0.2: co zrobione z listy

1. Bake tekstur do GLB: **zrobione** (512/1024 px, opis wyżej).
2. Brakujące przynęty: **zrobione** wszystkie z listy (dendrobena, pinkie, ochotka, konopie, groch, kasza, ciasto, pellet, pop-up, skórka, pędrak, jętka, chrabąszcz, martwa rybka) plus kulka czosnkowa. Konik polny (`insect`): **zrobione** w 0.3.0.
3. Sposoby zakładania robaka: `head_twice` z renderem, `once` w pęczku, nowy `head_once` (ochotka). Pęczek: **zrobione**.
4. Żywiec przez grzbiet: **zrobione** (ostrze 2,2 mm pod grzbietem, nad kręgosłupem).
5. LOD1 i lżejszy LOD0 haczyka: **zrobione**.
6. Czerwie: zachodzenie 0,18 mm (nowa, uczciwsza miara). Bez soft body.
7. Kukurydza: **kształt poprawiony**. Półprzezroczystość okrywy jest tylko w Cycles (SSS); w grze jest jej wypalony kolor. Mączystego środka w miejscu przebicia nie ma.
8. Stoper kulki: **zrobione** (hantel w poprzek pętli), kolor kulki ciemniejszy.
9. `HookData.WeightG`: **czeka na decyzję użytkownika**, tabeli gry nie zmieniałem.
10. Integracja w Unity: **kod zrobiony**, zob. UNITY_INTEGRATION.md. Nie uruchomione w grze.

## Haczyki gry (v0.3, `cad/hook_series.py`)

Każdy z 176 haczyków sklepu (`data/tackle/hooks/*.tres`, generator `tools/tackle/generate_hooks.py`) ma własny model. Składa się z kształtu (`Pattern`, 16 wzorów w `specs/bait_hooks.json`), oczka (`Eye`: pierścień albo łopatka), drutu (`WireMm` przedmiotu: cienki, średni albo gruby drut serii) i wykończenia (`Finish`). Długość L pochodzi z tabeli gry jak wyżej **(G)**, proporcje wzoru **(S)**.

| Wzór | Czym się różni |
|---|---|
| round | zwykły okrągły łuk, proste ostrze |
| sproat | głęboki łuk paraboliczny, ostrze równoległe do trzonka |
| crystal | kanciaste kolano, płaskie dno (`bend_square` 5) |
| limerick | łuk najostrzejszy tuż za ostrzem (`bend_tilt` 0,9) |
| aberdeen | długi trzonek z cienkiego drutu, szeroki okrągły łuk |
| kirbed | ostrze odgięte w bok o 16° |
| octopus | krótki trzonek, wielki łuk, oczko odgięte do tyłu (−40°) |
| circle | ostrze zawinięte do środka o 66° (74° dawało niepoprawną bryłę dla 1/0) |
| wide_gape | bardzo szeroki łuk (0,6 L), ostrze podgięte |
| curved_shank | trzonek wygięty ku ostrzu, oczko podgięte |
| worm_offset | podwójne załamanie trzonka pod oczkiem (`crank` 0,15 L) |

Wykończenia **(S)** to w glTF trzy wartości: liniowy kolor bazowy, metaliczność i chropowatość:
- nikiel, czarny nikiel, brąz, złoto;
- lakier czerwony, niebieski i zielony;
- cyna (satyna), teflon (mat);
- kamuflaż: oliwkowo-brązowe plamy szerokie na kilka średnic drutu, zapisane w COLOR_0.

Model w grze to rura po linii środkowej drutu: 10 boków, pierścień co 7° łuku. Przekroje są te same co w bryle: spłaszczony łuk, łopatka, szpic, a zadziory jako ostrosłupy. Bryła B-rep służy tylko do sprawdzenia poprawności i masy.

## Na następną wersję (v0.4)

1. ~~Konik polny (`insect`)~~: zrobione (przynęty 0.3.0).
2. ~~Ruch z TEXCOORD_1 w Unity i amplituda z `BaitWear.Appeal`~~: zrobione w 0.3.3 na CPU (`BaitMotion.Tick`), nie w Shader Graph.
3. ~~Przynęta dopasowana do linii drutu haczyka z ekwipunku~~: zrobione w 0.3.3 (`BaitMotion.Fit`: przekształcenie oczko → kolano → grot, wolne części sztywno za `BaitHeld`; kulki na włosie bez zmian). Linia drutu to trzy punkty, więc na mocno zakrzywionym łuku przeszycie leży przy drucie, a nie dokładnie na nim.
4. ~~Jętka: węższe, bardziej trójkątne skrzydła (0.3.0); przezroczystość w grze~~: zrobione w 0.3.1 (specyfikacja `translucent`, alfa wypalana z koloru, materiał BLEND).
5. ~~Chrabąszcz: matowe pokrywy z włoskami (0.3.0), geometryczne włoski na przedpleczu~~: zrobione w 0.3.3 (geometria w renderach, wypalone w mapy gry).
6. ~~Ochotka: puszka głowowa i posuwki~~: zrobione w 0.3.2 (`bait_more.bloodworm_parts`).
7. ~~Miąższ skórki chleba i płatka: pory jako mapa~~: zrobione w 0.3.3 (gładka bryła do gry, pory tylko w masterze bake'u, `bake_depth_mm`).
8. ~~Pęczek robaków: kontakt między ciałami~~: zrobione w 0.3.3 (`_relax_bunch` + `_squash`, 0,26 mm zostaje).
9. ~~Widoczne wygięcie zużytego haczyka (etap C)~~: zrobione w hook_series 0.4.0 (blend shape „open”, waga z `Profile.HookBent`). Przynęta na łuku nie idzie za rozgięciem: zostaje przy `BendBottom` nowego haczyka.
