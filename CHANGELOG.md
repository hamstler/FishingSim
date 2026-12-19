# Zmiany

## 0.23.1 (Unity 6 HDRP) · Fishfold
- Płynniejszy tor uchwytu podczas naciągu i domknięte szwy rękawów w kamerze gracza.
- Pionowe pole widzenia 78°, spokojniejsze rękawy i ograniczona widoczność lewego barku.
- Napięta żyłka przechodzi przez ostatnią przelotkę i biegnie do ryby. Ugięcie zależy od naciągu, średnicy i długości odcinka. Przy luzie linka znów reaguje na wiatr, wodę i dno.

## 0.23.0 (Unity 6 HDRP) · Fishfold
- Oburęczny rzut znad głowy w widoku gracza. Lewa dłoń przechodzi z korbki na dolnik i wraca po rzucie.
- Szersze pionowe pole widzenia (82°) i niższy chwyt dolnika.
- Płynniejsze wyhamowanie korbki. W trakcie holu ruch wędki reaguje na obciążenie żyłki.
- Zapasowe modele wędkarzy na brzegu przenoszą ciężar podczas rzutu i utrzymują stopy w miejscu.

## 0.16.0 (Unity 6) · Fishfold
- Wędkarz w grze: ręce gracza to model wędkarza spinningowego z pozą ustawioną w Blenderze. Prawa dłoń trzyma uchwyt kołowrotka, lewa gałkę korby i obraca się razem z nią przez cały obrót. Przedramię się nie łamie, a przy zarzucie wędka idzie z łokcia.
- Trzej miejscowi wędkarze na brzegu (spinning, feeder, casting) sami zwijają żyłkę i co jakiś czas zarzucają, lewą dłonią na dolniku.
- Korba kręci się do przodu (górą w stronę szczytówki), a rotor zgodnie z ruchem wskazówek zegara patrząc od przodu. Kierunek jest liczony z modelu każdego kołowrotka.
- Podłoże w 8K: siedem warstw gruntu (trawa, ściółka, piasek, ścieżka, dno, skała, śnieg) to zdjęcia 8K z Poly Haven (CC0). Nowy krok „8K” w ustawieniu Tekstury, włączany przez preset Ultra. Za pierwszym razem przygotowanie trwa ok. 25 s. Atlas kęp trawy ma 4096 px.
- Ziemia się nie powtarza: każdy kawałek podłoża czyta zdjęcie z losowego miejsca i pod losowym kątem, a granice między nimi wypadają tam, gdzie wyżej leży kamień albo kępa.
- Gęstszy las: więcej drzew na mapie i w pasie wokół niej. Wszystkie drzewa w pobliżu (do ok. 40 m) to modele z liśćmi kołyszącymi się na wietrze.
- Skały na zboczach: 19 fotograficznych skał z Poly Haven (CC0: głazy, ściany skalne, kamienie omszałe) leży w grupach na stokach i w lesie. Większa skała jest wyżej, mniejsze zsunięte w dół. Skały są pochylone ze zboczem, wkopane w ziemię i mają mech na górnych ścianach.
- Codex: długość wędki z katalogu w widoku z oczu, kolor żyłki na całym nawoju, drobne zwoje i ułożenie żyłki na szpuli z mniejszym połyskiem, kołowrotki osadzone dokładnie na stopce uchwytu, granice łowisk z wypalonego terenu.

