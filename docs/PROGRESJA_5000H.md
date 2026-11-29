# FishingSim · progresja i ekonomia kariery na około 5000 godzin

## Założenia

Obecna gra zaczyna z 60 zł, przyznaje XP według masy i rzadkości ryby, wycenia ryby po cenie za kilogram i stosuje próg poziomu `60 × (poziom − 1)²`. Projekt poniżej zmienia krzywą poziomów i dopisuje źródła doświadczenia. Kwoty są w **złotych gry** i służą do porównania dostępności wyposażenia. Czas liczymy jako aktywną grę, razem z wyborem stanowiska, montażem, obsługą łodzi, połowem i sprzedażą. Tempo gracza jest wynikiem jego decyzji, pogody i skuteczności.

**Punkt docelowy to poziom 100 przy około 5000 godzin typowej gry.** Poziomy odblokowują wyprawy, szkolenia i obsługę specjalistycznego wyposażenia. Siła hamulca, udźwig i zasięg rzutu wynikają z parametrów sprzętu i warunków. Poziom rozwoju nie podnosi tych wartości bezpośrednio. Po zakończeniu kariery nadal można łowić, poprawiać rekordy i uzupełniać dziennik.

## Krzywa poziomów i przepływ pieniędzy

Każdy wiersz oznacza etap między dwoma poziomami. Tempo XP obejmuje połowy, naukę i zlecenia. Przychód obejmuje sprzedaż, wypłaty za zlecenia i nagrody za zawody. Koszt godzinowy obejmuje typowe zużycie, przynęty, dojazd i utrzymanie sprzętu. Budżet skumulowany to środki na zakupy i wymianę wyposażenia po odjęciu tych kosztów, przed wydatkami inwestycyjnymi. Nie jest prognozą stanu portfela.

| Poziomy | Czas etapu / łącznie | XP/h | XP łącznie na końcu | Przychód / koszt / netto na h | Budżet skumulowany |
|---|---:|---:|---:|---:|---:|
| 1–8 | 20 / 20 h | 90 | 1 800 | 22 / 8 / 14 zł | 280 zł |
| 8–18 | 80 / 100 h | 105 | 10 200 | 34 / 13 / 21 zł | 1 960 zł |
| 18–32 | 200 / 300 h | 120 | 34 200 | 48 / 20 / 28 zł | 7 560 zł |
| 32–48 | 400 / 700 h | 135 | 88 200 | 66 / 28 / 38 zł | 22 760 zł |
| 48–63 | 600 / 1300 h | 145 | 175 200 | 85 / 39 / 46 zł | 50 360 zł |
| 63–76 | 800 / 2100 h | 155 | 299 200 | 105 / 47 / 58 zł | 96 760 zł |
| 76–89 | 1200 / 3300 h | 160 | 491 200 | 132 / 64 / 68 zł | 178 360 zł |
| 89–100 | 1700 / 5000 h | 165 | 771 700 | 155 / 80 / 75 zł | 305 860 zł |

Próg w ramach etapu liczymy przez interpolację między sąsiednimi kotwicami. Dla poziomu `L` między `L0` i `L1`, z progami całkowitymi `X0` i `X1`, wzór to `round(X0 + (X1 − X0) × (L − L0) / (L1 − L0))`. Poziom 2 wymaga 257 XP, poziom 18 wymaga 10 200 XP, a poziom 100 wymaga 771 700 XP. W tabeli poniżej godziny są zaokrąglone i dotyczą grania w tempie referencyjnym od nowego profilu.

### Odblokowanie łowisk

