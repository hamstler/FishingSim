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

## Wędki: tekstury gry (V0.5, `cad/rod_textures.py` + `cad/rod_uv.py`)

Zamiast planowanego bake'u na UV LOD-u (P) wędki dostały **kafelkowe tekstury w prawdziwej skali**: wędka to bryła obrotowa, więc UV owinięte wokół osi blanku z całkowitą liczbą kafli dookoła daje teksturę bez szwu, w stałej gęstości tekseli, wspólną dla 198 wędek i 4 poziomów LOD (jeden zestaw 43 MB PNG zamiast osobnego bake'u na model). Kolor serii pozostaje współczynnikiem `baseColorFactor`, który mnoży prawie białą teksturę (poza korkiem, który ma własny kolor). Roughness i metallic są w ORM wartościami bezwzględnymi (współczynniki 1).

| Rodzaj | Materiał GLB | Kafel | px | Co jest w teksturze | Roughness |
|---|---|---|---|---|---|
| cork | cork | 76,2 mm (6 pierścieni) | 2048 | pierścienie 12,7 mm, każdy pod własnym kątem i odcieniem, ziarno, przetchlinki 0,3–3 mm i drobne plamki 0,05–0,25 mm, część wypełniona kitem korkowym, spoina z rowkiem między pierścieniami, AO wnęk | 0,72 (wnęki 0,86, kit 0,64) |
| eva | eva | 24 mm | 1024 | pory 0,05–0,18 mm gęsto + nieliczne 0,2–0,4 mm, grzbiety komórek ~0,4 mm, plamy | 0,76 |
| shrink | shrink | 12 mm | 1024 | koszulka „X”: dwa skrzyżowane żebra spiralne co 2 mm | 0,65 |
| rubber | rubber | 10 mm | 512 | drobna faktura | 0,76 |
| seat | seat | 20 mm | 1024 | ziarno formy, błyski wypełniacza | 0,42 |
| alu | metal_alu | 6 mm | 512 | ślady toczenia co 0,04 mm wokół osi (na denkach koncentrycznie) | 0,30, metal 1 |
| frame | metal_frame | 6 mm | 512 | szczotkowanie, mikrorysy (rzut pudełkowy) | 0,20, metal 1 |
| thread | thread, thread_trim | 6 mm (40 zwojów) | 1024 | zwoje nici 0,15 mm pod cienką żywicą | 0,17 |
| blank_f0 | blank (lakier na połysk), blank_tip | 40 mm | 1024 | skórka pomarańczy, ślad spirali szlifowania pod lakierem | 0,17 |
| blank_f1 | blank (matowy karbon) | 20 mm | 1024 | satynowe ziarno | 0,55 |
| blank_f2 | blank (metalik pod lakierem) | 10 mm | 1024 | płatki ~0,06 mm z własnym metallic i nachyleniem normalnej | 0,25 |
| blank_f3 | blank (karbon nieszlifowany) | 24 mm | 1024 | grzbiety taśmy celofanowej po spirali co 4 mm | 0,39 |
| blank_f4 | blank (jesion lakierowany) | 60 mm | 1024 | słoje wzdłuż blanku, drewno wczesne i późne, pory | 0,31 |
| blank_f5 | blank (włókno szklane) | 30 mm | 1024 | włókna wzdłuż blanku | 0,32 |
| blank_f6 | blank (karbon pleciony 3K) | 12 mm | 1024 | splot skośny 2/2, wiązki 1,5 mm, połysk zależny od kierunku wiązki | 0,20 |

| cork_flor | cork_flor | 76,2 mm | 2048 | korek premium „flor”: te same pierścienie, ale ok. 5 razy mniej przetchlinek, drobniejsze, prawie wszystkie wypełnione, jaśniejszy miodowy kolor, mniejsza różnica między pierścieniami | 0,72 |
| cork_agglo | cork_agglo | 38,1 mm | 1024 | korek aglomerowany (tuleja): granulki ~1 mm w odcieniach miodu, ciemniejsze spoiny kleju, nieliczne puste szczeliny | 0,76 |
| cork_burl | cork_burl | 76,2 mm | 2048 | korek burl: pierścienie z kawałków ~1,1 mm, 62 % ciemnobrązowych i 38 % jasnych, ciemny wirujący rysunek, drobne ciemne plamki, spoiny pierścieni | 0,61 |
| cork_rubber | cork_rubber | 38,1 mm | 1024 | gumokorek: granulki korka ~0,9 mm w ciemnoszarej gumie (ok. 40 % gumy), guma wokół każdej granulki | 0,69 |

Ceramika wkładek i klin żywicy nie mają tekstur (gładkie). Szczegóły UV: ROD_GENERATOR_SPEC.md, V0.5.

**Gatunki korka (V0.5.1, `rod_catalog.py`: `CORK_GRADE`, `CORK_REAR`)** (P: przypisanie wymyślone, cena serii nie jest w danych, więc gatunek idzie za klasą blanku):

| Blank | Gatunek | Serie (rękojeści korkowe) |
|---|---|---|
| carbon_hm, carbon_im8 | flor | 33 wędki |
| carbon_im7, carbon, jesion | standard (A z kitem) | 35 |
| composite, szkło | aglomerat | 14 |
| akcent z tyłu: karpiówki z korkiem (`carp_cork`) | gumokorek | 9 |
| akcent z tyłu: pstrągówki (`trout`) | burl | 12 |


Ograniczenia (W):
- glTF bez rozszerzeń nie ma anizotropii (toczone aluminium), clear coatu (lakier na blanku, żywica na omotce) ani przezroczystości szkła: lakier jest udawany niską roughness, żywica cienką normalną.
- Kafel powtarza się: korek co 6 pierścieni (76 mm), więc na 330 mm rękojeści ok. 4,4 razy; każda część zaczyna kafel od losowego miejsca, ale uważne oko zobaczy powtórzenie na długiej rękojeści.
- Gęstość tekseli na korku 0,037 mm, czyli więcej niż widać z pierwszej osoby; w grze tekstury pójdą przez mipmapy.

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
