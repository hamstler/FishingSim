# Katalog modeli 3D Fishfold

Stan na 2026-12-09, gałąź od `graphics-overhaul`. Katalog obejmuje wędkarstwo słodkowodne bez muchowego i morskiego. Opisuje modele, których gra potrzebuje, i najtańszą drogę do każdego z nich. Wszystkie opisy są oryginalne. Wzorują się na **typach** sprzętu, nigdy na konkretnych produktach ani znakach towarowych. Marki w grze są wymyślone (Ostoja, Kaminari, Borealis, Ironwood, Hokuto, Fjordline, Loirette, Nordvik, Saimaa Craft, Kawase, Bayou Bill, Vistula, Kraken, Glasswater).

Tabela zbiorcza do sortowania: [katalog_modeli/katalog.csv](katalog_modeli/katalog.csv). Jeden wiersz to jeden model bazowy.

Wędki i kołowrotki budujemy we własnej fabryce proceduralnej (**Project Precision**, decyzja użytkownika z 2026-12-09). Szczegółowe specyfikacje są w [FishingEquipmentFactory/](FishingEquipmentFactory/). W tym katalogu są tylko ich streszczenia i miejsce w całości.

---

## 0. Legenda i założenia

### Priorytety
| Kod | Znaczenie |
|---|---|
| **P0** | Bez tego metoda nie działa albo gracz widzi to stale (w ręce, w wodzie przed nim). |
| **P1** | Duży wybór w sklepie, widoczne na stanowisku. Następne po P0. |
| **P2** | Uzupełnia klimat i realizm, widoczne od czasu do czasu. |
| **P3** | Ozdobne albo zależne od funkcji, której gra jeszcze nie ma (zima, silnik, namiot nocny). |

### Drogi wykonania (od najtańszej)
| Kod | Droga | Koszt |
|---|---|---|
| **PROC** | Geometria w kodzie gry w czasie działania. Unity: `MeshKit` (rury, bryły, czworokąty), tak jak dziś spławik, śruciny i haczyk w `FloatRig`. W Godot był do tego pełny generator przynęt, `LureMesh`/`LureModels`/`LurePainter`. Jest w historii git: `git show e991450^:LEGACY/src/Fishing/LureMesh.cs`, `LureModels.cs` (795 linii), `Graphics/LurePainter.cs`. | 0 zł, czas programisty |
| **FAB** | Fabryka Project Precision: Blender headless (bpy/bmesh, Cycles) z parametrów JSON → high-poly, LOD-y, wypalone mapy, `.glb`. Dla wędek i kołowrotków oraz innych precyzyjnych części metalowych. | 0 zł, czas maszyny (kolejka `heavy-queue`) |
| **CAD** | Parametryczny CAD (B-rep): **build123d 0.14** (na OpenCascade) w venv projektu `X:/Gra/FishingSim/build/venv`, **FreeCAD 26.3** bez okna (`freecadcmd -c`). Skrypt Pythona z wymiarami w mm, dokładne obroty, przeciągnięcia, booleany, zaokrąglenia, gwinty, eksport GLB (`export_gltf`) i STEP. Dla twardych, wymiarowych brył: spławiki, ciężarki, krętliki, agrafki, koszyki, okucia, obudowy elektroniki, skrzynki, ramy. Ten sam skrypt zapisuje też profil (punkty tokarki) dla PROC w grze. | 0 zł, czas programisty; budowa części w ułamku sekundy |
| **BAZA** | Jeden model bazowy (FAB, Meshy albo CC0) plus warianty parametryczne: skala osi, kolor, materiał, wymienne części. | koszt jednej bazy |
| **CC0** | Poly Haven, ambientCG (materiały), Quaternius. Tylko licencja CC0. Każdą paczkę sprawdzić przed pobraniem i wpisać do CREDITS. | 0 zł |
| **MESHY** | Image/text-to-3D na koncie użytkownika (dziś ok. 11 kredytów: **nic nie generujemy bez zgody**). | kredyty, patrz niżej |
| **GRAFIK** | Zamówienie u freelancera. Tylko tam, gdzie nic tańszego nie daje jakości (rig zwierząt z animacją). | zł, patrz niżej |

### Droga CAD: pomiar z 2026-12-09
Próba w build123d: cztery części drobnicy z parametrów, wynik w GLB.

| Część | Wymiary (P) | Budowa | GLB przy linear/angular deflection 0,02/0,2 mm·rad → 0,05/0,35 → 0,2/0,6 |
|---|---|---|---|
| Waggler z korpusem 250 mm | korpus Ø 14 × 60 mm, antenka Ø 4 mm, oczko | 0,07 s | 11 930 → 4 232 → 1 636 trójkątów |
| Oliwka przelotowa 20 g (ołów) | 13,4 × 18,8 mm z wymiaru masy, przelot Ø 1,8 mm | 0,03 s | 1 156 → 458 → 254 |
| Krętlik baryłkowy z dwoma kółkami | 16 × 4,9 mm, drut 0,7 mm | 0,06 s | 20 156 → 6 620 → 2 188 |
| Method feeder z 6 żebrami i tulejką | 58 × 32 × 13 mm | 0,02 s | 800 (bryły płaskie) |

Wnioski:
- **Dokładność wymiarów** jest pełna, a czas budowy pomijalny. GLB jest w metrach.
- **Siatkowanie trzeba dobrać do klasy budżetu.** Krętlik w klasie D (40–600) wymaga własnego niskiego toru kółek albo decymacji; spławik i oliwka mieszczą się w W/B już przy 0,2/0,6.
- **Eksport daje jeden prymityw na każdą ścianę B-rep** (waggler: 10), bez materiałów, z UV z parametryzacji ścian. Potrzebny jest więc krok scalający: Blender w kolejce albo import w Unity. Ten krok scala ściany według materiału (korpus, antenka, oczko), nadaje materiał z TS-* i robi LOD-y.
- Najlepszy podział ról: **CAD jako jedno źródło wymiarów.** Skrypt rodziny daje (a) GLB do studia sklepu i bliskich ujęć oraz (b) profil/parametry dla PROC w grze. W wodzie, w setkach kopii, zostaje lekka bryła z `MeshKit`.

### Założenia kosztowe (do sprawdzenia przed decyzją: ceny się zmieniają)
- **Meshy.** Image-to-3D z teksturą PBR (meshy-6) kosztuje 30 kr. Smart topology (meshy-t2) z teksturą: 15 kr. Obraz koncepcyjny: 3–9 kr. Remesh: 5 kr. Zwykle trzeba 2 prób na model, więc liczę **ok. 60 kr na przyjęty model** (40 kr przy smart topology). Przelicznik: plan Pro to ok. 1000 kr miesięcznie za ok. 20 USD, czyli **1 kr ≈ 0,08 zł**. Cennik: docs.meshy.ai/en/api/pricing.
- **Grafik (rynek PL, szacunek).**
  - Drobny prop low-poly z PBR: 150–300 zł.
  - Średni prop: 300–700 zł.
  - Złożony mechanizm z rozdzielonymi częściami: 1200–2500 zł.
  - Zwierzę z rigiem i 4–6 animacjami: 1500–4000 zł.
  - Łódź: 1500–3000 zł.

### Klasy budżetu geometrii (trójkąty)
| Klasa | Gdzie widać | LOD0 | Kolejne LOD |
|---|---|---|---|
| **H** (hero) | W ręce, 0,3–0,8 m od kamery. Studio sklepu, ekwipunek, panel ryby. | wędka 40–120 tys. (w tym blank 6–12 tys.), kołowrotek 80–200 tys. | LOD1 50 %, LOD2 15 %, LOD3 3 % |
| **B** (bliski) | Przynęta i spławik w studiu i pod wodą, akcesoria w zasięgu ręki. | 1–8 tys. | 30 % / 8 % |
| **W** (w wodzie / na stanowisku) | 2–30 m od kamery. | 0,2–15 tys. | 25 % / 5 % |
| **D** (drobnica) | Elementy kilkumilimetrowe. Widać je tylko w studiu. | 40–600 | jeden poziom albo wyłączenie poza 3 m |
| **Ś** (świat) | Rośliny, zwierzęta, budynki. | kępa 0,5–5 tys., drzewo 15–65 tys., zwierzę 5–25 tys., budynek: jak dziś | LOD jak `Forest`/`ModelLibrary` |

### Tekstury: wspólne zestawy zamiast map dla każdego modelu
| Zestaw | Zawartość | Rozdzielczość | Używa |
|---|---|---|---|
| **TS-METAL** | chrom, nikiel czarny, mosiądz, miedź, stal szczotkowana, aluminium anodowane (kolor z parametru), tytan, PVD. Maski roughness i anizotropii, mikrorysy. | 2048 (trim sheet) | kołowrotki, okucia, krętliki, kotwiczki, podbieraki, rod pody |
| **TS-POLIMER** | plastik mat i połysk, guma, EVA (pory), korek naturalny i kompozytowy, karbon (splot 3K, UD, forged), lakier z brokatem | 2048 | wędki, rękojeści, pudełka, wiadra, spławiki |
| **TS-TKANINA** | siatka bezwęzłowa i gumowana (alfa), nylon ripstop, płótno, neopren, sznur | 2048 | podbieraki, siatki, torby, parasol, namiot, wodery |
| **Atlas drobnicy** | bez tekstur: kolor wierzchołka plus wspólny materiał (ołów, mosiądz, plastik fluo, guma). Wspólna mapa detalu normalnych 512. | — | śruciny, ciężarki, stopery, koraliki, haczyki |
| **Malowane w kodzie** | `LurePainter` (Godot: skóry przynęt z foliami, kropkami i paskami, BC-kompresja) i etykiety opakowań | 512–1024 | przynęty, szpule żyłek, worki zanęty |

Modele CC0 i Meshy zachowują własne tekstury (Meshy daje 2K–4K kolor, normal, ORM), jak dziś w `assets/models`.

### Jednostki, osie i punkty
- Wymiary podaję w mm albo cm.
- Pivot modelu leży w punkcie roboczym: oko krętlika, oczko haczyka, ucho spławika, stopka kołowrotka.
- Osie Unity: +Y w górę, +Z w przód (wzdłuż żyłki, od wędkarza).
- Punkty montażowe wędek i kołowrotków to standard fabryki (§15 Project Precision): `ReelMount`, `GripPoint`, `RodTip`, `LineGuidePoints`, `RodRoot`, `RodBendReference`; `ReelFoot`, `ReelRoot`, `HandlePivot`, `RotorPivot`, `SpoolPivot`, `BailPivot`, `LineExitPoint`, `DragPivot`.

### Oznaczenia wymiarów
- **(S)** szacunek z typowych wymiarów rynkowych danego typu sprzętu. Nie jest to dana z konkretnego produktu.
- **(O)** wartość obliczona, np. średnica śruciny z masy i gęstości ołowiu 11,34 g/cm³.
- **(G)** wartość wzięta z danych gry (`StreamingAssets/data/tackle`).
- **(P)** wartość dobrana proceduralnie (projekt własny).

