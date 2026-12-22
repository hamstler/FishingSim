"""Fishfold. Units mm, g. All product specs are game design targets."""
# name, use, method, fixing, min/max shot in centigrams, body slenderness,
# widest section from bottom, keel/body ratio, exposed antenna, own mass / shot
families = [
 ("Iskra","ukleja pod powierzchnią","bat","fixed",10,37,5.1,.60,.65,13,.44),
 ("Rosa","ostrożna płoć na płytkiej wodzie","bat","fixed",15,68,6.6,.47,.95,18,.48),
 ("Witka","wzdręga na opad wśród roślin","bat","fixed",22,94,5.8,.29,.72,21,.39),
 ("Sitowie","karaś w oknach trzcin","bat","fixed",34,135,3.8,.37,1.05,25,.45),
 ("Pióro","delikatne brania lina o świcie","bat","fixed",40,165,8.4,.51,.51,33,.52),
 ("Oko","leszcz podnoszący przynętę","tyczka","fixed",48,210,4.4,.34,1.55,32,.43),
 ("Kropla","płoć w kanale przy śluzie","tyczka","fixed",55,252,3.1,.64,1.6,22,.55),
 ("Bąk","karp na pellet przy brzegu","tyczka","fixed",61,325,1.85,.58,1.42,26,.42),
 ("Nurt","przepływanka na wolnym uciągu","bolonka","fixed",85,410,3.7,.73,1.22,29,.46),
 ("Wir","kleń na granicy wstecznego prądu","bolonka","fixed",120,560,2.1,.62,1.76,35,.49),
 ("Brzana","prowadzenie przy dnie w szybkim nurcie","bolonka","fixed",187,880,1.46,.60,1.9,41,.51),
 ("Głaz","przytrzymanie zestawu w głębokiej rynnie","bolonka","fixed",280,1420,1.22,.52,1.82,45,.54),
 ("Promień","płoć blisko pomostu przy bocznym wietrze","waggler","bottom",52,240,10.4,.46,.12,48,1.22),
 ("Jaskółka","odległościowy połów leszcza w toni","waggler","bottom",74,368,6.9,.23,.17,69,1.95),
 ("Horyzont","daleki rzut na rozległym jeziorze","waggler","bottom",112,588,5.4,.21,.23,87,2.65),
 ("Latarnia","widoczność na pofalowanym zalewie","waggler","bottom",149,749,4.7,.30,.22,73,1.64),
 ("Studnia","leszcz na głębokim spadzie","slider","sliding",201,1010,4.1,.28,.21,61,.64),
 ("Sonda","łowienie z łodzi nad głębokim dołem","slider","sliding",326,1650,2.56,.39,.35,53,.58),
 ("Pasiak","okoń na żywca przy krawędzi roślin","żywcowa","sliding",518,2010,2.04,.47,.46,46,.37),
 ("Szczupak","duży żywiec nad podwodną łąką","żywcowa","sliding",1020,4000,1.54,.56,.58,56,.41),
]

def specs():
    loads, masses, totals = set(), set(), set()
    for f,(family,use,method,mount,lo,hi,aspect,peak,stem,tip,ratio) in enumerate(families):
        for j in range(10):
            i = f*10+j+1
            q = j/9
            cg = round(lo*(hi/lo)**q)
            while cg in loads: cg += 1
            loads.add(cg)
            mg = round(cg*10*ratio*(.95+.1*q))
            while mg in masses or mg+cg*10 in totals: mg += 1
            masses.add(mg)
            totals.add(mg+cg*10)
            # First size estimate. CAD subsequently solves for the displaced volume.
            d = ((10*cg+mg)/(.475*aspect))**(1/3)
            h = round(d*aspect*(.95+.10*q),2)
            antenna = round(max(.38,d*(.057 if f<12 else .078)),3)
            keel = round(max(.24,d*(.041 if mount=="fixed" else .095)),3)
            depth = (.25+q*.85 if f<3 else (.6+q*2.7 if f<16 else 2+q*(10 if f<18 else 4)))
            yield dict(id=f"float_{i:03}",name=f"{family} {cg/100:.2f} g",family=family,
                purpose=f"{use}, sugerowany grunt {depth:.2f} m",method=method,mount=mount,
                mass_g=mg/1000,shot_g=cg/100,displacement_g=(mg+cg*10)/1000,
                body_mm=h,peak=round(peak+.05*(q-.5),4),keel_mm=round(h*stem,2),
                antenna_mm=round(tip*(.85+.30*q),2),antenna_r=antenna,keel_r=keel,
                palette=f%5,signal=(j+f)%3,bands=2+j%3)
