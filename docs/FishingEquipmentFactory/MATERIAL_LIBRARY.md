# Biblioteka materiałów

Plik `tools/equipment_factory/efactory/mat.py`. Wszystko powstaje z węzłów Cycles (Principled BSDF 4.x+). Nie ma pobranych tekstur, więc build jest powtarzalny offline. Mikrorzeźba jest w skali rzeczywistej: współrzędne obiektu w metrach, więc szum o skali 5200 to detale ok. 0,2 mm.

| Funkcja | Klucz w `library()` | Base | Metal | Roughness | Szczegóły |
|---|---|---|---|---|---|
| Grafit satynowy (korpus, wirnik) | body, rotor | kolor specu (~0,03) | 0 | 0,42 ± 0,05 | lakier (coat 0,45, coat rough 0,16), drobna faktura formy (bump 0,05) |
| Aluminium anodowane (szpula, akcenty) | spool, accent, accent_x | kolor specu (miedź 0,56/0,24/0,12) | 1 | 0,30 (akcenty 0,24) | anizotropia 0,55 z tangentem promieniowym wokół osi toczenia, rowki toczenia co 0,06 mm (bump z sinusa promienia) |
| Polerowana krawędź szpuli | lip | kolor anodu rozjaśniony | 1 | 0,06 | mikrorysy |
| Stal polerowana (rolka, ramię kabłąka) | steel | 0,78 | 1 | 0,10 | mikrorysy |
| Metal szczotkowany (zaślepka hamulca, korbka) | cap, crank | 0,62 / kolor specu | 1 | 0,24–0,30 | anizotropia 0,6 wokół osi części |
| Tytan (drut kabłąka) | wire | 0,54/0,53/0,52 | 1 | 0,20 | anizotropia 0,25 |
| Czernienie (śruby, przełącznik) | screw | 0,07 | 1 | 0,34 ± 0,05 | — |
| Guma (pokrętło hamulca) | drag | kolor specu | 0 | 0,72 | drobna faktura |
| EVA (gałka) | knob | 0,045 | 0 | 0,82 | pory Voronoi ~0,2 mm (bump 0,35), lekki połysk włókien |
| Plecionka (nawój) | line | kolor specu | 0 | 0,50 | połysk włókien (sheen 0,5), bump włókien |
| Nadruk | print, print_gold | 0,82 / złoto polerowane | 0 / 1 | 0,38 / 0,25 | — |

## Zużycie

Spec ma pole `wear` (dziś tylko `factory_new`). Plan: poziomy `factory_new`, `used`, `worn`. Każdy podnosi roughness na krawędziach (krzywizna z bake'a AO/curvature), dodaje przetarcia anodu do metalu na polerowanej krawędzi i główkach śrub oraz brud w zagłębieniach. Kolory i chropowatość pozostają funkcją specu, nie ręcznym malowaniem.

## Gra

Do gry materiały trafiają przez **bake** (kolor, ORM, normal 4096 → 2048 na UV LOD-u gry). Ten etap jest jeszcze niezrobiony. Do tego czasu eksport GLB odłącza proceduralne wejścia i zostawia stałe współczynniki: kolor, metaliczność, chropowatość bazowa. Rowki toczenia, pory EVA i splot plecionki są więc w GLB niewidoczne. Znany błąd: połysk włókien EVA eksportuje się jako biała warstwa sheen, przez co gałka w GLB jest za jasna. Naprawi to bake albo zerowanie sheen przed eksportem.

## Przynęty na haczyk (`efactory/bait_mat.py`, tylko węzły, bez pobranych tekstur)

Wykończenia haczyków (`FINISHES`): nikiel, black nickel, brąz, czerwony lakier, złoto, PTFE (matowy szary).

| Materiał | Zrobione z |
|---|---|
| robak | kolor z atrybutu „Col” (pierścienie, siodełko, pręga) z drobną zmiennością; SSS 0,45; plamisty mokry płaszcz (coat 0,3–0,9 z szumu); cienka warstwa 320 nm (opalizacja kutykuli); bump bruzd |
| czerwiak | kremowy z „Col” (cień jelita, czarne haczyki gębowe); SSS 1,0 o promieniu (1, 0,78, 0,5) |
| kukurydza | „Col” (kiełek, trzonek); chropowatość 0,3, coat 0,8, SSS 0,9 |
| kulka | baza stała ze specu; szum plam; cętki: woronoj zaburzony szumem, losowy rozmiar i odcień komórki; bump ziarna i porów; sheen |
| chleb | „Col” (cień w porach); bez połysku |
| plecionka | bump splotu z UV (ping-pong) |
| stoper | przezroczysty plastik |
| linijka | satynowa stal, czarny tusz |
| ziarno (v0.2: groch, kasza) | „Col”; SSS, coat, bump skórki |
| konopie | „Col” (łuska z siateczką, biały środek w szczelinie); twarda błyszcząca łuska |
| pellet | „Col” (mączka, ciemne drobiny); matowy, bump porów |
| ciasto | „Col”; matowe, miękki SSS, bump od palców |
| chityna (chrabąszcz, puszki głowowe) | „Col” (pokrywy, nalot, białe trójkąty); chropowatość 0,45, coat 0,22, sheen 0,15, bump |
| pędrak | „Col” (przezroczysty kremowy, ciemny worek tylny, przetchlinki); SSS, mokry |
| miękkie ciało (jętka) | „Col”; SSS |
| skrzydło | membrana: transmisja 0,55, cienka warstwa, plamy z „Col”, żyłki z UV skrzydła (`_wing_veins`), bez culling |

Do GLB (v0.2) idzie wypalony materiał (`bait_bake.py`): kolor, normalne i ORM (chropowatość) z pełnego materiału Cycles na nowe UV siatki gry, 512 px (owady i skórka 1024 px). Nie przechodzą: SSS, coat, cienka warstwa. Transmisja skrzydeł przechodzi od 0.3.1 jako alfa (specyfikacja `translucent`: drugi materiał BLEND na tych samych teksturach, alfa z jasności koloru). Żywiec zachowuje materiał modelu ryby z gry.
