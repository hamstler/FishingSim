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

**Stan V0.1 (2026-12-09)**: zaakceptowane przez użytkownika (kształt ciała), opis: [ANGLER_V01.md](ANGLER_V01.md). Odstępstwa od planu: siatka bez subdywizji (26,8 tys. trójkątów, LOD w V0.4); kanał chwytu dłoni przeniesiony do V0.5 (potrzebuje póz wędkarskich); tułów nie jest wyrównywany do T-pozy gry (różne konwencje stawów), tylko kończyny.

## Dalej (każde po akceptacji poprzedniego)

- **V0.2 ubranie wędkarza**: koszula flanelowa, kamizelka z kieszeniami, spodnie, czapka, buty. Ubrania CC0 MakeHuman dopasowane do ciała albo własne powłoki (offset od skóry + szwy). QA: przenikanie skóra–tkanina w każdej pozie (0 przy 1 mm).
  **Stan V0.2 (2026-12-09)**: zaakceptowane jako baza dla V0.3 („Tak, zaczynaj V0.3”), opis: [ANGLER_V02.md](ANGLER_V02.md). Ubrania CC0 MakeHumana dopasowane własnym kodem (`outfit.py`). Test przenikania: 10 z 11 par bez przebić > 1 mm (23 animacje × 12 klatek, poza modelowa), w dużej części dzięki usunięciu niewidocznej powierzchni pod ubraniem; skóra wychodzi na brzeg kołnierza w jednym miejscu do 7,8 mm w 45 klatkach (FAIL). Po pierwszym pokazie naprawione dziury: czoło pod rondem, kark, mankiety, bok szyi pod kołnierzem. Otwarte: szczeliny na wylot przy przednich brzegach kamizelki. Rozciągnięcia spodni i kamizelki w skłonach i przysiadach (rig_qa do 8 %) czekają na korekty w V0.5. Ubranie V0.2 (siatki MakeHumana 1,5–4 tys. trójkątów) zostanie w V0.3 zastąpione gęstszym, więc szczeliny przy kamizelce zamyka V0.3.
