# Punkty chwytu kołowrotków: QA

Bramka 0.5 mm. Punkt-oś (HandlePivot, KnobPivot*, KnobGrip*) leży nie dalej niż bramka od osi obrotu, którą niesie B-rep części (powierzchnia obrotowa, walec, stożek, torus albo krawędź kołowa). Niezależnie: przekrój gałki jest wyśrodkowany na tej osi (siatka 0,03 mm), KnobPivot leży w materiale gałki lub ramienia. Punkt styku (ThumbRest, RimGripPoint) leży na powierzchni części i na jej właściwej stronie: wierzch belki (-Z), zewnętrzny promień obrzeża. Węzeł GLB = punkt json (1 µm). Ø gałki to największa szerokość w poprzek osi (przy gałce-łopatce: szerokość łopatki), grubość najmniejsza; ramię korbki to odległość KnobPivot od osi korbki (centerpin: od osi szpuli).

| Model | Kategoria | Gałki | Ø gałki | Grubość | Długość | Ramię korbki | Najw. odchyłka | Wynik |
|---|---|---|---|---|---|---|---|---|
| reel_r050_ostoja_puszka_100 | spincast | 1 | 13.99 | 10.53 | 20.71 | 38.9 | 0.013 mm | OK |
| reel_r050_ostoja_puszka_120 | spincast | 1 | 14.0 | 10.48 | 21.31 | 40.7 | 0.013 mm | OK |
| reel_r050_ostoja_puszka_80 | spincast | 1 | 13.99 | 10.51 | 17.21 | 28.9 | 0.013 mm | OK |
| reel_r077_ostoja_baczek_202 | spincast | 1 | 13.97 | 10.61 | 19.71 | 36.2 | 0.013 mm | OK |
| reel_r077_ostoja_baczek_404 | spincast | 1 | 14.0 | 10.48 | 21.31 | 40.7 | 0.013 mm | OK |
| reel_r077_ostoja_baczek_606 | spincast | 1 | 14.0 | 10.48 | 21.31 | 42.3 | 0.013 mm | OK |
| reel_r077_ostoja_baczek_808 | spincast | 1 | 14.0 | 10.48 | 21.31 | 48.6 | 0.013 mm | OK |
| reel_r078_borealis_baczek_33 | spincast | 1 | 13.99 | 10.53 | 20.21 | 37.6 | 0.013 mm | OK |
| reel_r078_borealis_baczek_33_max | spincast | 1 | 14.0 | 10.48 | 21.31 | 41.8 | 0.013 mm | OK |
| reel_r079_kaminari_pocisk_30 | spincast | 1 | 14.0 | 10.48 | 20.91 | 39.5 | 0.013 mm | OK |
| reel_r080_ostoja_spust_10 | spincast | 1 | 13.99 | 10.51 | 16.21 | 25.9 | 0.013 mm | OK |
| reel_r085_kaminari_przerebel_carbon | ice | 1 | 12.4 | 10.15 | 17.4 | 29.5 | 0.001 mm | OK |
| reel_r085_kaminari_przerebel_ghost | ice | 1 | 12.4 | 10.15 | 17.4 | 29.5 | 0.001 mm | OK |
| reel_r086_ironwood_przerebel_27 | ice | 1 | 12.4 | 10.15 | 17.4 | 30.7 | 0.001 mm | OK |
| reel_r091_ostoja_bebenek_r10b | ice | 1 | 10.97 | 10.97 | 20.02 | 29.6 | 0.018 mm | OK |
| reel_r097_borealis_szron_s15 | ice | 1 | 20.21 | 9.06 | 27.87 | 47.67 | 0.000 mm | OK |
| reel_r097_borealis_szron_s5 | ice | 1 | 16.08 | 7.17 | 22.17 | 37.92 | 0.000 mm | OK |
| reel_r097_borealis_szron_s8 | ice | 1 | 18.38 | 8.26 | 25.34 | 43.33 | 0.000 mm | OK |
| reel_r098_ostoja_kapsel_10 | spincast | 1 | 13.99 | 10.55 | 21.11 | 40.0 | 0.013 mm | OK |
| reel_r098_ostoja_kapsel_6 | spincast | 1 | 13.99 | 10.53 | 19.91 | 36.8 | 0.013 mm | OK |

Przeszło: 20 z 20.