---

## 1. Co gra już ma

### 1.1 Dane sprzętu (`unity/Assets/StreamingAssets/data/tackle`)
| Folder | Rekordów | Model 3D w grze |
|---|---|---|
| rods | 81 (12 serii × 3 długości, plus starsze) | 12 modeli Meshy w `assets/models/rods` (58–120 tys. trójkątów, 4K). Długość zmienia `ApplyLength`. |
| reels | 87 | 6 modeli Meshy w `assets/models/reels` (0,54–0,8 mln trójkątów, 4K, części Body/Rotor/Bail/Crank). Rozmiary 1000–12000 robi `ReelSizes` z jednej bryły na serię. |
| baits | 191: ok. 175 sztucznych (`l_*`), 16 naturalnych | **Brak modelu 3D przynęty w Unity.** Logikę ruchu liczy `LureMotion`, sklep pokazuje zdjęcia ikon z Godota (`assets/icons/lure_*_v9.png`, 214 plików). Generator Godota jest do przeniesienia. |
| lines | 55 (26 mono, 24 plecionki, 5 fluoro) | Żyłka jako wstęga `LineRibbon` i nawój na szpuli modelu. Brak modelu szpuli sklepowej. |
| hooks | 17 (#24 .. 4/0) | Haczyk z `MeshKit` w `FloatRig` (prosty). Brak kotwiczek i haków karpiowych. |
| leaders | 6 | Brak modelu (przypon rysowany jak żyłka). |
| landingnets / keepnets | 3 / 3 | Meshy `tackle/landing_net` (60 tys.) i `tackle/keepnet` (60 tys.), po jednym modelu na wszystkie. |
| accessories | 16 (echosonda, krętlik, krzesełko, latarka czołowa, łopata, okulary polaryzacyjne, osełka, podpórka, podrywka, siatka na owady, smalec, świetlik, wiadro, wodery, wypychacz, garnek) | Część jako props (łopata, siatka na owady, podrywka, garnek). Echosonda tylko w HUD. Reszta bez modelu. |

### 1.2 Modele w `assets/models`
| Grupa | Modele (trójkąty) | Jakość | Uwagi |
|---|---|---|---|
| tackle (Meshy) | float_waggler, float_stick, float_slider (po 20 tys.); feeder_cage, feeder_method (20 tys.); keepnet, landing_net, rodpod_bell (60 tys.); rodrest_fork (30 tys.) | dobra sylwetka, tekstury Meshy | W grze działają tylko waggler i koszyk. Stick, przelotowy i method czekają. 20 tys. na spławik to dużo jak na obiekt w wodzie. |
| rods (Meshy) | 12 serii (spin/float/feeder/carp × 3 marki) | sylwetka dobra, przelotki i omotki zlane w bryłę | Do zastąpienia przez FAB (Project Precision). |
| reels (Meshy) | 6 (small/medium Hokuto, small Fjordline, 2 × wolny bieg, big Ironwood) | ładne z daleka, z bliska zlane detale | Rotor, kabłąk i korbka wycięte skryptem `meshy_rod_split.py`. Do zastąpienia przez FAB. |
| props (Meshy) | 75 modeli: łódź, wiosło, kotwica, plecak, krzesło, namiot, wiadro zanętowe, pudełko, puszka na robaki, termos, waga wisząca, podrywka, siatka na owady, czapla, łabędź, krzyżówka, boja i inne | dobra, 20–150 tys. | Zostają. |
| CC0 Poly Haven | ok. 50 (pnie, kamienie, mech, paproć, pokrzywa, nóż do ryb, kapelusz, kamizelka ratunkowa, lornetka, latarnie, kosze, beczki, stołki, wiadra, drabina) | bardzo dobra | Zostają. |
| plants / trees | 13 roślin (brzoza, trzcina, dereń, bez, leszczyna, jałowiec, klon, dąb, sosna, róża, jarzębina, świerk, wierzba) i 5 drzew starszej wersji | dobra | Trzcina z własnego generatora (`fe0fa95`). |
| buildings (Meshy) | 15 | „1:1 Meshy” (0,45–1 mln) | Zostają. |
| anglers | 3 wędkarzy z animacją zwijania | dobra | Zostają. |
| ryby | 66 gatunków Meshy (`assets/fish/meshy`) | dobra | Braki w §11.5. |

---

## 2. Wędki (FAB, Project Precision)

Wspólna architektura opisana w [FishingEquipmentFactory/ROD_GENERATOR_SPEC.md](FishingEquipmentFactory/ROD_GENERATOR_SPEC.md):
- **blank**: profil średnicy wzdłuż długości, sekcje i łączenia;
- **przelotki** z biblioteki typów: ramka, wkład ceramiczny, stopki;
- **omotki** z lakierem;
- **rękojeść** (korek, EVA, guma, dzielona albo pełna);
- **uchwyt kołowrotka**: korpus, gwint, nakrętka, kaptury;
- **szczytówka** (pełna, tubular, wymienna feederowa);
- **oznaczenia** (kalkomania na krzywiźnie blanku);
- **punkty montażowe**.

Gięcie w grze zostaje przy `RodBendModel`/`SetJointAngles`. Fabryka eksportuje blank pocięty na 10 segmentów stawowych, jak dziś `meshy_rod_split.py`. Przelotki są dziećmi segmentów, więc idą za ugięciem.

Wspólne dla wszystkich profili:
- **Materiały:** blank karbon UD pod lakierem (clear coat 0,6–1, roughness 0,08–0,25) albo karbon tkany 3K na dolniku. Przelotki: ramka stal nierdzewna lub tytan (metal 1, roughness 0,25–0,4, anizotropia wzdłuż drutu), wkład ceramiczny (szary SiC lub biały Al₂O₃, roughness 0,15, bez metalu). Omotki: nić poliestrowa pod epoksydem. Korek: pory z normal i height. EVA: drobne pory, roughness 0,7.
- **Ruchome:** blank gnie się przez stawy. Na uchwycie ruchoma jest nakrętka, która obraca się i przesuwa po gwincie. W teleskopach składane sekcje.
- **Budżet:** klasa H. LOD0 40–80 tys., w tym przelotka z omotką 1,5–4 tys. Z odległości ponad 5 m (wędki innych wędkarzy, rod pod) LOD2: 3–6 tys.
- **Tekstury:** TS-POLIMER i TS-METAL. Własna jest tylko kalkomania (1024×128, malowana w kodzie z nazwą marki i serii).
- **Warianty bez nowego modelu:** długość (przeskalowanie sekcji, `ApplyLength`), moc (średnice blanku), akcja (rozkład zwężenia), kolor blanku i omotek, materiał rękojeści, typ uchwytu, liczba przelotek. **Jedna konfiguracja JSON daje jeden produkt w sklepie.**

| Profil | Metoda w grze | Długość / sekcje (S) | Ciężar / moc (S) | Konstrukcja (S) | Prio | Stan |
|---|---|---|---|---|---|---|
| Spinning UL / L / ML / M / MH / H / XH | Spinning | 1,80–3,30 m, 2 sekcje (krótkie 1) | UL 0,5–5 g … XH 40–120 g | Dolnik 9–15 mm, szczyt 1,4–2,6 mm. 7–10 przelotek (typ K, wysoka stopka na dolniku), pierwsza 16–30 mm. Rękojeść dzielona lub pełna, korek albo EVA, uchwyt rurowy 16–18 mm. Akcje XF/F/MF/M/S. | P0 (benchmark 270 cm, 10–30 g, Fast) | 3 serie Meshy |
| Casting (pod multiplikator) | Spinning z multiplikatorem | 1,90–2,40 m, 1–2 sekcje | 7–60 g | Uchwyt ze spustem pod palec, przelotki nad blankiem, małe i liczne (9–12), pierwsza 10–16 mm. | P1 | brak |
| Teleskop spinningowo-uniwersalny | Spinning, spławik | 1,80–3,60 m, 4–7 sekcji | 10–40 g | Przelotki na blankach sekcji, gruby dolnik 14–18 mm, nakrętka-zaślepka dolnika. | P2 | brak |
| Bolonka | Spławik rzeczny i jeziorny | 4–8 m teleskop | 5–25 g | Przelotki na wysokich nóżkach (na pierwszych sekcjach przesuwne), cienka szczytówka pełna, uchwyt skręcany. | P1 | brak |
| Match (odległościowa) | Spławik (waggler, przelotowy) | 3,9–4,5 m, 3 sekcje | 5–25 g | Liczne małe przelotki (12–16) na wysokich stopkach, długa rękojeść korkowa, uchwyt pierścieniowy. | P1 | 3 serie „float” Meshy (bliżej match) |
| Tyczka i bat | Spławik bez kołowrotka | bat 3–8 m teleskop; tyczka 5–13 m wsuwana | — | Brak przelotek i uchwytu. Bat: łącznik żyłki na szczycie. Tyczka: topset z amortyzatorem gumowym (guma przez wylot w szczycie) i rolka-podpórka tyczki (osobny model, §9). | P2 | brak (gra nie ma metody bez kołowrotka: wymaga logiki) |
| Feeder | Grunt z koszykiem | 3,0–4,2 m, 3 sekcje + 2–4 szczytówki | 40–150 g | Szczytówki wymienne, kolorowe końcówki (1–4 oz: kolor oznacza sztywność), przelotki niskie dwustopkowe. | P0 | 3 serie Meshy |
| Picker | Grunt lekki | 2,4–3,0 m | 10–40 g | Jak feeder, krótszy, 2 szczytówki. | P1 | brak (profil feedera, krótszy) |
| Method feeder | Method | 3,0–3,6 m | 30–80 g | Mocniejsza dolna część, 2 szczytówki. | P1 | brak |
| Karpiowa | Karpiowe (grunt) | 3,0–3,9 m, 2 sekcje | 2,75–3,5 lb | Pierwsza przelotka 40–50 mm, 5–6 przelotek jednostopkowych, rękojeść skrócona (korek lub EVA pierścieniowo), uchwyt śrubowy. | P0 | 3 serie Meshy |
| Spod i marker | Nęcenie rakietą, sondowanie dna | 3,6–3,9 m | 4,5–5,5 lb | Jak karpiowa, sztywniejsza, często z oznaczeniem metrów na dolniku. | P2 | brak |
| Sumowa | Sum (grunt, spławik sumowy) | 2,4–3,3 m, 2 sekcje | 100–600 g | Pełny dolnik (włókno szklane / kompozyt), przelotki rolkowe albo ciężkie, długi dolnik EVA, ciężki uchwyt śrubowy. | P1 | brak (cięższe użycie modelu carp) |
| Podlodowa | — | 0,4–0,8 m | — | Mini rękojeść z pianki, czasem z kołowrotkiem bębenkowym. **Tylko jeśli gra dostanie zimę i lód: dziś nie ma takiej metody.** | P3 | brak |

Poza zakresem tego katalogu (fabryka może je kiedyś zrobić): muchowe i morskie, w tym surfcasting.

**Liczby:** 13 profili (12 w zakresie + podlodowy odłożony), biblioteka komponentów ok. 30 części (6 typów przelotek, 5 uchwytów, 6 rękojeści, 4 typy szczytówek, dolniki, łączenia). Cel w sklepie: **ok. 200 wędek** (profil × 3–4 długości × 2–3 moce × wykończenia). Koszt: **0 zł, 0 kr**.

---

## 3. Kołowrotki (FAB, Project Precision)

Architektura w [FishingEquipmentFactory/REEL_GENERATOR_SPEC.md](FishingEquipmentFactory/REEL_GENERATOR_SPEC.md). Każda kategoria ma własną budowę mechaniczną. **Nie skalujemy jednej bryły.** Rozmiary w obrębie architektury robi tabela wymiarów (jak dziś `ReelSizes`): średnica i długość szpuli, skok oscylacji, ramię korbki, gałka.

Ruchome części kołowrotka o stałej szpuli i ich osie:
- korbka: oś piasty, poprzecznie do osi szpuli;
- gałka: własna oś;
- rotor: oś szpuli, przełożenie zgodne z danymi, np. 5,2:1 to 5,2 obrotu rotora na obrót korbki;
- szpula: ruch posuwisto-zwrotny wzdłuż osi, skok (S) 14–35 mm zależnie od rozmiaru;
- kabłąk: zawias, oś przez oba końce drutu, ok. 150–160°;
- rolka prowadząca: własna oś, obrót od przesuwu żyłki;
- pokrętło hamulca: obrót, oddawanie żyłki = obrót szpuli;
- przełącznik blokady wstecznej;
- dźwignia wolnego biegu.

Pozostałe wspólne ustalenia:
- **Materiały.** Korpus: kompozyt grafitowy (lakier satynowy, roughness 0,35–0,5) albo aluminium malowane proszkowo. Szpula: aluminium anodowane z frezowaniami i polerowaną krawędzią. Kabłąk: stal nierdzewna lub tytan. Rolka: stal, czasem wkład ceramiczny. Gałka: EVA, guma albo korek. Pokrętła: radełkowanie geometryczne.
- **Budżet.** Klasa H, LOD0 80–200 tys. (dzisiejsze Meshy 0,54–0,8 mln). Nawój żyłki to osobna siatka plus shader krzyżowego nawoju (wypalony z geometrii high-poly, §8.4 PP).
- **Tekstury.** TS-METAL i TS-POLIMER plus własna mapa 2048 na oznaczenia i dekor korpusu (marka, rozmiar, pojemność szpuli).
- **Warianty bez nowego modelu.** Rozmiar (tabela), kolory anodowania i korpusu, typ gałki, pojedyncza lub podwójna korbka, szpula płytka lub głęboka, zużycie.

| Architektura | Metoda | Rozmiary | Wymiary 3000 (S) | Specyficzne części | Prio | Stan |
|---|---|---|---|---|---|---|
| Przedni hamulec (spinning, feeder, match) | Spinning, spławik, feeder | 500–6000 | Szpula Ø 46–50 mm, długość nawoju 16–19 mm, stopka ok. 60 × 18 mm, wysokość od stopki do osi 70–95 mm (benchmark fabryki: 75), masa 220–280 g | Pokrętło hamulca na szpuli, szpula płytka (match) / standard / głęboka | **P0 (benchmark 3000, 5,2:1)** | 3 modele Meshy |
| Tylny hamulec | Spławik, grunt | 1000–5000 | Jak wyżej, krótsza szpula | Pokrętło z tyłu korpusu, szpula bez pokrętła | P2 | brak |
| Wolny bieg | Karpiowe, feeder, sum | 4000–8000 | Szpula Ø 55–60 mm | Dźwignia na tyle korpusu, drugie pokrętło regulacji wolnego biegu | P0 | 2 Meshy (`baitrunner_*`: nazwa danych; w grze pisać „wolny bieg”) |
| Big pit | Karpiowe dalekie | 10000–14000 | Szpula Ø 65–72 mm, długa (stożkowa) 28–35 mm, skok 30–35 mm | Duża szpula long-cast, wolny korpus, składana korbka z dużą gałką | P1 | brak (Big Ironwood bliski) |
| Multiplikator niskoprofilowy (baitcaster) | Spinning (casting) | 100–300 | Szpula Ø 32–36 mm poprzecznie | Szpula w poprzek, prowadnik żyłki (level wind, ruch posuwisty po ślimaku), hamulec gwiazdowy, przycisk sprzęgła pod kciuk, pokrętło hamulca odśrodkowego lub magnetycznego, korbka podwójna z płaskimi gałkami | P1 | brak |
| Multiplikator okrągły | Sum, spławik sumowy | 5000–7000 | Szpula Ø 45–55 mm | Okrągłe boczne pokrywy, klips przycisku, często bez level wind, gałka power | P2 | brak |
| Bębenek podlodowy | Podlodowa | — | Ø 50–65 mm | Szpula otwarta z hamulcem tarczowym | P3 | brak |

Poza zakresem: kołowrotki muchowe i morskie (fabryka obsługuje je dopiero na życzenie).

**Liczby:** 6 architektur (+1 odłożona), biblioteka mikrodetali (śruby, radełka, łożyska, sprężyny kabłąka). Cel w sklepie: **ok. 150 kołowrotków**. Koszt: **0 zł, 0 kr**.

---

## 4. Żyłki, plecionki, przypony

| Model | Metoda | Wymiary (S) | Materiały / PBR | Ruchome | Trójkąty | Tekstury | Warianty | Droga | Prio | Stan |
|---|---|---|---|---|---|---|---|---|---|---|
| Szpula sklepowa żyłki | Sklep, ekwipunek | Kołnierze Ø 60–90 mm, rdzeń Ø 30–45 mm, szer. 18–30 mm (150–300 m) | Szpula z plastiku (połysk), nawój: żyłka przezroczysta (transmisja 0,7, IOR 1,52) / plecionka mat z mikrosplotem / fluoro bardzo przejrzyste | — | B: 1,5–3 tys. | etykieta z kodu 512×128 | Średnica, kolor (`LineColor` G), rodzaj (mono, plecionka 4/8/12-splot, fluoro), długość nawoju (grubość warstwy) | PROC (tokarka + shader nawoju) | P1 | brak (ikona malowana) |
| Nawój na szpuli kołowrotka | Zawsze w ręce | Wypełnienie 0,62–1 rdzenia (`SetSpoolFill`) | Jak wyżej, krzyżowy nawój z kątem skoku | Średnica nawoju zmienia się z wydaną żyłką | część kołowrotka | maska shadera | jak wyżej | FAB/PROC | P0 | jest (powłoka nawoju Meshy, uproszczona) |
| Przypon fluoro lub mono gotowy (na kartoniku) | Spławik, grunt | Karta 40 × 100 mm, 10 przyponów 30–100 cm | Karton mat, haczyki z generatora | — | B: 800 | kod | Długość, średnica, rozmiar haczyka | PROC | P2 | brak |
| Przypon stalowy 1×7 / 7×7 | Spinning na szczupaka | 15–40 cm, Ø 0,25–0,6 mm, tulejki zaciskowe 1,5–3 mm, krętlik + agrafka | Stal szara mat, linka skręcona (normal), tulejka mosiężna | Wygina się jak żyłka (wstęga) | D: wstęga + 200 | — | Długość, nośność, kolor (stal, czarny nylonowany) | PROC | P1 | dane jest, model brak |
| Przypon wolframowy | Spinning | 15–30 cm, Ø 0,3–0,5 mm | Ciemnoszary, plecionka miękka (mocniejsza tekstura splotu) | jak wyżej | D | — | jak wyżej | PROC | P1 | brak |
| Przypon tytanowy (sztywny drut) | Spinning | 15–30 cm, Ø 0,3–0,5 mm | Jasnoszary drut, lekko sprężysty | sztywny odcinek | D | — | jak wyżej | PROC | P2 | brak |
| Przypon z plecionki powlekanej (karpiowy) | Karpiowe | 15–30 cm | Mat zewnętrznie, odarta z powłoki końcówka przy haczyku (włókna) | wstęga | D | — | Kolor (piasek, zieleń, brąz) | PROC | P2 | brak |
| Strzałówka, leadcore, przypon strzałowy | Karpiowe, feeder dalekie | 5–10 m | Plecionka z rdzeniem ołowianym (gruba, mat) | wstęga | — | — | Kolor | PROC | P3 | brak |

Istniejące przypony w danych: jedwab z drutem, jelito, mosiądz, stal, włosie i „bez przyponu”. Są historyczne. Proponuję zostawić je w lore i dodać współczesne powyżej (wymaga to decyzji o danych).

**Liczby:** 6 generatorów. Sklep: 55 → ok. 120 żyłek i ok. 30 przyponów. Koszt: 0 zł.

---

## 5. Drobnica terminalna

Droga: **CAD + PROC.** Każda rodzina ma jeden skrypt build123d (`tools/equipment_factory/cad/<rodzina>.py`, do napisania) z tablicą rozmiarów w mm. Daje on:
- GLB do studia, sklepu i bliskich ujęć (klasa B), po kroku scalania i LOD-ach;
- profil i parametry dla gry, gdzie ta sama bryła powstaje lekko z `MeshKit` (tokarka, rury, kule plus kolor wierzchołka), jak dziś śruciny i haczyk w `FloatRig` (klasy W i D).

Jeden skrypt na rodzinę, a parametry (masa, średnica, kolor) dają setki pozycji w sklepie bez nowego modelu. Meshy nie ma tu sensu: 20 tys. trójkątów na spławik to ok. 40 razy za dużo, a kształty są czysto obrotowe i wymiarowe. Pomiar drogi CAD jest w §0.

Szacunek pracy (czas agenta, 0 zł):
- skrypt rodziny spławików z 18 profilami: 4–6 h;
- ciężarki (15): 3–4 h;
- koszyki (8): 4–6 h, siatka koszyka jako prawdziwe pręty w B, w grze alfa;
- łączniki (21): 6–8 h, krętliki, agrafki i kółka z drutu po ścieżce;
- wspólny krok scalania i LOD-ów w Blenderze: 3–4 h jednorazowo.

Razem ok. 20–28 h zamiast ok. 3700 kr Meshy (62 modele × 60 kr ≈ 300 zł), przy lepszej dokładności i budżecie.

### 5.1 Spławiki (generator profilu: tokarka + antenka + kil/drucik + oczka)
Wszystkie spławiki mają wspólne cechy:
- **Materiały:** balsa lub pianka lakierowana (połysk, clear coat 0,8), antenka z tworzywa lub tuby (kolor fluo z lekką emisją 0,05 o zmierzchu), pióro (drobne prążki w normalu), plastik przezroczysty (transmisja) w kulkach.
- **Ruchome:** brak części, cały spławik reaguje na fizykę (`Bobber`).
- **Budżet:** W 300–800, B (studio) 1,5–3 tys.
- **Warianty:** długość, wyporność w g, kolory antenki (pomarańcz, czerwony, żółty, czarny, zielony fluo), kolor korpusu.

| Model | Metoda | Wymiary (S) | Wyporność (S) | Konstrukcja | Prio | Stan |
|---|---|---|---|---|---|---|
| Waggler prosty (z trzonka) | Spławik jeziorny | 15–35 cm, Ø 4–8 mm | 2–12 g | Mocowanie tylko dołem (oczko z krętlikiem lub adapter) | P0 | Meshy (20 tys.) + `BuildBobber` |
| Waggler z korpusem | Spławik dalszy | 18–35 cm, korpus Ø 10–20 mm | 4–20 g | Korpus w dolnej 1/3, cienka antenka | P0 | brak |
| Waggler obciążony (loaded) | Spławik dalszy | jak wyżej | 4–20 g + wbudowane | Mosiężny ciężarek w spodzie (widoczny pierścień) | P1 | brak |
| Pellet waggler | Karpiowe płytko | 6–10 cm, krępy, gruby korpus | 4–15 g | Gruba krótka antenka | P2 | brak |
| Sztyftowy (stick) | Spławik rzeczny | 12–20 cm | 0,5–3 g | Mocowany na 2–3 gumkach. Trzonek z ciężkiego drewna lub drutu, lekka czubek z balsy. | P1 | Meshy (niewykorzystany) |
| Avon (rzeczny) | Rzeka | 12–22 cm | 1–6 g | Korpus w górnej części, długa drut-stopka | P2 | brak |
| Bolończyk (kropla na drucie) | Bolonka | 15–30 cm | 2–20 g | Odwrócona kropla, druciany kil 0,8–1,2 mm, cienka antenka, oczko boczne | P1 | brak |
| Przelotowy (slider) | Spławik głęboki | 15–30 cm | 4–30 g | Oczko-przelotka u dołu, stoper na żyłce (§5.4) | P1 | Meshy (niewykorzystany) |
| Kulka (spławik kulowy) | Bat, dziecięce, rzeka wolna | Ø 15–40 mm | 2–20 g | Dwie połówki, sprężynka mocująca lub kołek | P2 | brak |
| Cygaro | Okoń, szczupak na żywca | 6–12 cm, Ø 12–20 mm | 5–20 g | Pianka EVA z przelotem i kołeczkiem | P1 | brak |
| Bombka (sferyczny z antenką) | Spławik na żywca | Ø 20–40 mm + antenka 5–8 cm | 6–30 g | Kula EVA z rurką i antenką | P1 | brak |
| Gęsie pióro | Spławik klasyczny | 12–25 cm | 0,5–3 g | Naturalne pióro z pierścieniem malowanym | P2 | brak |
| Spławik z gniazdem świetlika | Spławik nocny | jak waggler | jak waggler | Gniazdo na górze antenki pod 3,0 × 25 lub 4,5 × 39 mm, przezroczysta rurka | P1 | brak (świetlik jako dodatek w danych) |
| Spławik elektroniczny (LED) | Spławik nocny | jak waggler + bateria | +1–2 g | Korpus z komorą baterii, dioda w antence (emisja) | P2 | brak |
| Spławik sumowy powierzchniowy | Sum | 15–30 cm, Ø 30–50 mm | 20–120 g | EVA, duże oczka, grube kolory | P1 | brak |
| Spławik podwodny sumowy (boja podwodna) | Sum na żywca | Ø 30–50 mm | 20–80 g | Kulka/oliwka z przelotem, pod wodą | P2 | brak |
| Marker (spławik do sondowania) | Karpiowe | 15–25 cm | dodatnia | Gruba jaskrawa antenka z „skrzydełkami”, kółko przelotu | P2 | brak |
| Spławik pływający do zig rig | Karpiowe | 4–8 cm | 5–15 g | Mała bomba z przelotem i stoperem | P3 | brak |

### 5.2 Śruciny i ciężarki
Średnica ołowiu wynika z masy, d = (6m / (π·ρ))^(1/3), ρ = 11,34 g/cm³ **(O)**.
- **Śruciny:** SSG 1,6 g → 6,5 mm; AAA 0,8 g → 5,1 mm; BB 0,4 g → 4,1 mm; nr 4 0,17 g → 3,0 mm; nr 8 0,06 g → 2,2 mm; nr 13 0,01 g → 1,2 mm. Masy szeregu są umowne między producentami **(S)**.
- **Bezołowiowe:** cyna ρ 7,3, wolfram ρ ok. 18,5. Wolfram przy tej samej masie jest mniejszy **(O)**.

Wspólne dla tej grupy:
- **Materiały:** ołów surowy (szary, roughness 0,55, utlenione plamy w kolorze wierzchołka), powlekany mat (oliwka, brąz, czarny), wolfram (ciemnoszary, metal 0,9).
- **Budżet:** D 48–400.
- **Warianty:** masa w g (krok sklepu), kolor powłoki, materiał.

| Model | Metoda | Zakres (S) | Konstrukcja | Prio | Stan |
|---|---|---|---|---|---|
| Śrucina okrągła z nacięciem | Spławik | SSG … nr 13 | Kula z nacięciem | P0 | PROC (`FloatRig`, 2 sztuki) |
| Śrucina sztyftowa (podłużna) | Spławik delikatny | nr 4 … nr 13 | Walec 2:1 z rowkiem | P2 | brak |
| Oliwka przelotowa | Grunt, spławik | 2–60 g | Elipsoida z przelotem, fazowane wyloty | P1 | brak |
| Gruszka z krętlikiem | Grunt | 10–150 g | Kropla, krętlik w czubku (§5.4) | P0 | brak |
| Płaski rzeczny (płaska gruszka) | Grunt rzeka | 20–120 g | Spłaszczona kropla, wtopione oczko | P1 | brak |
| Kula przelotowa | Grunt, czeburaszka | 5–60 g | Kula z przelotem (miękki rdzeń) | P1 | brak |
| Czeburaszka (kula z 2 drucikami) | Spinning, jig | 2–40 g | Kula + 2 oczka z drutu (składane) | P1 | brak |
| Inline karpiowy | Karpiowe | 60–140 g | Gruszka spłaszczona z wkładką gumową w środku | P0 | brak |
| Ciężarek na klips karpiowy | Karpiowe | 60–140 g | Gruszka z krętlikiem, struktura „ziarnista” (normal) | P0 | brak |
| Dystansowy „dart” (do dalekich rzutów) | Feeder, karp | 40–120 g | Wydłużona kropla z krętlikiem | P2 | brak |
| Pazurkowy (z drutami) | Grunt rzeka | 60–150 g | Stożek z 4 drutami składanymi | P3 | brak |
| Backlead (dociskowy) | Karpiowe | 5–30 g | Mała oliwka z klipsem na żyłkę | P2 | brak |
| Drop-shot (ołówek, kropla, kulka) | Spinning drop-shot | 3–30 g | Z krętlikiem i zaciskiem żyłki | P1 | brak |
| Ciężarek do teksasu (pocisk) | Spinning (teksas) | 2–30 g | Stożek z przelotem (ołów lub wolfram) | P1 | brak |
| Ciężarek obrotowy spiralny | Spinning | 2–20 g | Spirala z drutu wtopiona w ołów | P3 | brak |

### 5.3 Koszyki zanętowe
Wspólne dla tej grupy:
- **Materiały:** siatka stalowa malowana (alfa w TS-TKANINA albo prawdziwe pręty w modelu B), plastik (połysk, kolor), ołów wtopiony albo płytka ołowiana.
- **Budżet:** W 400–1200, B 2–5 tys.
- **Warianty:** masa (5–150 g), rozmiar (S/M/L), kolor plastiku.

| Model | Metoda | Wymiary (S) | Konstrukcja | Prio | Stan |
|---|---|---|---|---|---|
| Koszyk otwarty siatkowy | Feeder | 25 × 35 … 40 × 70 mm | Walec z siatki, płytka ołowiu na boku, pętla z drutu | P0 | Meshy `feeder_cage` (20 tys.) |
| Koszyk zamknięty z otworami | Feeder (robaki) | 25 × 40 mm | Plastikowa tuba, klapka, otwory | P1 | brak |
| Koszyk rzeczny ciężki | Feeder rzeka | 40 × 60 mm | Kwadratowy przekrój, gruba płytka ołowiu | P2 | brak |
| Method feeder (płaski z żebrami) | Method | 40–55 mm | Płaska płytka z żebrami, ołów w podstawie, tulejka inline z gumką | P0 | Meshy `feeder_method` (niewykorzystany) |
| Pellet feeder | Method | 35–45 mm | Krótsze żebra, rama otwarta | P2 | brak |
| Sprężyna zanętowa | Grunt klasyczny | Ø 20–30 × 40–60 mm | Spirala z drutu + gruszka | P1 | brak |
| Koszyk „rakieta” zamykany | Feeder daleki | 30 × 60 mm | Aerodynamiczny, zamknięty | P3 | brak |
| Foremka do method (akcesorium) | Method | 60 × 40 mm | Plastikowa forma (sklep, stanowisko) | P2 | brak |

### 5.4 Elementy łączące, stopery, koraliki
Wspólne dla tej grupy:
- **Materiały:** mosiądz niklowany lub nikiel czarny (TS-METAL), plastik i silikon (kolor, przezroczystość), guma.
- **Budżet:** D 40–600.
- **Warianty:** rozmiar (numeracja), kolor.

| Model | Metoda | Wymiary (S) | Prio |
|---|---|---|---|
| Krętlik baryłkowy (#14 … #1) | wszystkie | 8–30 mm | P0 (dane: `kretlik`) |
| Krętlik łożyskowy (rolling, ze zwojami) | spinning | 8–25 mm | P1 |
| Krętlik z agrafką | spinning | 15–40 mm | P0 |
| Krętlik trójramienny | grunt, drop-shot | 12–25 mm | P2 |
| Krętlik karpiowy z szybkozłączką | karpiowe | 15–22 mm | P1 |
| Agrafka bezkrętlikowa (szybka) | spinning | 10–25 mm | P1 |
| Agrafka typu zatrzaskowego (duo, cross) | spinning | 15–35 mm | P1 |
| Kółko łącznikowe (split ring) | przynęty | Ø 3–10 mm | P0 (części przynęt) |
| Stoper silikonowy na drucie (karta) | spławik przelotowy | 3 mm × 8 szt. | P1 |
| Stoper z węzełkiem | spławik przelotowy | węzeł + koralik | P1 |
| Stoper gumowy (oliwkowy) | grunt | 3–6 mm | P1 |
| Koralik miękki / twardy / fluo / świecący | grunt, spławik | Ø 3–8 mm | P1 |
| Rurka antysplątaniowa (feeder, karp) | grunt | 15–25 cm | P1 |
| Klips ołowiu (lead clip) + gumka ochronna | karpiowe | 35 mm + 30 mm | P0 |
| Tulejka (rurka) karpiowa (tubing) | karpiowe | Ø 1 mm × 60 cm | P2 |
| Adapter spławika z krętlikiem | spławik | 8–12 mm | P1 |
| Gumki silikonowe na spławik | spławik | Ø 1–2 mm × 5 mm | P1 |
| Tulejki zaciskowe (crimps) | przypony | 1,5–3 mm | P2 |
| Stoperki kulek proteinowych | karpiowe | 5–8 mm (karta) | P1 |
| Łącznik feederowy (gumowy amortyzator) | feeder | 5–8 cm | P2 |
| Szybkozłączka method z gumką | method | 30 mm | P1 |
| Siatka PVA / worek PVA | karpiowe | worek 60 × 100 mm | P2 |

**Liczby §5:** 18 profili spławików, 15 ciężarków, 8 koszyków, 21 łączników = **62 generatory (jedna klasa PROC z tablicami)**. Sklep: ok. 150 spławików, ok. 200 ciężarków, 60 koszyków, ok. 120 drobnicy. Koszt: 0 zł.

---

## 6. Haczyki (PROC: generator drutu)
Generator rozwija drut po krzywej: trzonek, łuk kolanka, ostrze, zadzior. Na końcu oczko, łopatka albo pętla. Parametry:
- średnica drutu;
- prześwit (gap);
- długość trzonka;
- kształt łuku (round, sproat, crystal);
- ostrze proste lub zagięte do środka;
- zadzior lub bezzadziorowy;
- przesunięcie ostrza (kirb).

Port: `Treble` i `Single` z `LureMesh` Godota.
- **Materiały:** brąz, nikiel czarny, czerwony, złoty, powłoka PTFE (mat ciemny).
- **Budżet:** D 200–800, B 1–2 tys.
- **Rozmiary (S):** #24 (prześwit ok. 1,5 mm, drut ok. 0,18 mm) … 4/0 (ok. 16 mm, 1,2 mm).

| Wzór | Metoda | Rozmiary | Prio | Stan |
|---|---|---|---|---|
| Z łopatką (spade) | Spławik, grunt delikatny | #24–#10 | P0 | `MeshKit` prosty |
| Z oczkiem prosty | Uniwersalny | #18–2/0 | P0 | jw. |
| Karpiowy szeroki prześwit | Karpiowe | #10–#2 | P0 | brak |
| Karpiowy zakrzywiony trzonek | Karpiowe | #8–#4 | P1 | brak |
| Karpiowy z długim trzonkiem | Karpiowe | #8–#4 | P2 | brak |
| Haczyk sumowy (circle i prosty) | Sum | 2/0–10/0 | P1 | brak |
| Haczyk do żywca (cienki, długie ostrze) | Szczupak, sandacz | #4–2/0 | P1 | brak |
| Podwójny do żywca | Szczupak na żywca | #6–1/0 | P2 | brak |
| Kotwiczka (treble) | Woblery, błystki | #14–1/0 | P0 (części przynęt) | w Godot, brak w Unity |
| Offsetowy (do gum, teksas) | Spinning | #4–4/0 | P1 | brak |
| Hak do główek jigowych (gięty 90° i 60°) | Główki | #6–5/0 | P0 (części przynęt) | brak |
| Gotowy przypon z haczykiem na karcie | Spławik | #18–#8 | P2 | brak |

Sklep: 17 → ok. 150 haczyków (wzór × rozmiar × kolor). Koszt: 0 zł.

---

## 7. Przynęty naturalne (PROC + shader ruchu)
Robaki wyginają się w shaderze wierzchołków (sinusoida wzdłuż osi, amplituda od „świeżości” `BaitWear`). Na haczyku są nawlekane po krzywej haczyka.

| Model | Metoda | Wymiary (S) | Materiały / PBR | Trójkąty | Warianty | Prio | Stan danych |
|---|---|---|---|---|---|---|---|
| Czerwony robak | Spławik, grunt | 50–90 × 3–4 mm | Skóra wilgotna (clear coat 0,5, SSS czerwony), segmenty w normalu, siodełko | B 600–1200 | długość, kolor | P0 | `worm` (G) |
| Rosówka | Grunt nocny, sum, węgorz | 120–200 × 5–8 mm | Jw., ciemniejsza, płaski ogon | B 1–2 tys. | jw. | P0 | `rosowka` |
| Biały robak | Spławik, feeder | 15–20 × 3 mm | Kremowy półprzezroczysty, czarna plamka | D 200 | kolor (biały, czerwony, żółty, fluo) | P0 | `maggot` |
| Pinka | Spławik delikatny | 10–12 mm | jw., mniejsza | D 150 | jw. | P2 | brak |
| Ochotka | Spławik zimowy | 10–15 × 1 mm | Ciemnoczerwona, cienka | D 120 | — | P1 | `ochotka` |
| Kaster (poczwarka) | Spławik | 6 × 3 mm | Brązowa skorupka połysk | D 120 | jasna, ciemna | P2 | brak |
| Pędrak, chrabąszcz, konik, jętka | Spławik, powierzchnia | 15–40 mm | Chityna (połysk), skrzydła (alfa) | B 600–2000 | — | P1 | są w danych |
| Ziarno kukurydzy | Spławik, karpiowe | 8 × 6 × 4 mm | Żółty połysk, przejrzystość krawędzi | D 150 | naturalna, fluo, pływająca sztuczna | P0 | `corn` |
| Pszenica, kasza, konopie, groch | Spławik, grunt | 3–8 mm | matowe ziarna | D 60–150 | — | P1 | są |
| Ciasto (kulka na haczyku) | Spławik | Ø 8–15 mm | Mat, grudkowate, kolor | D 300 | kolor (miód, wanilia, fluo) | P1 | `ciasto` |
| Chleb (miękisz, skórka) | Spławik | 10–20 mm | Porowaty (normal), skórka brązowa | D 300 | — | P1 | `bread` |
| Kulka proteinowa tonąca | Karpiowe | Ø 10–24 mm | Mat, kropki dodatków, lekki pył | D 300 | średnica, kolor, zapach (tekstura kropek) | P0 | `boilie`, `kulka_czosnkowa` |
| Kulka pływająca (pop-up) | Karpiowe | Ø 10–16 mm | Fluo, gładsza | D 300 | jw. | P1 | `kulka_plywajaca` |
| Kulka dumbbell / wafter | Karpiowe | 10 × 14 mm | Walec zaokrąglony | D 300 | jw. | P2 | brak |
| Pellet (halibut, wiercony) | Karpiowe, method | Ø 4–20 mm | Ciemnobrązowy, oleisty połysk | D 120 | średnica | P1 | brak |
| Żywiec | Szczupak, sum, sandacz | gatunki 6–15 cm | **Modele ryb gry** (ukleja, płoć, karaś) na haku przez grzbiet lub wargę | — | — | P0 | `livebait` (ryby są) |
| Martwa rybka / dzwonko | Sum, węgorz | 5–15 cm | Model ryby z cięciem (kawałek) | — | — | P2 | brak |
| Włos z kulką (hair rig) | Karpiowe | — | Pętla przyponu + stoper | D | — | P0 | brak |

Sklep: ok. 16 → ok. 40 pozycji. Koszt: 0 zł.

---

## 8. Przynęty sztuczne (PROC: port generatora z Godota + nowe kształty)

W danych są 175 przynęt w rodzinach spinner, spoon, wobbler, softbait i fly. Każda ma `Shape`, `SizeCm`, `WeightG`, `LureColor`, `AccentColor`, `Pattern` i `Metallic`. Godot budował z nich prawdziwy model:
- loft ciała z profilu bocznego, przekroje superelipsy, żebra gum;
- talerze (paletki, wahadłówki, sterów);
- kotwiczki, kółka, oczka z żywicy, przezroczysty ster;
- skóry malowane przez `LurePainter`.

**Najtańsza droga:** przeniesienie trzech plików do Unity (`MeshKit` + materiał HDRP Lit). Wtedy każda nowa przynęta to wiersz w `tools/tackle/generate_tackle.py`, a nie model. Pracę liczę na kilka dni programisty i 0 zł.

Wspólne dla przynęt:
- **Materiały:**
  - plastik lakierowany (clear coat 1, roughness 0,1);
  - folia holograficzna (metal 1, normal łusek);
  - guma (SSS lekki, roughness 0,5, brokat jako metaliczne płatki w masce);
  - metal paletek: chrom, mosiądz, miedź, młotkowany normal;
  - ster z poliwęglanu (transmisja 0,9);
  - oko 3D z żywicy (clear coat).
- **Ruchome:**
  - paletka obraca się wokół osi drutu;
  - wahadłówka kołysze się (cały model);
  - ogon gumy wygina się (kości lub shader);
  - segmenty swimbaita mają zawias pionowy;
  - kotwiczki wiszą na kółkach (wahadło);
  - grzechotki to dźwięk, bez modelu.
- **Budżet:** B 2–6 tys. (studio i podwoda). W wodzie dalej niż 5 m LOD 400–800.
- **Tekstury:** malowane, 512–1024 (`LurePainter.Detail`).

| Rodzina / kształt | Metoda | Rozmiary (S) | Specyficzne części | Prio | Stan |
|---|---|---|---|---|---|
| Obrotowa: okrągły listek (typ „francuski”) | Spinning | listek 20–45 mm, 2–12 g | Drut, strzemiączko, paletka, korpus mosiężny w kształcie koralików, kotwiczka z chwostem | P0 | dane: `spinner/round` 19 |
| Obrotowa: długi listek („wierzbowy”) | Spinning rzeka | 25–60 mm | jw. | P0 | `long` 6 |
| Obrotowa z główką ołowianą | Spinning głęboko | 5–20 g | Główka z oczami | P1 | `headed` 2 |
| Obrotowa tandem (2 paletki) | Szczupak | 10–25 g | 2 strzemiączka | P2 | brak |
| Tail spinner (ołów z paletką z tyłu) | Boleń, okoń | 7–30 g | Ołowiany korpus, paletka na krętliku | P1 | `tailspinner` 6, `tail` 4 |
| Spinnerbait (drut w „V”) | Szczupak, okoń | 7–21 g | Ramię z paletkami, główka z hakiem, spódniczka silikonowa (paski z alfą) | P1 | `spinnerbait` 2 |
| Buzzbait (śmigło powierzchniowe) | Powierzchnia | 7–14 g | Śmigło trójłopatowe | P2 | brak |
| Bladed jig (jig z łopatką czołową) | Szczupak, bass | 7–14 g | Łopatka sześciokątna na kółku, spódniczka, trailer z gumy | P2 | brak |
| Cykada (blade bait, płytka z ołowiem) | Sandacz, okoń | 5–20 g | Płytka stalowa, ołów u dołu, 2–3 otwory na agrafkę | P1 | brak |
| Wahadłówka klasyczna | Szczupak | 40–90 mm, 8–30 g | Wygięta blacha, kółko, kotwiczka | P0 | `spoon/classic` 17 |
| Wahadłówka wąska trociowa | Troć, pstrąg | 50–80 mm | jw. | P1 | `narrow` 4 |
| Wahadłówka szeroka szczupakowa | Szczupak | 60–110 mm | jw. | P1 | `wide` 3 |
| Pilker słodkowodny (jig-wahadłówka) | Sandacz | 10–30 g | gruba blacha | P2 | `jig` 4 |
| Wobler minnow (pływający, tonący, zawieszony) | Spinning | 5–15 cm | Ster krótki lub długi, 2–3 kotwiczki, oczy 3D, grzechotki | P0 | `minnow` 18 |
| Crank (płytki, średni, głęboki) | Spinning | 3–8 cm | Pękaty korpus, ster wielkości korpusu | P0 | `crank` 8 |
| Fat crank z grzechotką | Okoń, kleń | 3–5 cm | jw. | P2 | brak (wariant crank) |
| Shad | Sandacz, okoń | 5–10 cm | Wysoki korpus | P1 | `shad` 6 |
| Jerkbait bez steru (glider/pull) | Szczupak | 10–15 cm, 40–100 g | Wysoki płaski korpus, metalowa płetwa ogonowa | P1 | `jerk` 3 |
| Popper | Powierzchnia | 6–10 cm | Wklęsłe czoło | P1 | `popper` 3 |
| Pencil / walker (stickbait powierzchniowy) | Powierzchnia | 8–15 cm | Ołówek bez steru | P1 | `pencil` 3 |
| Vib (lipless) | Sandacz, boleń | 5–9 cm | Oczko na grzbiecie | P1 | `vib` 6 |
| Swimbait wielosegmentowy | Szczupak | 10–25 cm | 2–4 segmenty na zawiasach, miękki ogon | P1 | `swimbait` 3 |
| Śmigiełkowiec (prop bait) | Powierzchnia | 7–12 cm | 1–2 śmigiełka na drucie | P2 | brak |
| Crawler (powierzchniowy ze skrzydłami) | Szczupak noc | 7–12 cm | Metalowe skrzydełka na zawiasach | P3 | brak |
| Ripper / kopyto (paddle tail) | Sandacz, okoń, szczupak | 5–20 cm | Łopatka ogona, żebra | P0 | `ripper` 17 |
| Twister | Okoń, sandacz | 4–12 cm | Ogon sierpowy (spirala) | P0 | `twister` 8 |
| Robak gumowy | Okoń, bass | 8–15 cm | Pierścienie | P1 | `worm` 3 |
| Stick (sztywny robak) | Wacky, teksas | 10–15 cm | Gruby walec z solą | P1 | `stick` 6 |
| Rak gumowy | Okoń, kleń | 5–10 cm | Szczypce (cienkie płaty) | P1 | `craw` 2 |
| Żaba gumowa (pusta z hakiem podwójnym) | Powierzchnia, grążele | 5–7 cm | Hak podwójny ukryty, nóżki z gumek | P1 | `frog` 3 |
| Creature (stwór z wypustkami) | Bass, okoń | 7–12 cm | Wypustki | P2 | brak |
| Tuba gumowa | Okoń | 6–10 cm | Rurka z frędzlami | P2 | brak |
| Pijawka gumowa | Okoń, sandacz | 8–12 cm | Płaska taśma | P2 | brak |
| Główki jigowe: okrągła, kulka z kołnierzem, pocisk, futbolowa, rybka, płaska (stand-up) | Spinning | 2–40 g | Ołów lakierowany z oczkiem, hak gięty | P0 | w nazwach gum, model brak |
| Główka offsetowa / teksas / czeburaszka | Spinning | 3–20 g | §5.2 + offset §6 | P1 | brak |
| Jig z kogucikiem (marabut, sierść) | Okoń, sandacz | 3–15 g | Wiązka włókien (karty z alfą) | P2 | brak |
| Drop-shot (cała zestawka) | Spinning | — | Ciężarek, haczyk, guma | P1 | brak |
| Mormyszka | Podlodowa / spławik | 2–6 mm | Kropla wolframu z hakiem | P3 | brak |
| Muchy (sucha, mokra, nimfa, streamer) | — | — | **Poza zakresem (muchowe).** 16 sztuk zostaje w danych, bez nowych modeli. | — | są |

Sklep: 175 → **ok. 600 przynęt** (kształt × rozmiar × 6–12 kolorów). Generator obejmuje 45 kształtów. Koszt: 0 zł.

---

## 9. Akcesoria

Wspólne zasady:
- Rzeczy, które da się zbudować z rur, prętów i płatów (podpórki, rod pody, podbieraki, siatki, parasol), robimy jako PROC lub FAB. Wtedy rozmiar i kolor są parametrem.
- Rzeczy organiczne lub złożone z tkanin i plastiku (krzesło, namiot, sygnalizator) robimy jako MESHY albo BAZA.

### 9.1 Podbieraki, siatki, worki
| Model | Metoda | Wymiary (S) | Materiały | Ruchome | Trójkąty | Warianty | Droga | Prio | Stan |
|---|---|---|---|---|---|---|---|---|---|
| Podbierak okrągły / gruszkowy | Lądowanie ryby | Kosz Ø 40–60 cm, głęb. 30–60 cm, sztyca 1,8–4 m | Rama alu lub włókno szklane, siatka bezwęzłowa albo gumowana (alfa + symulacja chusty), sztyca teleskopowa karbon/alu, EVA | Sztyca się wysuwa, siatka zwisa (cloth lub kości) | W 6–12 tys. | średnica, siatka, długość, kolor | PROC (rama + rura + siatka shader/cloth) | P0 | Meshy `landing_net` (60 tys., 1 rozmiar) |
| Podbierak trójkątny karpiowy | Karpiowe | ramiona 42–50″ (107–127 cm), sztyca 1,8 m | Ramiona karbon, blok rozpierający (plastik), siatka | Ramiona składane | W 8–15 tys. | rozmiar | PROC + FAB blok | P1 | brak |
| Siatka (sadz) | Trzymanie ryb | Obręcze Ø 35–60 cm, dł. 2,5–4 m | Siatka bezwęzłowa, obręcze stalowe powlekane, głowica z gwintem pod bank stick | Siatka układa się w wodzie (kości) | W 8–15 tys. | długość, obręcze, kolor | PROC | P0 | Meshy `keepnet` (60 tys.) |
| Worek karpiowy | Karpiowe (krótkie trzymanie) | 100 × 70 cm | Siatka miękka, zamek, zaczep | — | W 3 tys. | kolor | PROC | P2 | brak |
| Mata karpiowa (kołyska) | Karpiowe, dobrostan | 100 × 60 cm | Neopren i płótno | — | W 3–6 tys. | kolor | MESHY | P2 | brak |
| Nosze do ważenia (weigh sling) | Ważenie | 110 × 50 cm | Nylon, rączki | — | W 2–4 tys. | kolor | PROC | P2 | brak |

### 9.2 Podpórki, rod pody, sygnalizatory
| Model | Metoda | Wymiary (S) | Materiały | Ruchome | Trójkąty | Droga | Prio | Stan |
|---|---|---|---|---|---|---|---|---|
| Podpórka widełki leszczynowe | Grunt (bez akcesorium) | 60–90 cm | Drewno z korą | — | W 1–2 tys. | PROC (już w Godot `RodRest`) | P0 | Meshy `rodrest_fork` |
| Bank stick teleskopowy + główka V / U / gumowa | Grunt, karp | 30–90 cm | Alu anodowane, gwint 3/8″ | Wysuw | W 1–3 tys. | CAD (gwint 3/8″, główki) + PROC | P0 | brak |
| Rod pod (2–4 wędki) | Karp | rama 60–110 cm, nogi 40–60 cm | Alu, nierdzewka | Nogi składane, poprzeczki | W 6–12 tys. | CAD (rury, przeguby, zaciski) | P1 | Meshy `rodpod_bell` |
| Buzz bar (2, 3 wędki) | Karp | 20–40 cm | Alu | — | 1–2 tys. | PROC | P1 | brak |
| Tripod (trójnóg) | Karp, skarpy | nogi 60–100 cm | Alu | składany | 4–8 tys. | CAD | P2 | brak |
| Sygnalizator elektroniczny | Karp, feeder | 90 × 30 × 35 mm | Plastik mat, kółko z rowkiem, dioda (emisja), gwint | Kółko obraca się z żyłką, dioda mruga | B 4–8 tys. | CAD (obudowa, kółko z rowkiem, gwint, okienko diody) + kolory diod | P0 | brak |
| Centralka (odbiornik w ręce) | Karp | 70 × 40 × 20 mm | Plastik, diody | diody | B 2 tys. | CAD | P3 | brak |
| Swinger (ramię z ciężarkiem) | Karp | ramię 15–25 cm | Ramię ze stali, głowica, ciężarek | Ramię obraca się na sworzniu | B 2–3 tys. | PROC | P1 | brak |
| Hanger (bobbin na łańcuszku lub sznurku) | Karp, grunt | 30–50 mm + 20–40 cm | Plastik fluo, łańcuszek | Wahadło | D 600 | PROC | P1 | `SetIndicator` (bobbin na sznurku jest) |
| Dzwonek na szczytówkę (klips) | Grunt | 20–30 mm | Mosiądz, sprężyna | Dźwięk, kołysanie | D 600 | PROC | P0 | jest przy rest „metalowym” |
| Świetlik chemiczny | Noc | 3,0 × 25 i 4,5 × 39 mm | Rurka przezroczysta, emisja zielona | — | D 100 | PROC | P0 | dane `swietlik` |
| Świetlik elektroniczny na szczytówkę | Noc | 10–20 mm | Plastik, dioda | — | D 300 | PROC | P2 | brak |
| Rolka do tyczki (podpórka-rolka) | Tyczka | 60 cm | Rama, 2 rolki | Rolki się obracają | 3 tys. | PROC | P3 | brak |

### 9.3 Narzędzia, pojemniki, nęcenie
| Model | Metoda | Wymiary (S) | Materiały | Ruchome | Trójkąty | Droga | Prio | Stan |
|---|---|---|---|---|---|---|---|---|
| Wypychacz | Odhaczanie | 150 mm | Plastik z wycięciem | — | D 300 | PROC | P1 | dane `wypychacz` |
| Kleszczyki (prosto, zagięte) | Odhaczanie | 140–200 mm | Stal nierdzewna, blokada | Ramiona na zawiasie | B 2–3 tys. | CAD (ramiona, zamek, zawias jako pivot) | P1 | brak |
| Szczypce wędkarskie | Kółka, przypony | 150–180 mm | Alu, rączki gumowe | zawias | B 3 tys. | CAD | P2 | brak |
| Nożyczki do plecionki | Ekwipunek | 110 mm | Stal, plastik | zawias | B 2 tys. | CAD | P2 | brak |
| Miarka / mata miarowa | Mierzenie ryby | 100–150 cm, szer. 30 cm | PCV z podziałką (tekstura z kodu) | rozwijanie | W 1 tys. | PROC | P1 | brak |
| Waga cyfrowa wisząca | Ważenie | 120 × 60 × 30 mm | Plastik, wyświetlacz (emisja), hak | Hak, wyświetlacz | B 3 tys. | CAD (obudowa, okno wyświetlacza, hak) | P1 | jest Meshy `hanging_scale` (sprężynowa) |
| Osełka / pilnik diamentowy | Ostrzenie | 60–100 mm | Kamień (tekstura) / metal | — | D 300 | PROC | P1 | dane `oselka` |
| Pudełko na drobnicę (przegródki) | Ekwipunek | 200 × 120 × 35 mm | Plastik przezroczysty, zawiasy | Wieczko na zawiasie | B 2–4 tys. | PROC | P1 | Meshy `tackle_box` |
| Skrzynka wędkarska z szufladami | Stanowisko | 400 × 220 × 250 mm | Plastik | Szuflady, wieko | W 6 tys. | CAD (szuflady jako osobne części z prowadnicą) | P2 | brak |
| Pojemnik na robaki | Stanowisko | Ø 100 × 80 mm | Plastik, wieczko z otworami | wieczko | B 1 tys. | PROC | P1 | Meshy `worm_tin` |
| Wiadro zanętowe 17 / 25 l z pokrywą | Zanęta | Ø 300 × 320 mm | Plastik mat, rączka | rączka, pokrywa | W 2–3 tys. | PROC | P0 | Meshy `groundbait_bucket` |
| Kuweta zanętowa (miska prostokątna) | Zanęta | 400 × 300 × 120 mm | Plastik | — | W 600 | PROC | P1 | brak |
| Sito zanętowe | Zanęta | Ø 300–350 mm, oczko 2–6 mm | Rama plastik, siatka (alfa) | — | W 600 | PROC | P2 | brak |
| Kula zanętowa (lepiona) | Nęcenie ręczne | Ø 50–80 mm | Grudkowata, kolor zanęty | Rzut, rozpad | D 300 | PROC | P0 | brak |
| Worek zanęty (opakowanie) | Sklep | 1 kg: 300 × 200 × 60 mm | Papier/folia, etykieta z kodu | — | B 400 | PROC | P1 | brak |
| Puszka kukurydzy, słoik dodatków | Sklep, stanowisko | Ø 75 × 110 mm | Metal / szkło | — | B 600 | PROC | P2 | brak |
| Proca zanętowa | Nęcenie | Y 180 mm + guma 250 mm | Rama plastik, gumy (kości), koszyczek | Naciąg gumy (animacja) | B 3–5 tys. | CAD (rama, koszyczek) + PROC guma | P1 | brak |
| Rura do kulek (throwing stick) | Nęcenie kulkami | 600–900 mm, Ø 25 mm | Karbon/plastik | — | W 600 | PROC | P1 | brak |
| Łyżka zanętowa na sztycy | Nęcenie precyzyjne | łyżka 100 × 60 mm + sztyca | Plastik, alu | — | W 1 tys. | PROC | P2 | brak |
| Rakieta zanętowa (spod) | Nęcenie z daleka | 150–250 mm | Plastik, wypornik w nosku, stateczniki | Otwarcie przy wodzie | B 2–4 tys. | CAD (korpus, stateczniki, nosek) | P2 | brak |
| Pompka do powietrza (zig) i igła do kulek, wiertełko | Karp | 60–120 mm | Metal, plastik | — | D 300 | PROC | P3 | brak |
| Atraktor (butelka) | Zanęta | 250 ml | Plastik | nakrętka | B 600 | PROC | P2 | brak |

### 9.4 Stanowisko i odzież
| Model | Metoda | Wymiary (S) | Materiały | Ruchome | Trójkąty | Droga | Prio | Stan |
|---|---|---|---|---|---|---|---|---|
| Krzesełko składane | Siedzenie (już mechanika) | 450 × 450 × 700 mm | Rama alu/stal, płótno | Składanie | W 4–8 tys. | MESHY (jest `camp_chair`) + kolory | P1 | Meshy + CC0 stołki |
| Fotel karpiowy (regulowane nogi) | Karp | 600 × 600 × 900 mm | Rama, pianka, płótno | Nogi | W 8 tys. | CAD (rama z rur, przeguby) + PROC (płótno, pianka) | P2 | brak |
| Kosz / platforma (seatbox) | Spławik zawodniczy | 450 × 400 × 600 mm + moduły | Plastik, nogi teleskopowe | Szuflady, nogi | W 8–15 tys. | CAD (korpus, szuflady, nogi teleskopowe) + PROC moduły | P2 | brak |
| Parasol wędkarski | Deszcz | Ø 2,2–2,5 m | Nylon (TS-TKANINA), druty, maszt z tuleją | Otwieranie (żebra z kości) | W 4–8 tys. | PROC (stożek + żebra) | P1 | brak |
| Namiot karpiowy (bivvy) | Noc, deszcz | 2,5 × 2,8 × 1,4 m | Płótno, pałąki | — | W 10–20 tys. | MESHY | P3 | jest `camping_tent` |
| Łóżko polowe i śpiwór | Noc | 2 × 0,8 m | Rama, tkanina | — | W 6 tys. | CAD (rama) + PROC (tkanina), śpiwór Meshy jest | P3 | `sleeping_bag` |
| Torba na akcesoria (carryall) | Ekwipunek | 600 × 350 × 350 mm | Nylon, suwaki | — | W 4–8 tys. | MESHY | P2 | plecak Meshy jest |
| Pokrowiec na wędki (quiver / holdall) | Ekwipunek | 1,3–2 m | Nylon | Suwak | W 4 tys. | MESHY | P2 | brak |
| Kamizelka wędkarska | Odzież, kieszenie | rozmiar L | Siatka i nylon, kieszenie | — | W 8 tys. | MESHY | P3 | kamizelka ratunkowa CC0 |
| Kurtka przeciwdeszczowa | Odzież | L | Nylon błyszczący wilgotny | — | W 10 tys. | MESHY | P3 | brak |
| Wodery (spodniobuty) | Brodzenie (dane `wodery`) | L | Neopren / PVC, guma butów | Kości nóg | W 8 tys. | MESHY | P1 (widać przy brodzeniu, ręce/nogi FP) | brak |
| Czapka z daszkiem / kapelusz | Odzież | — | Bawełna | — | 2 tys. | CC0 (kapelusz jest) | P3 | `fishermans_hat` |
| Okulary polaryzacyjne | Dane `okulary_polaryzacyjne` | 140 mm | Oprawki, szkła z gradientem | Zauszniki | B 3 tys. | FAB | P2 | brak |
| Latarka czołowa | Noc (dane) | 60 × 40 mm + opaska | Plastik, LED | Pochylenie | B 2 tys. | CAD (obudowa, zawias pochylenia) + PROC (opaska) | P2 | brak |
| Termos, kubek, kociołek | Obóz | — | — | — | — | jest | — | Meshy |

### 9.5 Łódź
| Model | Metoda | Wymiary (S) | Materiały | Ruchome | Trójkąty | Droga | Prio | Stan |
|---|---|---|---|---|---|---|---|---|
| Łódź wiosłowa | Pływanie (`Boat`) | 3,5–4,2 m | Drewno klinkier | Wiosła | — | jest | — | Meshy `rowboat` (150 tys.) + `Everyday.Rowboat` |
| Wiosła | jw. | 2,1–2,4 m | Drewno | Dulki | — | jest | — | Meshy `oar` |
| Kotwica (grzybek / składana) | `Act.Anchor` | 3–8 kg | Żeliwo malowane / stal ocynk | Ramiona składane | W 1–3 tys. | jest Meshy `anchor_iron`; wariant grzybek PROC | P1 | jest |
| Echosonda (wyświetlacz + przetwornik + mocowanie burtowe) | Dane `echosonda` | ekran 4–7″, przetwornik 100 × 50 mm | Plastik, ekran (emisja, render tekstury), drążek alu | Uchwyt obrotowy | B 4–8 tys. | CAD (obudowa, przetwornik, ramię burtowe; ekran to render UI) | P1 | tylko HUD |
| Uchwyt wędki na burtę | Łódź | 200–300 mm | Alu/plastik | Obrót | B 2 tys. | FAB | P2 | brak |
| Silnik elektryczny zaburtowy | Łódź (nowa mechanika) | 1 m | Plastik, alu | Śruba, obrót steru | W 8–15 tys. | CAD (głowica, kolumna, gondola, śruba: łopaty jako przeciągnięcie) | P3 | brak |
| Siedzisko obrotowe, kamizelka, bosak | Łódź | — | — | — | — | MESHY / CC0 (kamizelka jest) | P3 | częściowo |
| Kotwica dryfowa / worek dryfowy | Łódź | Ø 1 m | Tkanina | Rozwija się w wodzie | 2 tys. | PROC | P3 | brak |

---

## 10. Świat

### 10.1 Rośliny wodne i nadbrzeżne
Własny generator kęp roślin w Blenderze już istnieje (trzcina `common_reed`, commit `fe0fa95`, folder `X:\Gra\Modele_tree`). Liście pływające budują `Plants.cs`/`Forest.cs` (grążel z wycięciem). Najtańsza droga dla nowych gatunków: ten sam generator (karty i łodygi), fotografowane tekstury CC0 albo tekstury malowane. Każda roślina ma 2–3 LOD i kolor sezonowy z parametru.

| Roślina | Rola w grze | Wysokość (S) | Trójkąty (kępa) | Droga | Prio | Stan |
|---|---|---|---|---|---|---|
| Trzcina pospolita | Brzeg, kryjówki | 1,5–3 m | 3–15 tys. | jest | — | jest |
| Pałka wodna (szeroko- i wąskolistna) | Brzeg, płycizna | 1,5–2,5 m | 2–6 tys. | generator kęp | P1 | brak |
| Sitowie / oczeret (łodygi bez liści) | Płycizna | 1–2,5 m | 1–4 tys. | generator | P1 | sit był w Godot (rushes) |
| Tatarak | Brzeg | 0,6–1,2 m | 1–3 tys. | generator | P2 | brak |
| Kosaciec żółty | Brzeg (z kwiatem) | 0,6–1 m | 1–3 tys. | generator | P1 | był w Godot (irises) |
| Turzyce (kępy) | Brzeg, łąka mokra | 0,3–1 m | 0,5–2 tys. | generator | P1 | brak |
| Grążel żółty (liście + kwiat) | Struktura (`WeedBeds`) | liść Ø 20–40 cm | 100–400 / liść | PROC (jest) + kwiat PROC | P0 | liście są |
| Grzybień biały (liście + biały kwiat) | Struktura | liść Ø 15–30 cm | jw. | PROC | P1 | brak (wariant liścia) |
| Rdestnica pływająca | Struktura | liście 5–12 cm | karty | PROC | P1 | jest (pondweed) |
| Moczarka, rogatek, wywłócznik (zanurzone) | Kryjówka pod wodą, widok podwodny | 0,3–2 m | karty z alfą 1–3 tys. | generator | P1 (podwodne kamery i spinning) | brak |
| Rzęsa wodna | Zatoczki | — | shader powierzchni (maska) | PROC shader | P2 | brak |
| Strzałka wodna, żabieniec | Brzeg | 0,3–0,8 m | 1 tys. | generator | P2 | brak |
| Knieć błotna (kaczeńce) | Brzeg wiosną | 0,2–0,4 m | 0,5 tys. | generator | P3 | brak |
| Olsza czarna (drzewo nad wodą) | Brzeg, cień, korzenie w wodzie | 15–25 m | 30–60 tys. | generator drzew (`Modele_tree`) | P1 | **brak: najważniejsze brakujące drzewo nad wodą** |
| Topola / osika | Las nad rzeką | 20–30 m | 30–60 tys. | generator | P2 | brak |
| Jesion, lipa, grab, buk, modrzew | Las mieszany i górski | 15–30 m | 30–60 tys. | generator | P3 | brak |
| Wierzba krzewiasta (wiklina) | Brzeg | 2–5 m | 10–20 tys. | generator (wariant wierzby) | P2 | brak |
| Korzenie drzew w wodzie / zatopione pnie | Struktura (`SunkenWood`) | — | 5–20 tys. | jest `sunken_branch`, `pine_roots` (CC0) | — | jest |

### 10.2 Kamienie, brzeg, pomosty
| Model | Rola | Droga | Prio | Stan |
|---|---|---|---|---|
| Głazy, kamienie, kamyki dna | Brzeg i dno | jest: CC0 i Meshy (19 + boulder_granite) | — | jest |
| Pomost drewniany (moduły: przęsło, pal, drabinka, poręcz) | Stanowisko | PROC (Godot `BuildPier`, deski CC0) | P0 | jest kodem |
| Stanowisko wędkarskie z desek (podest na brzegu) | Łowisko komercyjne (staw) | PROC z tych samych modułów | P1 | brak |
| Pomost pływający (na beczkach) | Jezioro | PROC + CC0 beczki | P2 | brak |
| Kładka przez rów, mostek | Świat | jest `footbridge` | — | jest |
| Umocnienie brzegu (faszyna, palisada) | Rzeka, staw | PROC (pale + plecionka) | P2 | brak |
| Przystań, slip dla łodzi | Wioska | PROC | P2 | brak |
| Tablica łowiska / regulamin | Łowiska | jest `notice_board`, `signpost` | — | jest |

### 10.3 Budynki wiejskie (Meshy „1:1”, 15 jest)
Brakuje (MESHY, po ok. 60 kr):
- kasa i stróżówka łowiska komercyjnego (P2);
- wiata z ławami (P2);
- drewutnia, latryna, sauna nad wodą (P3);
- domek do wynajęcia (P3).

### 10.4 Zwierzęta
| Zwierzę | Rola | Droga | Prio | Stan |
|---|---|---|---|---|
| Czapla siwa, łabędź niemy, krzyżówka (samiec) | Tło, wskazanie ryb | jest Meshy | — | jest |
| Mewy | Lot | jest PROC (`Gulls`) | — | jest |
| Krzyżówka samica, perkoz dwuczuby, łyska | Pływają, nurkują | MESHY (statyczne) + PROC ruch (kołysanie, nurkowanie jako zniknięcie) | P2 | brak |
| Kormoran | Konkurent, łowi ryby | MESHY + PROC | P2 | brak |
| Zimorodek | Siedzi na gałęzi, nurkuje | MESHY + PROC | P2 | brak |
| Rybitwa, czapla biała, bocian | Tło | MESHY | P3 | brak |
| Ptaki w locie z machaniem skrzydeł | Tło | GRAFIK (rig + 2–3 animacje) albo PROC (skrzydła jako dwie części z zawiasem) | P3 | brak |
| Ważki, jętki, komary | Klimat, jętki są przynętą | PROC (`Mayflies` jest, ważki: karty + shader skrzydeł) | P1 | jętki są |
| Żaba, ropucha | Brzeg, nocny chór (dźwięk jest) | MESHY | P2 | brak |
| Bóbr (żeremie, ogryzione pnie) | Brzeg | MESHY (bóbr, żeremie, pień ścięty stożkowo) | P2 | brak |
| Wydra, piżmak | Woda | MESHY | P3 | brak |
| Sarna, lis, wiewiórka | Las | MESHY statyczne. Ruch: GRAFIK albo paczka CC0 Quaternius (sprawdzić gatunki i licencję paczki) | P3 | brak |
| Rak (żywy, w wodzie) | Dno, przynęta | MESHY | P3 | jest pułapka `crayfish_trap` |

### 10.5 Ryby (66 gatunków jest)
Brakujące gatunki słodkowodne Polski:

| Gatunek | Uwaga | Droga | Prio |
|---|---|---|---|
| Czebaczek amurski | gatunek inwazyjny, drobnica | MESHY | P2 |
| Babka łysa, babka szczupła, babka rurkonosa | inwazyjne (babka bycza już jest) | MESHY: jedna baza + kolor i proporcje | P2 |
| Trawianka | inwazyjna | MESHY | P3 |
| Piekielnica | rzeki podgórskie | MESHY | P3 |
| Kiełb Kesslera | wariant kiełbia | BAZA (kiełb) + kolor | P3 |

Warianty bez nowego modelu (materiał lub przemalowanie, `meshy_retexture` 10 kr albo tekstura w kodzie):
- karp golec i ramiak (karp i lustrzeń już są);
- karp koi i lin złoty (ozdobne z łowisk komercyjnych);
- sum albinos;
- karaś złocisty i srebrzysty (oba są: sprawdzić odrębność tekstur).

Wariant wieku (młode smuklejsze, stare masywne) robi już logika proporcji modelu.

---

## 11. Podsumowanie

### 11.1 Liczby i koszty
| Grupa | Modele bazowe / generatory | Warianty w sklepie (cel) | Droga | Koszt zł | Kredyty Meshy |
|---|---|---|---|---|---|
| Wędki | 12 profili + ok. 30 komponentów (1 fabryka) | ok. 200 | FAB | 0 | 0 |
| Kołowrotki | 6 architektur + biblioteka mikrodetali | ok. 150 | FAB | 0 | 0 |
| Żyłki, przypony | 6 generatorów | ok. 150 | PROC | 0 | 0 |
| Spławiki | 18 profili (1 skrypt) | ok. 150 | CAD + PROC | 0 | 0 |
| Ciężarki, śruciny | 15 | ok. 200 | CAD + PROC | 0 | 0 |
| Koszyki | 8 | ok. 60 | CAD + PROC (+ Meshy już jest) | 0 | 0 |
| Drobnica łącząca | 21 | ok. 120 | CAD + PROC | 0 | 0 |
| Haczyki | 1 generator, 12 wzorów | ok. 150 | PROC | 0 | 0 |
| Przynęty naturalne | 18 | ok. 40 | PROC | 0 | 0 |
| Przynęty sztuczne | 1 generator, 45 kształtów | ok. 600 | PROC (port z Godota) | 0 | 0 |
| Akcesoria PROC/CAD | ok. 40 | ok. 120 | PROC/CAD | 0 | 0 |
| Akcesoria twarde z Meshy na CAD | 10 (sygnalizator, centralka, waga cyfrowa, skrzynka, fotel (rama), seatbox, łóżko (rama), latarka, echosonda, silnik) | ok. 40 (kolory) | CAD (+ PROC tkaniny) | 0 | 0 |
| Akcesoria, odzież (Meshy) | 7 (mata, torba, pokrowiec, kamizelka, kurtka, wodery, namiot karpiowy): miękkie, szyte, bez wymiarów do odtworzenia w CAD | ok. 20 (kolory) | MESHY | 0 | ok. 420 |
| Rośliny i drzewa | 17 | — | generator roślin | 0 | 0 |
| Budynki | 6 | — | MESHY | 0 | ok. 360 |
| Zwierzęta | ok. 14 statycznych | — | MESHY + PROC ruch | 0 | ok. 840 |
| Ryby (braki) | 6 gatunków + ok. 6 przemalowań | — | MESHY | 0 | ok. 420 |
| Opcja: ptaki i ssaki z rigiem i animacją | 2–3 | — | GRAFIK | 3000–8000 | 0 |
| **Razem** | **ok. 280 modeli bazowych i generatorów** | **ok. 2000 pozycji w sklepie** | | **0 zł** obowiązkowo, **3–8 tys. zł** opcjonalnie | **ok. 2160 kr ≈ 175 zł** (przed CAD: ok. 2760 kr; suma z CSV) |

Kredyty Meshy wymagają zakupu: dziś saldo to ok. 11 kr, a plan Pro daje ok. 1000 kr miesięcznie. Najtańszy wariant to dwa–trzy miesiące Pro (ok. 160–240 zł) albo rozłożenie tych prac w czasie. Droga CAD (build123d, FreeCAD) zabrała z listy Meshy 10 twardych akcesoriów (ok. 600 kr ≈ 50 zł). Zostały w niej rzeczy miękkie i organiczne: tkaniny szyte, zwierzęta, ryby, budynki. Wszystkie pozycje P0 i większość P1 nie potrzebują ani złotówki.

### 11.2 Kolejność prac
1. **Fabryka Project Precision, benchmark:**
   - kołowrotek spinningowy 3000 (5,2:1);
   - wędka spinningowa 270 cm, 10–30 g, Fast;
   - oba zintegrowane z Unity w miejsce modeli Meshy w ręce.
2. **Port generatora przynęt z Godota** (`LureMesh`, `LureModels`, `LurePainter`) i haczyków/kotwiczek. Daje 175 przynęt w wodzie i w studiu, potem rozszerzenie do 600.
3. **Drobnica P0 przez CAD + PROC:**
   - wspólny krok scalania i LOD-ów;
   - skrypty build123d: spławiki (zamiast spławika Meshy 20 tys.), gruszki, inline, klips, krętliki, kółka, method feeder i koszyk otwarty;
   - profile z tych skryptów dla `MeshKit` w grze.
4. **Fabryka, profile P0:** feeder, karpiowa, kołowrotki z wolnym biegiem. Potem match, bolonka, casting, multiplikator i big pit (P1).
5. **Akcesoria P0/P1:**
   - PROC: podbierak, siatka, swinger, kule i wiadro zanętowe, miarka, parasol;
   - CAD: bank sticki z gwintem, buzz bar, sygnalizator elektroniczny, kleszczyki, waga cyfrowa.
6. **Przynęty naturalne** z shaderem ruchu (robaki, kulki, pellet, kukurydza).
7. **Świat P1:** olsza, pałka, kosaciec, turzyce, grzybień, rośliny zanurzone, stanowisko z desek.
8. **Meshy (po zgodzie i zakupie kredytów):** wodery, kamizelka, torba, ptaki wodne, braki ryb. Echosonda, fotel i silnik idą przez CAD.
9. **P3:** namiot nocny, silnik, zwierzęta z rigiem (grafik), podlodowe tylko razem z zimą.
