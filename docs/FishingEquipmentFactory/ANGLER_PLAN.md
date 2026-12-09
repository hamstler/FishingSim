# Project Precision: wędkarz (cała postać), plan

Prośba użytkownika (2026-12-09): „może spróbujesz wędkarza ogarnąć i animację z taką dokładnością” (jak kołowrotek); wybrany zakres: **cała postać**.

## Stan dziś (Unity)

- Ciało gracza i wędkarzy nad wodą: modele Meshy pozowane przez użytkownika w Blenderze (`anglers/spinning_retrieve`, `feeder_retrieve`, `casting_retrieve`, 32–35 MB każdy), poza wędki i kołowrotka zapieczona jako poza spoczynkowa. Siatka z AI: koszula zrośnięta z ramionami, brak czystej topologii, rig dopasowany pomiarem (`meshy_player_rig.py`), w pozach dalekich od modelowanej rwą się trójkąty (rig_qa: 3–5 % ramion).
- Ręce w pierwszej osobie: `GripArms` (IK do pozy użytkownika) albo `AnglerArms` (dłonie MakeHuman).
- Mieszkańcy: MakeHuman CC0 (`mh_*`) na szkielecie Quaternius, budowane w Linuksowym sandboksie przez MPFB2 (`tools/assets/makehuman_build.py`); na tym komputerze ani zasobów, ani środowiska nie ma.

## Zasada „jak w fabryce”

Specyfikacja JSON → własny deterministyczny generator → ten sam wynik za każdym razem → pomiary i QA z progami → rendery clay/PBR → gra → akceptacja użytkownika. Każda liczba ma status jak w specu kołowrotka: (S) ze źródła, (W) własny wybór projektowy; żadnych zmyślonych „danych rzeczywistych”.

## V0.1: ciało (bez ubrania i animacji), do akceptacji kształtu

1. **Źródło geometrii (CC0, bez kodu GPL)**: siatka bazowa MakeHuman i jej cele morfujące (makrocele: płeć, wiek, masa, mięśnie, wzrost, proporcje) z danych MPFB2 (`LICENSE.ASSETS.md` = CC0); kodu MPFB2 nie uruchamiamy, morfy nakłada własny numpy (`tools/angler_factory/body.py`).
2. **Spec** `specs/angler_v01.json`: wzrost, proporcje, masa ciała, wiek (W, wybory projektowe dla „typowego dorosłego wędkarza”), siatka docelowa (topologia MakeHuman ~13 tys. czworokątów + subdivision do LOD0).
3. **Rig**: szkielet gry (65 kości Quaternius, te same nazwy i osie, więc działają obecne animacje), stawy z siatki (pozycje z vertex groups MakeHuman, CC0), wagi z domyślnych wag MakeHuman przeniesionych na kości gry.
4. **QA (progi z góry)**, raport jak `interference.log`:
   - siatka: brak NaN, zdegenerowanych trójkątów, otworów; symetria L/P < 1 mm (W);
   - pomiary vs spec: wzrost, rozpiętość ramion, szerokość barków, długości segmentów ±5 mm;
   - deformacja w każdej pozie wszystkich animacji gry (23 animacje × klatki): rozciągnięte trójkąty > 1,8× (limit 0,5 %), wierzchołki odrzucone > 2 cm od szkieletu (0), przenikanie ramion w tułów (mm, raport per poza), stopy na ziemi ±5 mm;
   - dłoń: kanał chwytu 12–50 mm na rękojeść 28,6 mm.
5. **Rendery**: clay (przód/bok/tył/¾), arkusz póz animacji, porównanie z obecnym modelem Meshy w tych samych kamerach.

**Stan V0.1 (2026-12-09)**: zaakceptowane przez użytkownika (kształt ciała), opis: [ANGLER_V01.md](ANGLER_V01.md). Odstępstwa od planu: siatka bez subdywizji (26,8 tys. trójkątów, LOD w V0.3); kanał chwytu dłoni przeniesiony do V0.4 (potrzebuje póz wędkarskich); tułów nie jest wyrównywany do T-pozy gry (różne konwencje stawów), tylko kończyny.

