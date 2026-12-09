# Studium referencji: kołowrotek spinningowy 3000 (generator V0.2)

## Zasady

- Projekt KAMINARI RAIDEN jest własny. Z referencji bierzemy proporcje typu (jak duża jest skrzynia względem szpuli, jak daleko jest stopka, gdzie leży oś korbki), nie kształt konkretnego modelu.
- Nie kopiujemy wzornictwa, znaków ani tekstur żadnego producenta.
- Zdjęć nie ma w repozytorium. Leżą w `X:\Gra\equipment-factory-builds\_refs\commons\` i służą wyłącznie do pomiarów.

## Modele premium wskazane przez użytkownika

Chodzi o Shimano Stella i Vanquish oraz Daiwa Exist i Certate. Na Wikimedia Commons nie ma ich zdjęć na wolnej licencji: sprawdzone 2026-12-09, kategoria „Fishing reels”. Zdjęć producentów i sklepów nie pobieraliśmy, bo nie mają licencji pozwalającej na użycie.

Dlatego główną referencją konstrukcyjną jest typ, nie model: nowoczesny kołowrotek z przednim hamulcem w rozmiarze 2000–3000. Źródłem są poniższe wolne zdjęcia. Najważniejsze z nich to *Fishing reel 2025 G1* (prawie boczny widok, CC BY 4.0) oraz cztery widoki Daiwa Freams 2500 (CC0).

## Zdjęcia (Wikimedia Commons, licencje sprawdzone przez API 2026-12-09)

| Plik | Licencja | Autor | Użycie |
|---|---|---|---|
| Fishing reel 2025 G1.jpg | CC BY 4.0 | George Chernilevsky | główny widok boczny: proporcje skrzyni, szyjki i stopki, oś korbki |
| Daiwa frearm 2500 1–4.jpg | CC0 | JaredMcKenzie | 4 widoki tego samego kołowrotka 2500: rotor, kabłąk, pokrywa |
| Twinpower C3000.jpg | domena publiczna | Musky~jawiki | szpula i rotor 3000 w ujęciu 3/4 |
| Two spinning fishing reels on pier.JPG | domena publiczna | Juliancolton | kołowrotek na wędce (położenie stopki) |
| Moulinet carpe.JPG | domena publiczna | Epop | kołowrotek na wędce |
| Fishing-spinning-reel.JPG | CC BY 3.0 | Jonathan Ewen, Stephen Ewen | widok boczny na wędce |
| Stationaerrolle.jpg, Haspelsnelle.jpg, Fishing reels.JPG | CC BY-SA 3.0 | F.-C. Baum, Thoger, Micki | tylko podgląd proporcji |
| Vnitřní část navijáku Morpheus BR 4000 01–13.jpg | CC BY-SA 4.0 | Pohled 111 | wnętrze skrzyni (przekładnia, łożyska); tylko do zrozumienia konstrukcji |

Licencje CC BY i CC BY-SA wymagają uznania autorstwa tylko wtedy, gdy rozpowszechniamy samo zdjęcie lub utwór zależny. My mierzymy zdjęcia, nie kopiujemy ich i nie wysyłamy z grą.

## Pomiar (ręczny, punkty orientacyjne na zdjęciu Fishing reel 2025 G1)

Skalą jest średnica przedniej wargi szpuli D (u nas 48 mm). Zdjęcie ma perspektywę 3/4, więc odchyłki rzędu ±10 % są możliwe.

| Wielkość | Zdjęcie | Model V0.2 |
|---|---|---|
| Wysokość skrzyni (w poprzek osi) | ≈ 1,0 D | 1,03 D (−25,7…+19,5 mm wokół osi) |
| Długość skrzyni (od rotora do ogona) | ≈ 0,9 D | 0,91 D (43,6 mm) |
| Od osi szpuli do siedziska stopki | ≈ 1,55 D | 1,67 D (80,2 mm) |
| Długość stopki | ≈ 1,25 D | 1,25 D (60 mm) |
| Oś korbki względem osi szpuli | ≈ 0,35 D w tył, na wysokości osi | 0,36 D w tył, 2,5 mm w stronę od stopki |

## Czego jeszcze nie zrobiono

Automatyczne dopasowanie nie istnieje. Nie ma sylwetek z OpenCV, IoU ani odległości Chamfera, kamera nie jest dopasowana do zdjęć, a parametry nie są optymalizowane w SciPy. Pomiar powyżej to odczyt punktów ze zdjęcia, nie dowód dokładności. To następny krok (VISUAL_QA.md, V0.2 → V0.3).

# Wędki: studium referencji (generator rod_spin V0.2, 2026-12-09)

Przejrzane w przeglądarce kategorie Wikimedia Commons „Fishing rods” i „Fishing rods (details)” oraz wyszukiwanie plików (przelotki, uchwyt, rękojeść, szczytówka). Licencje sprawdzone przez API. Nic nie zostało pobrane na dysk: zdjęcia oglądałem tylko w przeglądarce.

| Plik | Licencja | Autor | Co z niego wzięto |
|---|---|---|---|
| Fujiguides.jpg | CC BY-SA 4.0 | Drakedm09 | luźne ramy przelotek, jedno- i dwunożne |
| Fair Play Spin Grafiet Special 4g 1m88.jpg | CC BY-SA 4.0 | Jan Bassez | cała dwuskładowa wędka ultralight w widoku z boku: przelotki z krótkimi omotkami, szczytówka, nasuwka, korkowa rękojeść |
| A spinning reel on a rod.jpg | CC0 | JaredMcKenzie | kołowrotek 3000 na wędce: rękojeść przednia z EVA, kaptur, omotki z paskami ozdobnymi przy zaczepie |
| Rodgrips.jpg, Rodblankimage.jpg | CC BY-SA 4.0 | Drakedm09 | nic: same pianki i goły blank |

Wnioski użyte w V0.2:
- Ramy małych przelotek to **tłoczony pas**, nie drut. Noga jest wyraźnie szersza od drutu i wygina się z płaskiej, długiej, zwężającej się stopki. Dlatego V0.2 robi stopkę i nogę z jednego pasa, który w stopce jest wygięty po obwodzie blanku i prostuje się, gdy odchodzi od blanku.
- Dwunożne ramy na zdjęciu to pasy z wyraźną szerokością. W V0.1 nogi były cienkimi drutami.
- Omotki są krótkie: kończą się tuż przed miejscem, gdzie noga odchodzi od blanku. Żywica tworzy przy tym przejście, a nie stopień.

Czego nie ma: wolnego zdjęcia nowoczesnej przelotki zbierającej typu K/KL z bliska ani nowoczesnego uchwytu rurowego z kanałem i oknem. Rama „KL-podobna” (szeroki środnik z przetłoczeniem rozchodzący się na dwie nogi), kanał pod stopkę i okno na blank są więc **własnym projektem (W)** opartym na ogólnej wiedzy o tych częściach, nie pomiarem. Proporcje wędki nadal nie są dopasowane do zdjęć liczbowo: zdjęcie Fair Play przedstawia inną klasę (1,88 m, 4 g).
