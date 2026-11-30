# Fishfold · plan wdrożenia topografii 20 łowisk

Plan jest specyfikacją produkcyjną dla Unity 6. Każde łowisko ma oddać konkretny układ brzegu, dna i siedlisk z [atlasu](ATLAS_LOWISK.md). Dane wyglądu, fizyka, mapa pod M i zachowanie ryb mają opierać się na tym samym terenie. Dokument wykorzystuje angielskie nazwy oraz kolejność z [listy łowisk](FISHFOLD_NAZWY.md). Wymiary, głębokości i współrzędne w dotychczasowych szkicach opisują przykłady grywalnych układów. W wariancie opartym na geodanych zastępują je metry i współrzędne z wybranego obszaru.

## Standard topografii · wzorzec Walden Pond

- **Wybrany obszar w skali 1:1.** Dla małego jeziora można objąć cały akwen. Dla dużego jeziora wybrać zatokę, przesmyk lub fragment wybrzeża z naturalnymi granicami. Zachować rzeczywiste odległości i wysokości w wycinku. Przesunięcie początku układu, obrót i ustawienie poziomu wody na Y = 0 nie zmieniają skali.
- **Rzeźba lądu i obrys wody.** Użyć najlepszego dostępnego modelu terenu (docelowo siatka około 1 m) i zweryfikować kontur na ortofotomapie. Zachować położenie wysp i cieśnin oraz rzeczywiste nachylenia skarp, płycizn i plaż. Ortofotomapa pomaga także rozróżnić las, otwarte brzegi i mokradła. Roślinność i materiały dobrać do każdego łowiska.
- **Dno.** Gdy dostępne są dane sonarowe, izobaty lub punkty pomiarowe, zachować położenie głęboczków i spadków dna. Interpolować między pomiarami. Tam, gdzie danych brakuje, udokumentować szacowany obszar i sposób jego uzupełnienia. Rozdzielić krok rastra wynikowego od rozdzielczości danych źródłowych.
- **Jeden teren dla gry i mapy.** Rendering, głębokość dla zestawu i łodzi, przejezdność, izobaty i pozycja gracza na mapie pod M korzystają z tego samego układu współrzędnych i terenu. Walidacja obejmuje porównanie z QGIS oraz ujęcia z oczu gracza i z góry. Przejścia łodzi, wejścia z brzegu i rzuty przy płyciźnie sprawdzić w grze.