## 0.15.0 (Unity 6) · Fishfold
- Codex: dziewięć łowisk Fishfold z wypalonym terenem i odrębnymi siedliskami przy brzegu, wąwozy i półki skalne na wysokich brzegach, głazy osadzone na brzegach.
- Nowe drzewa i krzewy z zestawu Meshy: dąb, klon, brzoza, jarząb, sosna, świerk i wierzba płacząca oraz leszczyna, dzika róża, bez czarny, dereń i jałowiec. Każdy liść jest osobną kartą w kształcie liścia gatunku, kora ma własne tekstury, a całe rośliny kołyszą się na wietrze, a liście drgają, liczone na karcie graficznej. Rosną w pobliżu gracza, a w oddali zostaje lżejszy las. Przy okazji naprawiony błąd: modele drzew z bliska nie były wcześniej w ogóle rysowane.
- Kupowanie tylko w sklepie: z ekwipunku, menu i klawiszem T można przeglądać katalog i ceny, ale kupić, sprzedać używany sprzęt albo sprzedać ryby da się tylko przy ladzie odpowiedniego budynku (podejdź i wciśnij E). Tam, gdzie wieś nie ma skupu ryb, ryby skupuje kram.
- Ryby pływają ogonem: ciało wygina się falą od głowy do ogona, szybciej i szerzej im szybciej ryba płynie. Ryba w ręku co chwilę się rzuca, a ryba na haczyku dalej wygina się na kręgosłupie od Codexa. Łuski i wzory ryb mają więcej szczegółów z bliska (rzeźba i wyostrzenie z tekstury, delikatny opalizujący połysk boków, mokry film, prześwitujące płetwy).
- Wędki i kołowrotki błyszczą mniej: lakiery satynowe zamiast lustrzanych, matowe przelotki, owijki i żyłka na szpuli, plastik i metal kołowrotków bez efektu mokrego szkła.
- Żyłka w przelotkach nie zostaje w tyle za wędką przy ruchu (rysowana po obrocie kamery) i nie przechodzi przez blank. Żyłka wychodzi z samej szczytówki, a przy zwijaniu napina się od razu (luz zbierany cztery razy szybciej).
- Kołowrotek: szpula wysuwa się i wsuwa przy każdym obrocie korbki, więc żyłka nawija się na całą szerokość szpuli. Klawisz F otwiera i zamyka kabłąk (z animacją; przy otwartym żyłka schodzi swobodnie, LPM go zamyka). Przy rzucie kabłąk otwiera się i zamyka płynnie.
- PPM podnosi wędkę także bez ryby, na stałą wysokość, dopóki trzymasz przycisk.
- W nocy liście i lakierowane wędki nie mają już białej poświaty (odbicie nieba przygasa z dziennym światłem).
- Kariera według projektu Codexa (docs/PROGRESJA_5000H.md): 100 poziomów na około 5000 godzin gry (poziom 2 = 257 XP, 18 = 10 200 XP, 100 = 771 700 XP). Zapisy przechodzą na nową krzywą z tym samym poziomem i tym samym postępem do następnego, więc nikt nie traci łowisk ani sprzętu.
- Wypuszczona ryba daje tyle samo XP co zatrzymana. Jednorazowe kompetencje dają XP: pierwsza ryba, każda metoda, połów z łodzi, nocą, z głębokości ponad 5 m, przy zawadach, długi hol, trofeum, 5/10/20/40 gatunków. Pierwsza ryba na każdym łowisku i każdy nowy gatunek w dzienniku też dają XP. Kompetencje dają na początku mało XP i rosną z etapem kariery (×1 do ×1,8), więc poziom 2 przychodzi po około 2–3 godzinach gry.
- Skup ryb z popytem: za gatunek sprzedany niedawno na tym samym łowisku skup płaci mniej (o połowę po trzech największych okazach), a popyt wraca w ciągu doby gry.
- Sklep odkupuje używany sprzęt z ekwipunku (poza częściami w zestawie) za 40% ceny, mniej o zużycie żyłki lub stępienie haczyka.
- Dziennik ma zakładkę „Kariera”: poziom, czas łowienia, XP, przychód, wydatki i netto na godzinę obok założeń etapu, następne łowisko i lista kompetencji.
- Gra nazywa się teraz Fishfold: logo ze złotym okoniem na ekranie logowania i ładowania, nowa ikona, nazwa okna, skrótów i wpisu w „Aplikacjach”. Przy pierwszym uruchomieniu pod nową nazwą konta, zapisy i ustawienia przechodzą z folderu „Fishing Sim” (nie przechodzi tylko czułość myszy), a pamięć podręczna tekstur jest przenoszona.
- Łowiska mają nazwy Fishfold: Bellcliff Lake, Twinbasin Reach, Reedmantle Bay, Beechfold Lake, Willowdrum Isles, Lowbank Narrows, Limestone Gate, Longpine Skerries, Caldera Arms, Gravelbend Reservoir. Ukształtowanie map, obozy i wędkarze zostają bez zmian. Opisy łowisk nie podają już prawdziwych miejsc.

