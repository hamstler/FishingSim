# Animacja mechaniczna

Animację liczy gra. Model daje pivoty i osie, spec daje przełożenia. Pozy w Blenderze (`SpinningReel.pose`) liczą to samo i służą do renderów i QA.

## Kołowrotek z przednim hamulcem

Kąt korbki θ (rad), dodatni wokół +X pivotu `HandlePivot`.

| Część | Pivot / oś | Wzór | Uwagi |
|---|---|---|---|
| Korbka | HandlePivot, X | θ | — |
| Wirnik | RotorPivot, Y | −θ · `gear.ratio` | 5,2:1 to 5,2 obrotu wirnika na obrót korbki; znak w Blenderze ujemny, bo kierunek nawijania przy korbce po lewej |
| Szpula (oscylacja) | SpoolPivot, posuw Y | (s − 0,5) · `oscillation_stroke`, s = ½ (1 − cos θ) | jeden pełny ruch tam i z powrotem na obrót korbki (`crank_synchronous`); przekładnie ślimakowe (wolna oscylacja) dostaną własny wzór i pole `oscillation` |
| Kabłąk | BailPivot, X | `open` · `bail.open_angle_deg` | 0 zamknięty, 1 otwarty (150°); zamykanie przy pierwszym obrocie korbki |
| Rolka | Roller, własna Y | prędkość żyłki / (r rolki − rowek) | tylko w czasie zwijania/wydawania |
| Pokrętło hamulca | DragPivot, Y | ustawienie hamulca 0..1 → 0..~3 obroty (P) | gra: `DragSetting` |
| Szpula przy pracy hamulca | SpoolPivot, Y (obrót) | wydana długość / promień nawoju | w grze już jest (`PlaceSpool`, `DragClicks`) |
| Gałka | KnobPivot, X | swobodna, przeciwnie do korbki, żeby gałka nie obracała się w dłoni | — |
| Nawój | Line, skala w XZ | promień = rdzeń + wypełnienie · (krawędź − rdzeń) | gra: `SetSpoolFill`, rdzeń 0,62 |

## Wędka

Gięcie zostaje w grze (`RodBendModel`, `SetJointAngles`, akcja z `RodData.Action`). Fabryka dostarczy blank pocięty na 10 segmentów stawowych (`RodBendReference`) i przelotki przypięte do segmentów. Akcje XF/F/MF/M/S w specu wędki mają odpowiadać rozkładowi sztywności w `RodBendModel`; mapowanie powstanie z generatorem wędki.