Prototyp referencyjny Walden Pond obejmuje 1 200 × 900 m. Łączy model lądu LiDAR o kroku 1 m, ortofotomapę 15 cm/px i dno interpolowane z mapy sonarowej. Te liczby opisują jakość i zasięg prototypu. Dla pozostałych łowisk zapisać rzeczywistą rozdzielczość oraz licencję każdego źródła. [Ortofotografia MassGIS](https://www.mass.gov/info-details/massgis-data-2025-aerial-imagery) · [Batymetria Walden Pond](https://www.mass.gov/doc/walden-pond/download)

## 1. Jak działa obecny generator

| Element | Stan w projekcie | Zmiana potrzebna do wdrożenia |
|---|---|---|
| `Lake.cs` i `LakeTerrain.cs` | `LakeTerrain` ładuje z `surface.ffh` wysokość, odległość ze znakiem od brzegu i opcjonalne siedliska. `Lake` wykorzystuje te dane w zapytaniach o teren i zachowuje generator dla starszych map. Nominalny obszar używany przez część systemów to 380 × 320 m. | Wypiekać geodane do istniejącego formatu. Przenieść granice na poziom instancji mapy, zanim pełnowymiarowy raster trafi do gry. Ustawić stanowiska, pomosty i drogi względem rzeczywistego brzegu. |
| `WorldView.cs` | Siatka terenu ma w nominalnym obszarze podział 2,5 m. Profil terenu i tekstury zależą od zapytań do `Lake`. Maska głębokości dla wody jest dziś zapisana w bajcie i skalowana do 16 m. | Utrzymać istniejący rendering i materiały. Zagęścić siatkę tylko w pasie brzegu i przy strukturach. Przed mapą głębszą niż 16 m przenieść skalę głębokości do parametru mapy i zaktualizować dekodowanie w shaderze wody. Przy okazji ocenić format R16. |
| `LakeChart.cs` | Zarys, izobaty, rośliny i znacznik gracza wynikają z bieżącego `Lake`, a rozmiar planu jest oparty na stałych granicach. | Obliczać wymiary i projekcję planu z granic danej mapy. Porównać współrzędne znanych punktów w świecie i na mapie pod M. |
| `Player.cs`, `Boat.cs` i `Fishing.cs` | Ruch gracza, łódź oraz żyłka czytają wysokość i głębokość. W kilku miejscach używany jest wspólny pomost w stałej pozycji. | Przenieść środek, kierunek, wysokość i obrys pomostu do danych mapy. Uwzględnić ten sam obrys dla ruchu, odgłosu kroków, łodzi, żyłki oraz planu łowiska. |
| `Forest.cs`, `Camp.cs`, `Mayflies.cs`, `DayCycle.cs` | Rozmieszczanie lasu, obiektów i części efektów sięga po stałe granice `Lake`. | Zastąpić je granicami instancji. Losowanie oprzeć na stabilnym ID, wersji danych i ziarnie. |
| `GameRoot.cs` i `Smoke.cs` | Punkt startu i wiele ujęć testowych jest położonych względem wspólnego pomostu. | Użyć zapisanych stanowisk, kierunku patrzenia i punktów kamery z definicji mapy. |

Przy wdrożeniu zacząć od referencji do `Lake.XMin/XMax/ZMin/ZMax`, `OnPier` i `WorldView.PierDeck`. Stan zapisu, zasoby ekranów ładowania i kolejność obecnych łowisk nadal odczytują dotychczasowe identyfikatory. ID map 11–20 w tabelach poniżej są propozycjami kluczy technicznych.

## 2. Format danych jednej mapy

Każda mapa ma katalog `Terrain/<id>/`. Poniższa tabela opisuje proponowane dane wejściowe importera, w tym `map.json`. Do gry importer zapisuje `surface.ffh` dla obecnej klasy `LakeTerrain` i raport walidacji. Zewnętrzne geodane i projekty QGIS przechowywać jako źródło produkcyjne.

Raster wynikowy `surface.ffh` zawiera 35 m otoczenia poza granicą grywalnego prostokąta z każdej strony. Wczytywanie odejmuje ten margines od pełnego zasięgu rastra. W QGIS należy przygotować dane także dla tego pasa. W przypadku testowego Walden Pond zewnętrzny margines powstał przez przedłużenie skrajnych próbek, żeby sprawdzić większy zasięg w grze.

| Dane w paczce mapy | Format i znaczenie |
|---|---|
| `map.json` | `formatVersion`, `id`, `nameKey`, `seed`, `boundsXZ` w metrach, rozmiar rastra i krok siatki, `waterY`, zakres głębokości kodowanej dla shadera, ścieżki do plików, wariant wody i lista punktów. Poziom dostępu pobierać z reguł progresji. |
| `height.f32` | Siatka Float32 little-endian, metry. Wiersze rosną w kierunku +Z świata, kolumny w +X. Przy danych próbkowanych na węzłach `width = 1 + (xMax − xMin) / step`. Analogicznie dla Z. Pierwsza próbka leży w `(xMin, zMin)`; wartości muszą być skończone. |
| `water-mask.png` | Maska 8-bit dla połączonego akwenu. Uzupełnia znak wysokości i wyklucza odcięte zagłębienia lądu. Kontur `Y = 0` w obszarze akwenu musi zgadzać się z maską. |
| `habitat.png` | RGBA z niezależnymi maskami w zakresie 0–255. R określa udział twardego dna, G miękkiego mułu, B roślinności wodnej, A lasu. R + G maks. 255, pozostała część to materiał obojętny dla ryb. Materiały brzegu korzystają z obecnych tekstur i parametrów `ShoreMix`. |
| `flow` dla map z nurtem | Opcjonalna siatka dwóch składowych wektora X/Z w m/s; poza korytem prędkość dąży do zera. Pierwsze trzy mapy działają bez tego pola. |
| `points` i `polygons` | Punkty startu, brzegi pomostu, oś i szerokość mostu, slip, miejsca rzutu, ścieżki, granice ruchu i obszary bez roślinności. Dodatkowo punkty charakterystyczne, kamery testowe, strefy bez połowu oraz punkty emisji dźwięku. |
| `sources.md` | Obszar źródłowy, zbiór i wersja, licencja, wymagane oznaczenie, data pozyskania, układ współrzędnych, krok oryginalnych danych i opis własnych zmian. Oddzielnie zapisać pochodzenie każdej tekstury, ortofotomapy i danych batymetrycznych. |

**Konwencje w Unity.** Jedna jednostka to metr. X rośnie w prawo na planie, Y do góry, a +Z ku górze planu w aktualnym `LakeChart`. Rzut rastra w QGIS trzeba dopasować do tej orientacji przed eksportem. `waterY = 0` w bazowym wariancie. Głębokość to `max(0, waterY − height)` w obrębie akwenu. Fale są odchyleniem od poziomu odniesienia. Współrzędne powierzchni pomostu zapisuje się osobno od dna. Dane mapy pod M mają jawny obrót północy, jeśli geodane obrócono przy kompozycji łowiska.

### Pierwszy plik wejściowy

Szkic Bellcliff Lake poniżej zachowuje pozycję starego pomostu. Współrzędne XZ podano w metrach. Główna elipsa to obrys wody, przed odjęciem poligonu wyspy i ręcznym dopracowaniem brzegu. Proponowana nazwa pola jest częścią projektu formatu.

```json
{
  "formatVersion": 1,
  "id": "jezioro",
  "nameKey": "fishery.bellcliff_lake",
  "seed": 1041,
  "boundsXZ": { "xMin": -190, "zMin": -220, "xMax": 190, "zMax": 100 },
  "raster": { "step": 1, "width": 381, "height": 321 },
  "waterY": 0,
  "waterDepthEncodingMax": 16,
  "outline": {
    "centreXZ": [0, -80],
    "radiiXZ": [140, 82],
    "islandCentreXZ": [-34, -72],
    "islandRadiiXZ": [12.5, 8]
  },
  "depthTargets": [
    { "xz": [0, -12], "depth": 2 },
    { "xz": [-14, -73], "depth": 5 },
    { "xz": [60, -119], "depth": 10 }
  ],
  "pier": { "buildFromXZ": [0, 6.2], "buildToXZ": [0, -4.2], "width": 3.2, "deckY": 0.62 },
  "spawn": { "positionXZ": [0, 4.5], "yaw": 180 },
  "cameraPointsXZ": [[0, 1], [115, -26], [-63, -75]]
}
```

**Reguła wypiekania prototypu.** Odjąć wyspę od poligonu wody. Wyliczyć odległość od najbliższego brzegu, łącznie z brzegiem wyspy. Rozpocząć od profilu miękkiego zejścia, a potem użyć izobat i punktów głębokości jako więzów interpolacji. Przejazd po obu stronach wyspy sprawdzić na rastrze. Głębokość musi zejść płynnie do zera przy konturze wody. Na lądzie zaznaczyć skarpę po stronie dodatniego X, kaplicę na wyspie i siatkę ścieżek. Parametry `outline` i `depthTargets` są danymi do przygotowania terenu, które wypiekają się do `height.f32` i `water-mask.png`. Przy imporcie w grze wartości odczytuje się z wypieczonych danych.

## 3. Proces tworzenia mapy

1. **Wybrać grywalny fragment.** W QGIS zaznaczyć jeden motyw, np. przystań i wyspę z kaplicą, a potem dwa alternatywne stanowiska. Wybrać pole widzenia z brzegu oraz jeden kadr z łodzi. Przed modelowaniem zaznaczyć koryto, cieśninę, wyspy, tereny niedostępne i połączenie stanowisk.
2. **Przygotować rzeźbę lądu.** Przeprojektować DEM do lokalnego układu metrycznego, przyciąć geometrię i zsunąć teren tak, żeby lustro wody miało poziom odniesienia 0. Najpierw utrwalić czytelne elementy, np. skarpę i siodło między wyspami. Podczas kompresji odległości utrzymać sensowne nachylenia w miejscach chodzenia. Żwir, skały i roślinność zbudować z warstw materiałów, masek i obiektów.
3. **Narysować brzeg i linie dna.** Użyć poligonów akwenu i wysp, wewnętrznych izobat oraz linii załamania dna. Domyślny brzeg ma pas zwilżenia, strefę brodzenia i półkę. Jako wartości początkowe przyjąć głębokość **0,4–1,2 m na 5 m od dostępnego brzegu**, **1,5–4 m na 15 m** i dalszy spadek zgodny z kartą łowiska. Trzcinowiska i brzegi skalne mają własny profil. DEM lądowy uzupełnić licencjonowaną batymetrią lub zaprojektowanymi izobatami. Opisać wybór w `sources.md`.
4. **Wygenerować wspólną siatkę.** Złączyć suchy teren i dno w jednym układzie. Zachować ręcznie wyznaczone ściany, przejścia i płaskie stanowiska. Usunąć drobne, przypadkowe jeziora i dołki na trasach. Szum detalu wprowadzać sekwencyjnie, ze stałym ziarnem i maską wygaszającą przy wejściu do wody oraz na chodnikach. Na lądzie każda wyspa i cypel powinny zachować szerokość po próbkowaniu.
5. **Osadzić infrastrukturę.** Domyślny pomost ma co najmniej 2 m szerokości i dostęp pieszy. Łódź ma czytelny punkt wodowania i co najmniej dwie długości kadłuba miejsca na manewr. Szerokość kanału dla łodzi dobierać do jej kadłuba i zachowania na wodzie. Zacząć od **5 m wolnej szerokości**, **1,2 m głębokości** i potwierdzić wynik w grze. Wydeptane ścieżki mają zwykle 1,6–2,5 m szerokości i do 12° spadku na głównej trasie. Strome brzegi zostawić dla widoku i specjalnych stanowisk.
6. **Wypiec dane i obejrzeć w Unity.** Próbkować źródłową siatkę co 1 m na terenie aktywnym. W pasie 10–15 m wokół brzegu i przy stromym uskoku testować siatkę 0,5–1 m. W odległym terenie testować 2,5–5 m i łączenia siatek bez szpar. Miejsca styków płatów próbkować ze wspólnego źródła. Dla podglądu Unity Terrain eksportować mapę wysokości RAW 16-bit z ustalonym zakresem Y i orientacją osi. Do budowanego runtime'u dostarczyć dane z nagłówkiem JSON i własną siatkę gry.
7. **Wyznaczyć identyfikatory i punkty rozgrywki.** Każda mapa ma dwa dojścia do wody, minimum trzy różne stanowiska i jedną domyślną trasę od startu do połowu. Każde z trzech stanowisk ma docelową technikę, plan głębokości i parametry dna. Powtarzalny eksport ma tworzyć te same maski i współrzędne z tych samych danych.

**Początkowe zakresy.** Pierwszy prototyp mieści się w aktywnym obszarze 380 × 320 m. Za nim zachować pas zieleni maskujący krawędź. Późniejsze mapy w specyfikacji sięgają 520 × 420 m i wymagają uprzedniego odejścia od stałych granic. Odległe tło można zrobić jako oddzielną lekką siatkę. Gęstość terenu i pokrycia roślinnego potwierdzić na sprzęcie testowym przed utrwaleniem budżetu.

## 4. Karty map i parametry generowania

Kolumny **obszar** i **dno** są założeniami do pierwszego generowania. Obszar to szerokość × długość aktywnego wycinka w metrach. Dno opisuje głębokość od lustra w metrach. Położenia podano względem umownego rzutu z góry: start przy dolnym brzegu, typowy horyzont u góry. Proporcje typu „połowa” odnoszą się do wycinka, nie do prawdziwego jeziora. Dla każdej mapy przed eksportem rysujemy poligon wody, maskę dojścia, izobaty zgodne z kartą i przebieg co najmniej jednej drogi łodzi.

### Mapy istniejące do przebudowy

| Łowisko i obszar | Brzeg i rzeźba lądu | Profil dna i stanowiska | Co musi być widoczne |
|---|---|---|---|
| **1. Bellcliff Lake** · `jezioro` · 380 × 320 m | Owalna misa. Wyspa 25 × 16 m na ok. 45% długości akwenu, odsunięta od głównej osi. Po przeciwnej stronie kamienna skarpa 16–22 m. Przy starcie wąski pas żwiru i niskie zabudowania. | Dno 1–3 m przy pomoście, 4–6 m w przejściu wokół wyspy, 9–12 m przy skarpie. Stanowiska przy pomoście, na kamiennym cyplu i od strony wyspy. Przejście dla łodzi za wyspą szerokie na min. 7 m. | Z pomostu kaplica na wyspie i skała z wieżą są dwiema oddzielnymi sylwetkami. |
| **2. Twinbasin Reach** · `staw` · 380 × 320 m | Dwa podłużne baseny z przewężeniem w połowie długości. Wyspa zawęża przejście do 12–18 m. Po jednej stronie zabrudzony kamienny mur i mokre pastwisko, po drugiej las liściasty. | W pierwszej misie 5–8 m, w końcowej 10–14 m. Próg w przewężeniu 2–3 m z obu stroną opadającą łagodnie. Stanowiska na nasłonecznionym brzegu, przy cieniu lasu i z łodzi tuż za progiem. | Z brzegu widać zanik powierzchni za wyspą. Z łodzi otwiera się druga misa. |
| **3. Reedmantle Bay** · `zatoka` · 380 × 320 m | Szeroka, niska zatoka. Cypel wystaje na 30–45 m, a ciągłe trzciny zostawiają dwa prześwity szerokie na 4–8 m. Półwysep nisko nad wodą, mało skał i dużo osłony przy brzegu. | Ławica mułowo-piaszczysta 0,5–1,5 m. Kanał 2–3 m i otwarta woda 3–5 m. Spławik w trzcinach, grunt na czystej łacie i spinning przy zewnętrznej krawędzi. | Linia trzcin i mętność wody odróżniają zatokę od otwartego toru. |
| **4. Beechfold Lake** · `gory` · 384 × 352 m | Długi podłużny akwen między dwoma stokami. Wąskie kamieniste wejście i mała osłonięta zatoka przy starcie. Grzbiet na końcu kadru do 45–65 m w skali gry. | Kamienna półka 2–4 m, skok do 8–12 m w pasie 8–15 m od brzegu, środkowa rynna 16–20 m. Stanowiska w zatoce, na prostej skalnej i nad rynną z łodzi. | Rynna biegnie w osi doliny, a zbocza schodzą do wody nierównomiernie. |
| **5. Willowdrum Isles** · `starorzecze` · 416 × 352 m | Cztery–pięć niskich wysp o różnych osiach. Trzy równoległe drogi wodne z co najmniej jednym ślepym zakolem, szerokości głównych kanałów 7–12 m. Podmokłe pastwisko i wierzby. | Wyspy otaczają półki 0,5–2 m, kanały mają 2–4 m, a w odpływie jest dół 6–8 m. Mostek przy głównej wyspie, stanowisko roślinne, czyste dno w zakolu i zewnętrzna krawędź wyspy. | W zbliżeniu wyspy mają łagodne skarpy. Na mapie pod M widać które przesmyki są drożne. |
| **6. Lowbank Narrows** · `jezioro_brzosz` · 416 × 384 m | Szeroka dolna misa z dwiema wyspami, zwężająca się ku górze 2,5–3 razy. Przy przejściu z mokrych nizin do skalnych zboczy linia brzegu załamuje się łagodnym łukiem. | Na dole 2–6 m, w gardle 8–12 m, na końcu rynny 15–20 m. Stanowisko przy wyspie, na odsłoniętej półce i w gardle z łodzi. | Otwarty pas wody i wyspy na początku, strome zbocze dopiero po minięciu przesmyku. |
| **7. Limestone Gate** · `wyrobisko` · 416 × 384 m | Kanał przy jasnych skalnych ścianach. Niewysoki mur i jasny żwir przy starcie. Zbocza 35–60 m jako tło kierunkowe, niższa plaża przy drugim dojściu. | Półki 2–4 m szerokie na 4–8 m. Zewnętrzna krawędź opada do 10–16 m, głęboka oś 20–25 m. Rzut wzdłuż ściany, przez żwirową zatokę i z kamiennej półki. | Jasny żwir pozostaje czytelny przy brzegu, a kolor wody zmienia się nad uskokiem. |
| **8. Longpine Skerries** · `pojezierze` · 448 × 384 m | 5–7 skał i wysepek o wymiarach 5–35 m, dwie z cienkimi sosnami. Jeden długi otwarty korytarz, reszta przejść osłonięta. Maks. 8–12 m reliefu głównych wysp. | Płycizny 1–3 m nad skałami. Cieśniny 4–8 m, otwarta toń 12–18 m. Osobno skała do obłowienia, rynna i bezpieczny tor łodzi. | Północny niski horyzont, porosty na skałach i wyraźne wiatrowe cienie wysp. |
| **9. Caldera Arms** · `rozlewisko` · 448 × 400 m | Duży basen przechodzi w dwa ramiona rozdzielone zalesionym cyplem. Jedna boczna zatoka ma inny łuk. Dwóch dojść nie łączyć prostą linią po brzegu, przewidzieć ścieżkę za skałami. | Głębokość 2–5 m przy cyplu i plaży, 7–12 m w pierwszym ramieniu, w bocznej zatoce 15–22 m. Stanowiska z dwóch stron cypla i z łodzi. | Odcinek otwarty i spokojna boczna zatoka wyglądają inaczej przy tym samym wietrze. |
| **10. Gravelbend Reservoir** · `zapora` · 448 × 416 m | Kręta dolina zbiornika z zaporą jako końcowym punktem orientacyjnym. Po stronie nasłonecznionej pas żwiru, po drugiej stok z ciemnymi iglakami i niewielkimi półkami. | Przy starcie 2–5 m. Główna wstęga dna 9–17 m, najgłębszy odcinek 22–28 m. Slip w osłonie i otwarty tor z zaplanowaną drogą powrotu. | Na mapie czytelny łuk doliny i pas odsłoniętego mineralnego brzegu. |

### Mapy planowane

| Łowisko i obszar | Brzeg i rzeźba lądu | Profil dna i stanowiska | Szczegół krytyczny |
|---|---|---|---|
| **11. Reedstep Basin** · `reedstep_basin` · 416 × 352 m | Północna i południowa misa spięte płytkim progiem. Niski brzeg usiany trzciną, dwa prześwity, łuk mokrej łąki. | Zatoka 0,8–2,5 m, łagodny próg 3–5 m, basen 12–18 m. Łowić przy granicy trzcin, na progu i na głębszej krawędzi. | Względny uskok w kształcie stopnia, przejście bez nagłej zmiany roślinności. |
| **12. Ashcone Cove** · `ashcone_cove` · 416 × 384 m | Leśna zatoka i mała wyspa przy wylocie. Główny kierunek kadru kończy się stonowanym stożkiem. Niski kamienisty brzeg, ścieżka przez las. | Osłonięta część 1–4 m, szyja zatoki 5–8 m, środkowy dół 12–18 m. Punkty przy plaży, ujściu zatoki i w cieniu wyspy. | Silny podział na ciszę w zatoce i falę za wyspą wynikający z ekspozycji. |
| **13. Highsedge Channels** · `highsedge_channels` · 448 × 352 m | Wysokogórski płaski brzeg z trzema pasami szuwaru i skalnym cyplem. Dwa wyznaczone kanały, za nimi otwarta woda i kontrastowe suche zbocze w tle. | Kanały 1,3–3 m, ławice obok 0,4–1,2 m, dalej 8–14 m. Łódź startuje przy osłoniętym brzegu, pieszo dostępny cypel. | Jednoznaczna droga przez szuwary widoczna na mapie pod M. |
| **14. Floodroot Basin** · `floodroot_basin` · 480 × 400 m | Niska równina zalewowa i charakterystyczna strefa pni. Dwa warianty z tej samej siatki: niski 0 m i wysoki ok. +1,0–1,4 m. Platformy i stałe wyspy pozostają osiągalne w obu. | Kanały przy niskiej wodzie 1,3–2,5 m, łachy odsłonięte. W wysokim stanie przy pniach 0,6–1,5 m, w głównych rynnach 2,5–4 m. Osobne grafy pływania i maski roślin. | Zmiana poziomu aktualizuje wodę, mapę pod M, kolizje i miejsca ryb w jednej operacji. Prototyp dwóch stabilnych wariantów ładowanych oddzielnie. |
| **15. Pumice Delta** · `pumice_delta` · 480 × 384 m | Dwie odnogi rzeki wpływają do jeziora przy łachach. Główna odnoga szeroka 8–14 m, boczna 5–8 m. Płaskie mokradła i wysunięty piaszczysty jęzor. | Dno na łachach 0,5–1,5 m, koryto 2–4 m, toń 7–14 m. Cel prototypu nurtu 0,2–0,7 m/s w korycie z płynnym zanikiem przy ujściu. | Próbka nurtu oddziałuje na spławik i zakończenie zestawu. Smuga wody oraz gradient nurtu wskazują granicę łachy. |
| **16. Shieldwall Reach** · `shieldwall_reach` · 480 × 416 m | Zatoka pomiędzy jasnymi skałami Tarczy Kanadyjskiej, jedno wąskie ukośne wejście. Wysokie kamienne ściany 30–55 m, małe stanowiska na osłoniętych plażach. | Osłonięte wejście 2–4 m, skalny próg 6–10 m, środkowy dół 18–26 m. Usługi łodzi przy alternatywnej plaży, zewnętrzny tor o dużej ekspozycji. | Skały ograniczają dojście; bezpieczne obejście jest widoczne na mapie oraz w FPP. |
| **17. Glassstone Strait** · `glassstone_strait` · 480 × 416 m | Cieśnina między dwoma skalnymi cyplami. Brzeg ma suchą roślinność. Kamienie w płytkiej wodzie wychodzą z cienia w trakcie ruchu słońca. | Żwirowa półka 1–3 m, krawędź 5–9 m i oś 18–26 m. Stanowiska: pod cyplem, na otwartym brzegu, na jego zawietrznej. | Zmiana przezroczystości nad uskokiem czytelna bez nadmiernego nasycenia wody. |
| **18. Miombo Shores** · `miombo_shores` · 496 × 416 m | Kuliste granitowe głazy, dwie małe wyspy, piaszczysta kieszeń i otwarty las miombo, z odstępami między koronami. | Pas szczelin 1–5 m, pas piasku 3–7 m, otwarta toń 13–20 m. Oddzielić obszar obserwacji pielęgnic od stanowiska wędkarskiego. | Granica jasnego piasku i ciemnej skały pokrywa się z maską siedlisk. |
| **19. Blue Rift Shelf** · `blue_rift_shelf` · 512 × 416 m | Wąski skalisty brzeg pod stromym zboczem i zalesiona dolinka uchodząca do zatoki. Podwodna półka biegnie wzdłuż prawie całego brzegu. | 1–4 m na brzegu, 6–10 m na półce, 22–30 m za uskokiem. Ryb pelagicznych szuka się łodzią w przypisanej warstwie wody. | Skala głębokości w shaderze i na mapie obsługuje pełen zakres. Zwierzęta obserwacyjne i gatunki gry respektują maski siedlisk. |
| **20. Pinefold Channels** · `pinefold_channels` · 520 × 420 m | Labirynt 6–9 wysp z łącznością dwóch głównych dróg, ukrytym zakolem i co najmniej dwoma wyraźnymi punktami orientacyjnymi. Las różnej wysokości. | Przy osłonie 1–3 m, użyteczne kanały 2–7 m, wolna toń 12–22 m. Trzy krótkie trasy łodzi dają różne stanowiska zależnie od wiatru. | Drogi są rozpoznawalne po skałach i kształcie wysp. Powrót do startu jest możliwy bez stałego śledzenia znacznika. |

## 5. Kolejność wdrożenia i odbiór

1. **Dane i zgodność.** Wprowadzić granice i pomost per mapa, zachować odczyt starszych danych. Wczytać stary profil przed i po zmianie. Upewnić się, że zmiana wyświetlanej nazwy nie przesuwa indeksu łowiska i nie zmienia zapisanej aktywności.
2. **Trzy mapy pilotażowe.** Bellcliff Lake testuje wyspę, skarpę i brzeg. Reedmantle Bay testuje łagodną wodę z roślinami. Longpine Skerries testuje nawigację, skraj płytkiej skały i LOD na kilku wyspach. Przy każdej zapisać surowe dane, szkic z izobatami, widok mapy pod M i dwa ujęcia w FPP. Po udanym odbiorze można generować pozostałe siedem istniejących wód.
3. **Dziesięć nowych map.** Podzielić prace według typu zasobów. Najpierw stabilne akweny, potem płytkie zalewisko i delta z nurtem oraz bardzo głębokie wody. Floodroot Basin i Pumice Delta są zależne od osobnej integracji fizyki.
4. **Test po każdej mapie.** Aktualny projekt Unity zbudować i uruchomić. Sprawdzić to samo stanowisko w suchy dzień, deszcz i o zmierzchu, potem porównać kadry pod M z FPP. Na trzech stanowiskach wykonać rzut, zwijanie i hol. Na mapach z łodzią wykonać wodowanie, opłynięcie przeszkody i powrót. Dla map z nurtem i zmianą lustra powtórzyć test w każdym wariancie.

| Warunek odbioru | Próg do potwierdzenia |
|---|---|
| Brzeg, wyspy i mapa pod M | W 20 kontrolnych punktach różnica brzegu względem danych źródłowych gry do 1 m w pasie detalicznym. Zgodność strony świata oraz pozycji gracza, mostu i pomostu. |
| Głębokość i fizyka | W 20 punktach pomiaru różnica pomiędzy odczytem mapy a kolizją dna do 0,15 m w paśmie grywalnym. Izobaty sprawdzić względem metody kwantyzacji etykiet. Żyłka i przynęta przy zaczepie reagują na położenie tego samego dna. |
| Ruch | Każde stanowisko i dojście wymienione w karcie zaliczone pieszo lub łodzią bez przenikania obiektu, utknięcia i skoku wysokości. Skrzyżowanie ścieżki z brzegiem jest celowe. |
| Wygląd | Na ujęciach porównawczych widać motyw łowiska z karty. Brzeg pozostaje czytelny z oczu gracza, a shader wody i trawa zachowują stabilność w ruchu. |
| Wydajność | Pomiar na trzech pilotażach w takiej samej rozdzielczości i jakości jak build odniesienia. Wstępny cel 1080p/High na RTX 3080 to 95% klatek poniżej 16,7 ms w przejściu z brzegu do łodzi. Osobno zanotować szczyt RAM/VRAM i czas wczytania. |
| Źródła | Każdy dostarczony raster lub model ma źródło, warunki komercyjne zapisane dla konkretnego pliku oraz ewentualną treść atrybucji. |

## 6. Darmowe narzędzia

**Najlepszy zestaw dla Fishfold to QGIS + Blender + obecny generator Unity.** QGIS przygotowuje układ terenu, Blender opracowuje skaliste ściany i obiekty, a Unity sprawdza teren z fizyką i widokiem z oczu gracza.

| Narzędzie | Do czego w tym projekcie | Uwagi o koszcie i publikacji |
|---|---|---|
| **QGIS + GDAL** | Przycięcie DEM, przeprojektowanie do metrów, odręczne narysowanie wysp i zatok, wyeksportowanie rastra i linii. To mój pierwszy wybór do map inspirowanych światem. | Darmowe i otwarte. Osobno sprawdzić warunki każdego zbioru wczytanego do QGIS. [QGIS](https://www.qgis.org/) · [QGIS – kadrowanie rastra](https://docs.qgis.org/testing/en/docs/user_manual/processing_algs/gdal/rasterextraction.html) · [GDAL Translate](https://gdal.org/en/stable/programs/gdal_translate.html) |
| **Unity Terrain + Terrain Tools** | Rzeźbienie prototypu, szybki podgląd stoków, praca pędzlami i ocena kadru. Eksport RAW 16-bit i próbny import do Unity 6000.6. | Oficjalne narzędzia Unity. Koszt korzystania z edytora wynika z aktualnego planu i kwalifikacji projektu. Przy imporcie sprawdzić głębię bitową, kolejność bajtów, wysokość terenu i odwrócenie osi. [Terrain Tools 6000.6](https://docs.unity.com/en-us/engine/6000.6/manual/packages-list/packages-all/pack-safe/com-unity-terrain-tools) · [Import mapy wysokości](https://docs.unity.com/en-us/engine/6000.6/manual/creating-environments/script-terrain/terrain-heightmaps) · [Plany licencji Unity](https://unity.com/products) |
| **Blender** | Ręczne opracowanie skarp, pomostów i skał, uproszczenie siatek oraz kontrola kadrów. Dobry także do elementów z przewieszeniem, których zwykła siatka wysokości nie modeluje. | Darmowy i otwarty. Licencja programu pozwala używać go do tworzenia komercyjnej sztuki. Modele i tekstury pozyskane od innych twórców wymagają oceny ich licencji. [Blender FAQ](https://www.blender.org/support/faq/) |
| **Copernicus DEM GLO-30** | Źródło szerokiej rzeźby krajobrazu. Przydatne dla sylwetki stoków i kierunku doliny, z ręcznym dopracowaniem brzegu i dna. | To około 30-metrowy model powierzchni, którego wody są w przetworzonej postaci wyrównane. Sprawdzić licencję wariantu i zastosować wymaganą atrybucję. [Katalog Copernicus DEM](https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM) · [Warunki użycia](https://dataspace.copernicus.eu/sites/default/files/media/files/2025-06/copernicus_contributing_mission_data_access_v2_cop_dem_licenses.pdf) |

Praktyczny pierwszy plik do przygotowania to szkic **Bellcliff Lake 380 × 320 m**. Zawiera jeden przejezdny akwen, wyspę 25 × 16 m, skarpę około 18 m, trzy izobaty 2/5/10 m, trzy stanowiska, punkt startu i obrys pomostu. Po wyeksportowaniu tego szkicu warto zmierzyć w Unity głębokość od końca pomostu do przeciwległej skarpy, a potem porównać ten przekrój z planem pod M i kadrem gracza.

### Pliki robocze aktywnych łowisk

Generator `tools/assets/fishery_terrain.py` opracowuje dziewięć map obok Bellcliff Lake. Każda siatka 1 m zapisuje wysokość, podpisaną odległość od brzegu i trzy maski (zadrzewienie, brzeg mineralny, strefa wilgotna). Kształty i głębokości są autorską adaptacją atlasu na obszar gry. Pliki zachowują identyfikatory łowisk z menu oraz wspólne wejście przy głównym pomoście.

```powershell
blender --background --python-exit-code 1 --python tools/assets/fishery_terrain.py -- --terrain unity/Assets/StreamingAssets/Terrain --previews build/local/fisheries/Blender
python-qgis.bat tools/assets/bellcliff_qgis.py unity/Assets/StreamingAssets/Terrain build/local/fisheries/QGIS
```

W projektach QGIS maski można włączyć nad modelem terenu. Izobaty i wysokości są w metrach względem poziomu wody. Uruchomienie gracza Unity z `FISHSIM_SMOKE=1`, `FISHSIM_NO_SAVE=1` i `FISHSIM_SMOKE_FISHERIES=1` wczytuje wszystkie łowiska kolejno, sprawdza start i głębokość przy łodzi oraz zapisuje do `FISHSIM_SMOKE_DIR` widok z pomostu, mapę pod M i kadr z suchego brzegu.