## 0.14.0 (Unity 6)
- Wędki: nowe przelotki w prawdziwych rozmiarach (wysoka pierwsza, coraz mniejsze do szczytówkowej) z polerowaną ramką, wkładką ceramiczną, nóżkami i owijkami z nici pod epoksydem. Żyłka przechodzi przez środek każdego pierścienia.
- Każda z 27 serii wędek ma naturalny kolor i wykończenie blanku: lakier na połysk, matowy karbon, metalik, nieszlifowany karbon, lakierowany jesion, włókno szklane lub pleciony karbon 3K. Feedery i pickery mają malowane szczytówki. Wędki z drewna i szkła mają wolniejszą, paraboliczną akcję.
- Opis wędki w ekwipunku i sklepie podaje akcję, wykończenie blanku, kolor owijek i to, jak wędka się gnie.
- Kołowrotki i rękojeści: dokładniejsze materiały z bliska (korek, pianka EVA, metal, lakier). Żyłka na szpuli wygląda jak zwoje w kolorze założonej żyłki.
- Widok pierwszoosobowy pokazuje samą wędkę z kołowrotkiem, bez dłoni.
- Głazy są szare, a żwir na brzegu naturalny. Żyłka leży na deskach pomostu. Plan łowiska ma izobaty co 1 m, poziomice, roślinność wodną i zatopione drzewa.
- Dziesięć nowych krajobrazów na ekranach ładowania.

## 0.13.0 (Unity 6)
- Nowe modele z Meshy AI: łódka wiosłowa z wiosłami, spławik (waggler), koszyk zanętowy przy metodzie gruntowej, a na pomoście siatka na ryby zwisająca do wody, podbierak, rod pod z dzwonkiem i widełki z leszczyny przy brzegu.
- Żyłka ma własną fizykę: 120 punktów, bezwładność przy szybkim machnięciu wędką, bez sztywnego prostowania. Przechodzi przez pierścienie przelotek modelu wędki i jest rysowana bez schodków i przerywania.
- Łódka: podłoga i ławki mieszczą się w kadłubie, wnętrze bez szachownicy.

## 0.12.3 (Unity 6)
- Dziesięć dotychczasowych łowisk otrzymało nowe krajobrazy inspirowane rzeczywistymi jeziorami. Zmieniono obrys wody, zatoki, wyspy, głęboczki, roślinność i ukształtowanie brzegu. Poziomy dostępu i identyfikatory zapisów pozostają zgodne z 0.12.2.
- Ustawienia grafiki w zakładkach (Grafika, Efekty, Ekran i sterowanie): osobno tekstury, cienie i miękkie cienie, wygładzanie krawędzi, roślinność, okluzja otoczenia, mgła, mgła wolumetryczna (nisko nad wodą, świeci od słońca), promienie słońca, poświata, odbicia na wodzie, kolory realistyczne lub nordyckie, wyostrzanie i winieta. Ustawienia wstępne wypełniają wszystkie opcje.
- Wersja dla Windows z instalatorem (skróty, odinstalowanie) i wersja dla Linuksa (skrypt instalacji bez uprawnień administratora).

## 0.12.2 (Unity 6)
- M otwiera plan bieżącego łowiska z pozycją i kierunkiem patrzenia gracza, głębokością wody, pomostami i zabudową.
- Drzewa przy brzegu korzystają z tekstur źródłowych do 4K. Udział żwiru, piasku i ściółki zależy od łowiska.
- Ekwipunek ma gęstszą siatkę miniaturek i przełączany widok listy.

## 0.12.1 (Unity 6)
- Nowe teksturowane modele brzozy, dębu, sosny, świerku i wierzby w pobliżu gracza. W oddali las korzysta z uproszczonej geometrii.
- Sklep i ekwipunek z miniaturami sprzętu, galeria łowisk i dziennik połowów z obrotowym podglądem ryb.