## Dalej (każde po akceptacji poprzedniego)

- **V0.2 ubranie wędkarza**: koszula flanelowa, kamizelka z kieszeniami, spodnie, czapka, buty. Ubrania CC0 MakeHuman dopasowane do ciała albo własne powłoki (offset od skóry + szwy). QA: przenikanie skóra–tkanina w każdej pozie (0 przy 1 mm).
  **Stan V0.2 (2026-12-09)**: zbudowane, czeka na akceptację, opis: [ANGLER_V02.md](ANGLER_V02.md). Ubrania CC0 MakeHumana dopasowane własnym kodem (`outfit.py`). Test przenikania: 10 z 11 par bez przebić > 1 mm (23 animacje × 12 klatek, poza modelowa), w dużej części dzięki usunięciu niewidocznej powierzchni pod ubraniem; skóra wychodzi na brzeg kołnierza w jednym miejscu do 7,8 mm w 45 klatkach (FAIL). Po pierwszym pokazie naprawione dziury: czoło pod rondem, kark, mankiety, bok szyi pod kołnierzem. Otwarte: szczeliny na wylot przy przednich brzegach kamizelki. Rozciągnięcia spodni i kamizelki w skłonach i przysiadach (rig_qa do 8 %) czekają na korekty w V0.4.
- **V0.3 w grze**: wędkarze nad wodą i ciało gracza zamiast modeli Meshy, LOD, smoke i rendery.
- **V0.4 animacje wędkarskie**: rzut, zwijanie, zacięcie, hol. Ruch sterowany fizyką wędki (obroty korbki = zwinięta żyłka, łuk rzutu = siła). Kontakty dłoni z rękojeścią i gałką mierzone w mm, kolizje palców z kołowrotkiem w każdym kącie korbki.
  Wymaganie użytkownika (2026-12-09): „efekt końcowy wizualny musi być idealny i mieć pełne animacje rzutów, zwijania, skręcania hamulca z przodu, z tyłu, otwierania kabłąka, zamykania itp.” Lista do zrobienia (każda z pomiarem kontaktu dłoni i palców z częścią kołowrotka):
  - rzut znad głowy i z boku: palec wskazujący zbiera żyłkę z rolki, otwarcie kabłąka, zamach, puszczenie żyłki we właściwej fazie, lot;
  - zamknięcie kabłąka ręką i obrotem korbki;
  - zwijanie: lewa dłoń na gałce korbki (kołowrotek z korbką z lewej), prawa trzyma rękojeść, tempo z prędkości zwijania w grze;
  - regulacja hamulca: przedniego (gałka na szpuli) i tylnego (gałka z tyłu korpusu), obrót palcami o kąt zgodny z ustawieniem w grze;
  - zacięcie, hol (pompowanie wędką), podbieranie; odkładanie na podpórkę i podnoszenie.
  Kołowrotek z hamulcem tylnym wymaga modelu z tylną gałką: fabryczny `reel_spin_3000` ma hamulec przedni; nowe rodziny kołowrotków to etap 3 fabryki, który rusza tylko na polecenie użytkownika.

## Co jest potrzebne przed startem (zgoda użytkownika)

- **Pobranie** `makehuman_system_assets_cc0.zip` (280,7 MB, files.makehumancommunity.org; skóry, oczy, brwi, włosy, ubrania, CC0) i danych MPFB2 (GitHub makehumancommunity/mpfb2, repozytorium ~89 MB; użyte tylko pliki danych CC0, nie kod GPL). Poza repozytorium, do `X:\Gra\angler-factory-src\`.
- Blender tylko w tle przez kolejkę (`heavy-queue`) do renderów clay/PBR.