- **V0.3 detal fotorealistyczny** (dopisany 2026-12-09 na prośbę użytkownika, po pytaniu, czy model ostatecznie będzie fotorealistyczny). Przed wejściem do gry, żeby gra, LOD i materiały HDRP robić raz, na ostatecznych siatkach i teksturach. Uczciwie: nie ma darmowych skanów ludzi na CC0, więc celem jest poziom dobrych gier wędkarskich, nie poziom skanów (MetaHuman). Szacunek (W): 2–3 razy więcej pracy niż V0.2.
  1. **Ubranie z fałdami**: siatki gry gęstsze (koszula, kamizelka, spodnie rzędu 8–15 tys. trójkątów każda zamiast 1,5–4 tys.; zagęszczenie kamizelki już w V0.2 zmniejszyło przebicia przy kołnierzu z 7,8 do 2,7 mm). Symulacja tkaniny w Blenderze (w tle, przez kolejkę) w pozie modelowej daje wersję high-poly z fałdami, które są wypalane do normal map i AO siatki gry. Szwy, mankiety z guzikami, patki i kieszenie kamizelki jako geometria albo w normal mapie. Fałdy są statyczne (z pozy modelowej). Fałdy zależne od pozy (mapy zmarszczek mieszane wg kąta stawu) wymagają własnego shadera HDRP: opcja, nie obietnica.
  2. **Materiały tkanin**: zdjęciowe zestawy CC0 (Poly Haven, ambientCG) w 4K: splot flaneli, płótno kamizelki, bawełna spodni, skóra butów, filc kapelusza; krata koszuli malowana przez generator na splocie ze zdjęcia; mapa detalu splotu kafelkowana w HDRP.
  3. **Skóra**: bazowa tekstura MakeHumana (CC0, 2048 px) zostaje kolorem; dochodzą mikrodetal (pory, zmarszczki mimiczne, zarost) w mapie detalu, mapa szorstkości (strefa T, usta) i profil rozpraszania podpowierzchniowego HDRP (uszy i nos prześwitujące pod światło). Gęstość tekseli twarzy zmierzona na starcie etapu, cel (W) podany w raporcie.
  4. **Włosy, brwi, rzęsy**: karty pasm wygenerowane z krzywych włosów Blendera i wypalone (alfa, głębia, korzeń–końcówka, ID pasma) pod shader włosów HDRP, zamiast obecnych prostych kart MakeHumana.
  5. **Oczy i usta**: rogówka z refrakcją (shader oka HDRP), linia łez i cień powieki; zęby i język z paczki CC0 MakeHumana (`teeth`, `tongue`, już pobranej), wnętrze ust zamknięte.
  6. **QA** (progi jak w V0.2 i nowe, W): przenikanie 0 przy 1 mm we wszystkich 23 animacjach, w tym kołnierz; brak prześwitów na wylot na zbliżeniach Cycles (głowa, kołnierz, mankiety, brzegi kamizelki, buty); rendery z oświetleniem HDRI (dzień, złota godzina) i zbliżenia twarzy, dłoni i tkanin; budżet LOD0 (W) do 80 tys. trójkątów, tekstury 4K na zestaw materiału; porównanie ze zdjęciami prawdziwych wędkarzy tylko do oceny (nie kopiowane, nie w repozytorium).
  Przed startem: lista konkretnych zestawów CC0 do pobrania (nazwa, źródło, rozmiar) do zgody użytkownika.
  **Stan V0.3 (2026-12-09)**: w toku, opis: [ANGLER_V03.md](ANGLER_V03.md). Pobrane za zgodą użytkownika 181,9 MB CC0 z Poly Haven (4 zestawy tkanin 4K, 2 HDRI 2K); zęby i język dopasowane. Szczeliny przy kamizelce zamknięte: nowe `see_qa.py` (czy widać usuniętą powierzchnię, 48 widoków) daje 0 dziur; kamizelka dopasowana bliżej koszuli (odstawała średnio 24 mm). `cloth_qa` z poprawioną orientacją (cała skóra, także usunięta) pokazał, że brzeg kołnierza z V0.2 dalej wychodzi (21/276 klatek, 9,3 mm). **2026-12-10**: kołnierz to teraz sztywny pas (wagi uśrednione wokół szyi), wagi koszuli wygładzone. Kołnierz już nie przebija; zostało 19/276 klatek do 2,49 mm na przodzie barku w skrajnych pozach (próg 1 mm: FAIL). Koszula przez kamizelkę: 0. Fałdy z symulacji tkaniny w Blenderze (`folds.py`) wypalone do normal map i AO koszuli, spodni i kamizelki. **2026-12-10, na prośbę o „model ultra realistycznego człowieka”**: skóra 4K liczona z geometrii (twarz 6,3 px/mm zamiast 1,85; pory, zmarszczki, zarost, szorstkość strefowa), nowe oczy z rogówką i refrakcją, fryzura i brwi z kart pasm (`skin.py`, `eyes.py`, `hair.py`); szkielet bez zmian; QA jak w v03g. Jasna plama na szyi z renderów okazała się błędem normalnych w `render.py` (poprawiony). Włosy mają 105 tys. trójkątów (LOD w V0.4). **2026-12-10, build v03l**: skóra na przodzie barku już nie przebija (nowe `weight_fit.py`: wagi 14 ukrytych wierzchołków dobrane programem liniowym w 552 klatkach), więc `cloth_qa` przechodzi w całości (0 przebić > 1 mm we wszystkich parach), `see_qa` 0. Tkaniny ze zdjęć (Poly Haven CC0, `fabric.py`): len koszuli, dżins spodni, płótno kamizelki i kapelusza, skóra butów, każda jako zmienność grubsza w obrazku części i mapa detalu HDRP (nitki) na drugim zestawie UV; kawałki koszuli ustawione pionowo (splot wzdłuż rękawa). Siatka V0.3 finalna (przekazana angler-anim). **v03m**: mniejsza dłoń na decyzję użytkownika (180 mm zamiast 200, w kostkach 85 mm zamiast 95, palce smuklejsze; szkielet bez zmian poza długościami kości dłoni). Następne: gęstsze ubranie.
  **Ostateczny wygląd, statycznie (2026-12-11)**, opis: [ANGLER_FINAL_LOOK.md](ANGLER_FINAL_LOOK.md). Na prośbę użytkownika („ostateczny wygląd, ultrarealistyczny człowiek”), z buildu v03m:
  - skóra: opalenizna z pleneru, plamiste zaczerwienienie, naczynka, ciemniejsze wargi, piegi i znamiona, żyłki na dłoniach;
  - oczy: ciemniejsza tęczówka, menisk łzowy, gałka cofnięta pod powiekę (wcześniej przebijała górną powiekę);
  - koszula: krata prosto na kawałkach wykroju (bez daszków na barkach);
  - nowe `final_look.py`: zdjęcia w Cycles (HDRI, studio, głębia ostrości, wygładzona siatka).
  Build `final_v4`, QA bez nowych błędów (see_qa 0, cloth_qa 0).
- **V0.4 w grze**: wędkarze nad wodą i ciało gracza zamiast modeli Meshy, LOD, materiały i shadery HDRP (skóra, włosy, oko, tkaniny), dopasowanie miednicy, smoke i rendery.
- **V0.5 animacje wędkarskie**: rzut, zwijanie, zacięcie, hol. Ruch sterowany fizyką wędki (obroty korbki = zwinięta żyłka, łuk rzutu = siła). Kontakty dłoni z rękojeścią i gałką mierzone w mm, kolizje palców z kołowrotkiem w każdym kącie korbki.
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