## 0.12.0 (Unity 6)
- Nowy wędkarz: widoczne ręce trzymają wędkę i kołowrotek (prawa dłoń na rękojeści, lewa na gałce korbki, kręci się z nią przy zwijaniu). Poza ułożona w Blenderze pomiarem: palce zgięte do kontaktu ze skórą rękojeści i gałki, tylko obroty kości.
- Dopracowana skóra rąk: wagi palców bez ciągnięcia sąsiednich palców, kość skrętu przedramienia, gładkie mankiety.

## 0.11.2 (Unity 6)
- Wędkarz w widoku pierwszoosobowym. Żyłka przechodzi przez obracający się kabłąk, a grubość nawoju odpowiada ilości pozostałej żyłki.
- Dziesięć łowisk o rosnącej wielkości, z osobnymi progami poziomu i obsadami ryb. Panel podróży można przewijać.
- Drobniejsze skupiska liści na modelach dębów, brzóz i wierzb oglądanych z bliska.

## 0.11.1 (Unity 6)
- Mniejszy teren do chodzenia: najwyżej 10 m od wody, poza tym ścieżki, plac, okolice budynków i charakterystyczne miejsca.
- Poprawione artefakty otoczenia (z przeglądem Codexa): dalekie pnie nie świecą już na pomarańczowo, słupki latarni i drogowskazów są przeszkodami, ławki nie są czarne, łąka bez jaskrawej żółtej zieleni, okrągłe żarówki nad pomostem, łódka bez migoczących pasów.
- Woda (poprawki Codexa): bez srebrnych kresek w oddali i w deszczu, bez ciemnej plamy i jasnych łuków przy krawędziach ekranu, równe odbicie nieba.

## 0.11.0 (Unity 6)
- Start jak w nowoczesnej grze wędkarskiej: najpierw logowanie na konto (statyczny obraz łowiska), potem statyczny ekran wczytywania łowiska z nazwą, opisem, wskazówką i postępem, potem gra. Menu z kartami łowisk zastąpione panelem „Łowiska” w grze (M lub pauza).
- Szybsze wczytywanie: tekstury gruntu, zdjęcia materiałów, liście i tekstury postaci kompresowane na wątkach roboczych i zapisywane w pamięci podręcznej (texcache), więc kolejne starty tylko je odczytują; gra wczytuje tylko modele potrzebne na łowisku (wędka i kołowrotek w ręku, wioska, ryby tego jeziora) zamiast wszystkich 66 ryb i całego katalogu sprzętu.
- Grafika i modele przygotowują się w tle już podczas logowania; ekran wczytywania kończy się rozgrzewką shaderów (łowisko renderowane raz w każdą stronę, z deszczem, mgłą i rybami), więc pierwsze sekundy gry nie przycinają.
- Nowy wygląd interfejsu: płaskie ciemne panele, systemowy krój Bahnschrift, jeden ciepły akcent; HUD bez kart: godzina i pogoda w rogu, na dole długość żyłki, paski obciążenia żyłki i wędki z punktem poślizgu hamulca, hamulec w procentach i kilogramach, siła i zasięg rzutu.
- Deszcz z cienkich smug w kolorze nieba (bez białych pasów przy kamerze), horyzont zlewający się z mgłą przy zachmurzeniu, szare niebo bez beżowego odcienia.
- Z poprzednich wersji testowych: konta graczy (hasła solone i haszowane), 81 wędek i 87 kołowrotków o różnych parametrach i wykończeniu, rzut z oporem powietrza i wiatrem, zwijanie korbką (cm żyłki na obrót), włosowo cienka żyłka z odblaskiem słońca.