| Poziom | Godziny łącznie | Łowisko | Umiejętność, która nabiera znaczenia |
|---:|---:|---|---|
| 1 | 0 | Bledzka Toń | Montaż zestawu, rzut i podstawowy hol |
| 2 | 3 | Przesmyk Windermere | Wybór stanowiska względem wiatru |
| 3 | 6 | Szuwary Tihany | Ustawienie głębokości przy trzcinach |
| 4 | 9 | Dolina Rotoiti | Prowadzenie nad kamienistym uskokiem |
| 6 | 14 | Wyspy Górnej Erne | Wybór przejścia między roślinami i wyspami |
| 9 | 28 | Wrota Lomond | Zmiana techniki między płytką misą i rynną |
| 12 | 52 | Brama Gardy | Utrzymanie przynęty na zadanej głębokości |
| 16 | 84 | Sosnowe Szkiery Inari | Łowienie z łodzi przy skalnych krawędziach |
| 21 | 143 | Ramiona Yellowstone | Rozróżnianie blisko spokrewnionych ryb i pełna dokumentacja połowu |
| 27 | 229 | Dolina Minnewanki | Planowanie rezerwy żyłki i drogi powrotu |
| 32 | 300 | Trzcinowy Próg Biwa | Przejście od lekkiej metody do spinningu na krawędzi roślin |
| 36 | 400 | Zatoka Akan | Czytanie przejrzystej wody przy małej aktywności ryb |
| 40 | 500 | Totory Titicaca | Kontrola zestawu w wąskim kanale i na otwartej wodzie |
| 44 | 600 | Zalany Las Tonle Sap | Rozpoznanie funkcjonalnych stanowisk przy różnym stanie wody |
| 48 | 700 | Delta Tongariro | Prowadzenie przynęty na granicy nurtu |
| 51 | 820 | Wschodnie Ramię | Łowienie na głębokiej półce i ustawianie łodzi |
| 54 | 940 | Małe Morze Bajkału | Dobór podejścia do skrajnie przejrzystej wody |
| 57 | 1060 | Granitowe Wyspy Malawi | Rozpoznawanie siedliska w skale i w piasku |
| 60 | 1180 | Uskok Tanganiki | Poszukiwanie ryb w otwartej toni |
| 63 | 1300 | Labirynt Saimaa | Planowanie wyprawy między wyspami i zmiana metody w trakcie |

Od poziomu 63 czas przypada na świadomy wybór specjalizacji. **63–76:** skompletowanie i opanowanie zestawów na różne głębokości, kwalifikacje regionalne i zlecenia dotyczące konkretnych siedlisk. **76–89:** zawody wieloetapowe, wyprawy łączące kilka łowisk i dokumentowanie rzadkich zachowań. **89–100:** długie cele trofealne z alternatywnymi trasami, rywalizacja z własnymi rekordami i domknięcie kolekcji wybranych przez gracza. Kamienie milowe powinny pojawiać się wewnątrz etapów. Gracz może zaliczyć dowolne cztery z sześciu równoważnych prób danej specjalizacji, dzięki czemu kariera nie zależy od jednego rzadkiego losowania.

## Za co przyznajemy XP

- **Połów.** Punkt wyjścia to obecna formuła masy i rzadkości. XP za prawidłowo udokumentowane wypuszczenie jest takie samo jak za zatrzymanie. Sama sprzedaż nie przyznaje drugiej nagrody XP. Wyprawa ma naturalnie zmienną liczbę brań.
- **Kompetencja.** Jednorazowe zaliczenia za wykonanie konkretnej czynności w warunkach, w których ma sens. Przykłady to zachowanie napięcia podczas odjazdu ryby, rozpoznanie realnego przesmyku z mapy i poprowadzenie zestawu nad uskokiem.
- **Zlecenia i zawody.** Płatność i XP przy potwierdzeniu wyniku. Proste cele lokalne, cele wielosesyjne i zawody z kilkoma trasami. Każdy cel ma warunki zależne od siedliska, metody, dostępnego sezonu gry i sprzętu. Wypłata jest zapisana razem z identyfikatorem wyniku, żeby po wczytaniu nie naliczać jej drugi raz.
- **Przykładowe tempo.** Zwykła godzina na początku może dać trzy ryby po 20 XP, średnio 20 XP z realizowanych zleceń i 10 XP z nauki lub dziennika. Późniejsza godzina może dać cztery po 27 XP, 37 XP z prób i 20 XP z dokumentacji, co daje 165 XP. Te udziały uśredniamy w serii wypraw. Porównujemy też spokojne i słabsze sesje.

## Koszty, zarobki i trwałe zakupy

