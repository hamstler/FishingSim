# Generator wędek (specyfikacja; kodu jeszcze nie ma)

Status: **nie zaimplementowany.** To projekt na następny etap po kołowrotku. Benchmark: spinning 270 cm, 10–30 g, akcja Fast, 2 sekcje, karbon, rękojeść dzielona korek/EVA, przelotki z wkładem ceramicznym, omotki, uchwyt rurowy z nakrętką, własne oznaczenia.

## Układ

Milimetry. Oś blanku **+Y** (od dolnika do szczytówki), przelotki po stronie **−Z**: kołowrotek wisi pod wędką, a w układzie kołowrotka stopka jest na +Z. Początek układu w środku uchwytu kołowrotka (`ReelMount`). Ramę RodRig gry i dzisiejszy układ `meshy_rod_split.py` (butt −0,33 m, siedzisko w `SeatCentre`) trzeba sprawdzić w kodzie przy pisaniu eksportu. Tu ich nie zakładamy.

## Części i parametry

| Część | Parametry (spec) | Budowa |
|---|---|---|
| Blank | długość, sekcje, profil średnicy (punkty mm wzdłuż długości lub z akcji), ścianka, łączenia (czop, nasuwka) | tokarka po profilu, osobne siatki sekcji; łączenie: zgrubienie nasuwki z omotką |
| Akcja | Extra Fast / Fast / Moderate Fast / Moderate / Slow | rozkład zwężenia (szczyt sztywny lub miękki); ten sam parametr steruje `RodBendModel` w grze |
| Przelotki | liczba, położenia (od tablicy lub wzoru Fuji-podobnego, ale własnego), typ ramy (1- lub 2-stopkowa, wysoka/niska), średnica wkładu, materiał ramy i wkładu | rama z drutu/blachy (przeciąganie przekroju), wkład ceramiczny (tokarka), stopki dopasowane do średnicy blanku w danym miejscu |
| Omotki | szerokość, kolor nici, lakier, pierścienie ozdobne | cienkie tuleje na blanku + krzyżowy wzór nici w materiale (normal z helis w masterze) |
| Rękojeść | dzielona/pełna, materiał (korek, EVA, guma), odcinki, średnice, stożki | tokarka; korek: pory i granulacja w materiale |
| Uchwyt kołowrotka | rurowy / pierścieniowy / śrubowy, gwint (skok mm), nakrętka z radełkiem, kaptury | gwint jako helisa na tokarce, nakrętka ruchoma (obrót + posuw po gwincie) |
| Szczytówka | pełna / tubular / wymienna feederowa (kolor końcówki) | tokarka; szczytówka-przelotka (tip-top) jako osobna część |
| Oznaczenia | marka, model, długość, ciężar wyrzutu, akcja (własne, wymyślone) | krzywe tekstu owinięte na blank (współrzędne walcowe) |
| Stopka dolnika | gumowa zaślepka, opcjonalnie stopka do wpięcia w pas | tokarka |

## Punkty montażowe (standard)

`RodRoot` (koniec dolnika), `ReelMount` (środek uchwytu: tu wchodzi `ReelFoot` kołowrotka), `GripPoint` (dłoń: środek górnej rękojeści), `RodTip` (oczko szczytówki), `LineGuidePoints` (środek każdego wkładu przelotki, w kolejności), `RodBendReference` (stawy gięcia: blank pocięty na 10 segmentów jak dziś, przelotki są dziećmi segmentów, więc idą za ugięciem).

## Budżety

Master bez limitu. Hero 40–80 tys. (przelotka z omotką 1,5–4 tys.), LOD1 20 tys., LOD2 3–6 tys. Tekstury z bake'a 4096 → 2048, kalkomania 1024×128.

## Warianty z jednego specu

Długość (sekcje), moc (średnice), akcja (zwężenie), kolor blanku i omotek, materiał rękojeści, typ uchwytu, liczba i typ przelotek. Jeden spec to jeden produkt w sklepie; serie powstają z tabel, jak dziś `tools/tackle/generate_tackle.py`.