## 0.9.4 (Unity 6)
- Grafika przenoszona z wersji Godot: teren z siedmiu fotograficznych warstw (trawa, ściółka, piasek, ścieżki, dno, skały, śnieg), woda z falami Gerstnera, załamaniem światła, kolorem toni i pianą przy brzegu.
- Las jak w Godocie: świerki, sosny, dęby, brzozy i wierzby z kory ze zdjęć i koron z malowanych liści, krzewy, leszczyna, paprocie, głazy z mchem, kępy trawy wokół gracza.
- Rośliny przy wodzie: trzciny z pałkami, sitowie, żółte irysy, kwiaty, grzybienie białe i żółte, rdestnica.
- Niebo z rozpraszaniem światła i chmurami, łuna o zmierzchu, gwiazdy; słońce, księżyc i mgła według pory dnia; poranne opary nad wodą; deszcz i burze z błyskawicami.
- Ryby widoczne w jeziorze, kręgi po żerujących rybach, mewy, jętki wieczorem.
- Charakterystyczne miejsca map: ruina wieży na wyspie, kaplica, chata na palach, grobla ze śluzą i pomostami, wodospad, skałki.
- Wykończenie obrazu: cieniowanie AO, poświata, tonemapping ACES i nordycka gradacja kolorów.
- Mieszkańcy: własny kolor włosów i odcień skóry, połysk skóry, tkanin i włosów, przytłumione kolory ubrań.

## 0.9.3 (Unity 6)
- Modele z Meshy: 66 gatunków ryb (hol, panel złowionej ryby), budynki wsi, wędki i kołowrotki (obracający się rotor i korbka).
- Wioska z mapy (wyrównany teren pod budynkami, ulice, latarnie nocą); E: sklep, skup, targ, gildia, wędzarnia.
- Mieszkańcy z animacjami (sprzedawcy, ludzie przy pracy, przy ognisku, spacerowicze w dzień).
- Dźwięk (syntezowany: wiatr, woda, ptaki, świerszcze, deszcz, żaby, wieś, kołowrotek, hamulec, chlupot, kroki).
- Łódka (wiosłowanie, fale, kotwica, znoszenie wiatrem, echosonda), ogniska i gotowanie z premiami, łopata, siatka na owady, podrywka, grzyby i jagody, tablica ogłoszeń, akcesoria w sklepie.
- Ręce wędkarza trzymające wędkę i korbkę.

## 0.9.2 (Unity 6)
- Pierwsza wersja na silniku Unity 6 (DirectX 11 na Windows, bez Vulkana, z którym wiązały się awarie przy starcie).
- Grywalne: 4 łowiska (teren i jezioro z tych samych wzorów co w wersji Godot), woda, niebo, pora dnia i pogoda, las, pomost; zarzucanie, branie, zacięcie, hol (te same modele brań i holu), siatka, skup, sklep (wędki, kołowrotki, żyłki, haczyki, przynęty), rekordy, ustawienia grafiki, zapis gry.
- Jeszcze nie przeniesione z wersji Godot: modele Meshy (ryby, budynki, wędki, kołowrotki), wioska i mieszkańcy, łódka, obóz, narzędzia, dźwięk, ręce wędkarza.

## 0.9.1
- Budynki z Meshy w pełnej jakości: tekstury 4K i 0,45–1 mln trójkątów (granice UV nieruszane, więc obraz się nie rozmazuje), wyglądają jak oryginały.
- Gotowe siatki z LOD-ami zapisywane w pamięci podręcznej (szybsze kolejne wczytania).
- Zdjęcia przedmiotów w sklepie dołączone do gry: koniec przycięć po wyjściu z kramu; nowe zdjęcia tylko w menu lub przy otwartym sklepie.
- Dziennik przycięć: logs/hitches.txt (klatki > 50 ms z przyczynami).
- Ustawienia: poziom Ultra niska; tekstury 1K / 2K / 4K / 8K.
- Uszkodzona pamięć shaderów („Malformed smolv”) czyszczona przy następnym starcie.
- Licencja: gra prywatna, wszelkie prawa zastrzeżone (Krystian Naskręski).

## 0.9.0
- Pierwsze wydanie z instalatorami: Windows (instalator i .zip), Linux (.deb i .tar.gz).
- Wioski z budynkami z Meshy (15 modeli), gracz jako zriggowany model wędkarza z dłońmi na wędce i kołowrotku.
- Żyłka biegnie przez przelotki i nawija się na szpulę (ubywa przy wyrzucie, przybywa przy zwijaniu).
- Grunty i trawa z materiałów CC0, spokojniejsze kolory ubrań mieszkańców z daleka.