| Zakup lub wydatek | Orientacyjna cena | Rola w ekonomii |
|---|---:|---|
| Podstawowa przynęta, haczyki i drobna naprawa | 2–18 zł za wydatek | Zużycie zależy od liczby rzutów, materiału, zaczepów i obciążenia. |
| Pierwsza użyteczna wymiana części | 60–140 zł | Około 4–10 h oszczędzania przy początkowym tempie netto 14 zł/h. |
| Spójny zestaw na drugą metodę | 250–550 zł | Zakup można dzielić. Części z pierwszego zestawu dają się w razie potrzeby przełożyć. |
| Wynajem łodzi lub sprzętu specjalistycznego | 20–75 zł za wyprawę | Dostęp do techniki przed zakupem. Dłuższa podróż uwzględnia wydatki i wartość spodziewanego połowu. |
| Zestaw regionalny z zapasowymi szpulami | 1200–4000 zł | Około 26–87 h oszczędzania przy 46 zł/h. Alternatywą na pierwszą wyprawę jest wynajem. |
| Własna łódź albo wyposażenie pomiarowe | 4000–18 000 zł | Trwała inwestycja, która zmienia dostępne stanowiska i planowanie wyprawy. |
| Kompletny zestaw do zaawansowanej specjalizacji | 6000–15 000 zł | Koszt jednorazowy rozkłada się na wędkę, kołowrotek i wyposażenie pomocnicze. |
| Trwałe wyposażenie na całą karierę | Cel kalibracji 150–220 tys. zł | Kilka metod, sprzęt podróżny i łódź. Przy tempie bazowym zostaje 86–156 tys. zł rezerwy po odjęciu bieżących kosztów, przed pozostałymi zakupami. |

Mechanizm sprzedaży wycenia odpowiednie gatunki według masy, kondycji i lokalnego popytu. Popyt odradza się wraz z czasem świata. Kontrakty określają, jakie ryby odbiorca przyjmie, a chroniona fauna ma miejsce w dzienniku obserwacji. Wypuszczenie ma własną wartość w XP i dokumentacji. Do połączenia dochodu z wypuszczaniem służą płatne zadania obserwacyjne i udział w zawodach.

Po nieudanej wyprawie gracz może wrócić do taniego lokalnego łowiska i użyć zestawu pożyczkowego z podstawową przynętą. Przynęty i opłaty dobieramy tak, by trzy słabe sesje z rzędu nie odcięły drogi do kolejnej wyprawy. Usługi, których wymaga wyprawa, mają widoczną cenę przed wyjazdem. Zakup sprzętu jest wyborem między parametrami i zastosowaniami. Sprzedaż używanego sprzętu ma przewidywalną wycenę zależną od stanu, z jasno pokazanym kosztem wymiany.

## Wdrożenie i sprawdzanie założeń

1. **Pomiary na istniejącej wersji.** Zapisujemy anonimowe wyniki lokalnych sesji na trzech wodach. Mierzymy XP, przychód, koszt, brania, udział trudnych holi i czas przygotowania. Najpierw sprawdzamy zakres pierwszych 20 godzin. Każda zmiana tempa ma mieć widoczną przyczynę w wynikach.
2. **Model kariery.** Symulujemy wolniejsze tempo na poziomie 70% referencji, bazowe i sprawniejsze na poziomie 135%. Jeżeli tempo XP jest proporcjonalne w każdej fazie, poziom 100 przypada odpowiednio około 7140, 5000 i 3700 h. Dostęp do wszystkich wód wypada wtedy około 1860, 1300 i 960 h. To zakresy do weryfikacji, a nie gwarancja dla pojedynczego gracza. Pieniądze liczymy osobno, ponieważ nieudane hole zwiększają koszty przy niższym przychodzie.
3. **Migracja zapisu.** Wersjonujemy krzywą XP i zapisujemy osobno dawne XP, saldo, przedmioty, rekordy i dostępne wcześniej miejsca. Progi testujemy na kopiach prawdziwych profili. Wędkarz zachowuje swoje wyposażenie, wcześniej dostępne wody i możliwość używania posiadanego sprzętu.
4. **Produkcja map.** Najpierw sprawdzamy trzy kontrastowe siedliska z atlasu. Kolejne dodajemy po zweryfikowaniu ich obsady, materiałów, mapy w grze i wypraw. Tonle Sap wymaga działających zmian poziomu wody, a Tongariro działającego wpływu prądu na zestaw. Prototypy tych mechanik warto ukończyć przed związanymi z nimi zleceniami.
5. **Test długiej kariery.** Testujemy profile kontrolne na 20, 100, 300, 1300, 3300 i 5000 h w symulacji oraz ręcznie sprawdzamy kluczowe wyprawy na każdym progu. Kontrolujemy udział najlepszej wody w zarobkach, czas do kolejnego użytecznego zakupu, ryzyko braku środków oraz liczbę niezależnych dróg do ukończenia etapu. Projekt 5000 h jest gotowy do wdrożenia dopiero po skalibrowaniu stawek w prawdziwej grze.

Dane przyrodnicze, kadry i sceny do prototypów są w [atlasie 20 łowisk](ATLAS_LOWISK.md).
