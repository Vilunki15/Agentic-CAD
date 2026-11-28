# scad-työtila: prompt → CAD → STEP

Tämä on 3D-mallinnustyötila koodaavalle agentille (Claude Code ym.). Käyttäjä kuvailee
kappaleen (ja mahdollisesti pudottaa kuvia `inbox/`-kansioon), sinä teet valmiin
parametrisen mallin, tarkistat sen renderöidyistä kuvista ja exportaat lopuksi STEPin
(STL vain pelkistä .scad-malleista). Vastaa käyttäjän kielellä.

**Oletuslähde on CadQuery (`.py`)**, koska vain se osaa STEPin – ks. "STEP-mallit".
OpenSCAD (`.scad`) on vaihtoehto silloin kun käyttäjä haluaa mallin OpenSCAD-ikkunaan tai
geometria on selvästi helpompi kirjoittaa SCADilla; silloin STEP jää saamatta.

Työtilakohtaiset lisäohjeet (kategoriat, remotet, esimerkkimallit) ovat `CLAUDE.md`:ssä,
jos sellainen on. Esimerkkimalli: `mallit/esimerkit/kiinnityslevy`.

## Kansiosäännöt

- **Mallit ryhmitellään kategorioihin:** `mallit/<kategoria>/<nimi>/`. Uusi malli menee
  sopivimpaan olemassa olevaan kategoriaan (`ls mallit`). Uusi kategoria perustetaan vain,
  jos mikään ei sovi. Nimi pienillä kirjaimilla ilman ääkkösiä, monikkona tai
  `_osat`-päätteellä (`pyoran_osat`). Kerro vastauksessa, mihin kategoriaan malli meni.
- Mallin nimi on yksilöllinen kaikkien kategorioiden yli. Build ottaa pelkän nimen
  (`build.ps1 kiinnityslevy`) ja etsii sen kategoriakansioista. Mallin siirto toiseen
  kategoriaan on pelkkä kansion siirto, koska koodissa kategoria näkyy vain
  kirjastopolussa (`../../../lib/`, `parents[3]`).
- **Export ryhmitellään samoin:** `export/<kategoria>/<nimi>.step`. build.py päättelee
  kategorian mallin kansiosta, joten sitä ei anneta erikseen.
- **Moniosainen malli saa exportissa oman projektikansion:** `export/<kategoria>/<nimi>/`
  ja siinä `<nimi>_<osa>.step` jokaisesta osasta, jotta saman projektin tiedostot pysyvät
  yhdessä. Moniosainen = `osat`-dictissä useampi osa tai .scad-malli, jonka osat ajetaan
  `--osa`-lipulla; build.py valitsee kansion itse. Yksiosaisen mallin yksi tiedosto jää
  suoraan kategoriakansioon. Käsin tehdyt saman projektin tiedostot (esim. maalattu 3MF)
  menevät samaan projektikansioon.
- **`preview/` (työtilan juuressa) on käyttäjän esikatselukansio.** build.py tyhjentää sen
  jokaisella ajolla ja kopioi sinne juuri renderöidyt kuvat nimellä `<nimi>_<näkymä>.png`.
  **Sinne tulee aina myös itse 3D-malli**, jotta käyttäjä voi katsoa sen slicerissä
  kolmiulotteisena jo iteroinnin aikana: CadQuery-mallista `<nimi>.step` (monivärimallista
  yksi assembly, moniosaisesta `<nimi>_<osa>.step`), verkkomallista `<nimi>.stl` ja
  pelkästä .scad-mallista `<nimi>.stl` `-Testi`-ajolla (CGAL-meshaus on hidas, joten
  pelkkä kuva-ajo ei sitä tee). Kerro vastauksessa, että malli on `preview/`-kansiossa.
  Pelkkää geometriaa sisältävää 3MF:ää ei tehdä tännekään (ks. alla).
  Käyttäjä löytää viimeisimmät kuvat siis aina samasta paikasta. Gitissä kansio on tyhjä
  (vain `.gitkeep`). Itse renderöidyt lisänäkymät (leikkaus, alta) kopioidaan sinne myös
  samalla nimeämisellä. Versioitu lähde on edelleen mallin oma `preview/`-kansio.
- **STEP on ensisijainen exportmuoto.** Slicerit (Bambu Studio, Orca, Prusa) avaavat
  STEPin suoraan, ja se on tarkka geometria eikä verkko. Kun mallista syntyy STEP
  (CadQuery-malli), exporttiin **ei tehdä STL:ää eikä 3MF:ää** sen viereen: sama geometria
  häviöllisessä muodossa vain sotkee kansiota. STL exportataan vain malleista, joista
  STEPiä ei saa (pelkkä .scad).
- `export/` sisältää **vain lopulliset** tiedostot, ei mitään muuta – kategoriakansiot
  ja niissä `<nimi>.step` (moniosaisella mallilla projektikansio `<nimi>/`), tai
  `<nimi>.stl` jos mallilla on vain .scad-lähde, sekä
  pyydettäessä `<nimi>.dxf` (ks. "DXF-piirrokset"). Poikkeus: saman mallin variaatiosarja
  (esim. kyltit eri nimillä) menee kategorian alle omaan kansioonsa
  `export/<kategoria>/<sarja_kansio>/` – mallin `sarja = {"tiedosto": varit | funktio}`.
  Sinne kirjoitetaan vasta kun käyttäjä sanoo mallin olevan valmis/hyväksyy sen.
  Iteroinnin aikaiset testi-STL:t menevät `mallit/<kategoria>/<nimi>/work/`-kansioon (`-Testi`).
- Pelkkää geometriaa sisältävää 3MF:ää ei tuoteta: Bambu Studio valittaa siitä puuttuvasta
  configista ("invalid config, load geometry data only"), eikä se sisällä muuta kuin saman
  geometrian kuin STL.
- **Poikkeus: print profile** `export/<kategoria>/<nimi>.3mf` (`-Profiili`) on sallittu
  STEPin tai STL:n rinnalla. Se on Bambu Studion slicattu projekti, jossa on asetukset ja
  G-code, ja se on MakerWorldin print profile. Ks. "Print profilet".
- Export ei koskaan korvaa projektia: lähdekoodi, ref-kuvat ja preview-kuvat pysyvät
  `mallit/<kategoria>/<nimi>/`-kansiossa ja gitissä myös exportin jälkeen.
- `inbox/` on pudotuskansio – pidä tyhjänä siirtämällä kuvat mallin `ref/`-kansioon.
- Älä poista käyttäjän kuvia mistään muualta (esim. Downloads) – vain inboxista siirretään.
- Kaikki iterointi, kuvat ja lähdekoodi elävät `mallit/<kategoria>/<nimi>/`-kansiossa.

## Työnkulku uudelle mallille

1. **Katso `inbox/`** – jos siellä on kuvia, lue ne. Poimi mitat kuvasta: jos kuvassa on
   yksi tunnettu mitta, skaalaa muut siitä pikselisuhteella ja kerro mitä laskit.
2. **Kysy vain jos se muuttaa mallia olennaisesti** (päämitat puuttuvat, käyttötarkoitus
   epäselvä, useampi tulkinta kuvasta). Muuten tee oletukset, tee ensimmäinen versio ja
   listaa oletukset vastauksessa. Käyttäjä iteroi mieluummin kuvan kanssa kuin vastaa
   kysymyslistaan.
3. **Valitse kategoria ja luo `mallit/<kategoria>/<nimi>/<nimi>.py`** (CadQuery; `.scad`
   vain erikseen sovittaessa) – nimi lyhyt, pienillä kirjaimilla, alaviivoilla
   (`maf_adapteri`, `hyllykiinnike`). Siirrä (`mv`, älä kopioi) inboxin kuvat kansioon
   `mallit/<kategoria>/<nimi>/ref/` kuvaavilla nimillä (`mittakuva.png`, `tuotekuva.png`).
   Commitoi siirto heti omana committinaan ennen mallin muutoksia (`Ref <nimi>: ...`, ks.
   "Versionhallinta"). Sama koskee inboxia myöhemmissä iteraatioissa.
4. **Aja build** (ks. "Alustat" – sama komento molemmilla käyttöjärjestelmillä):
   Windows `powershell -NoProfile -ExecutionPolicy Bypass -File tools/build.ps1 <nimi>`,
   Linux `tools/build.sh <nimi>`. Liput: `-Testi`/`--testi`, `-Export`/`--export`,
   `-Dxf`/`--dxf`, `-Profiili`/`--profiili`, `-Osa x`/`--osa x`, `-Lahde scad`/`--lahde scad`.
5. **Katso kuvat** `mallit/<kategoria>/<nimi>/preview/{iso,front,side,top}.png` ja vertaa
   referenssiin/ohjeeseen. Samat kuvat ovat build-ajon jälkeen juuren `preview/`-kansiossa
   käyttäjää varten. Korjaa, aja uudelleen. Älä koskaan näytä mallia käyttäjälle katsomatta
   ensin itse esikatselua – ensimmäinen versio on lähes aina jossain peilissä tai väärässä
   kulmassa.
6. **Kun kuvat ovat oikein**, aja `-Testi` ja tarkista että tuloste sanoo `Simple: yes`
   (manifold) tai `Valid: yes`. Jos ei, korjaa geometria (yleensä puuttuva `eps`-ylitys
   tai kosketuspinnat).
7. **Commitoi** `git add -A && git commit -m "V<n> <nimi>: <mitä tehtiin>"`. Jokainen
   käyttäjälle näytetty iteraatio on oma commit ja oma versionumero, jotta versioihin voi
   palata. Välicommitit jäävät
   paikalliseksi; remoteen pusketaan milestonet (kohta 9 ja alla "Versionhallinta").
8. **Vastaus käyttäjälle**: mitä tehtiin, kategoria, tiedostopolut, oletukset ja mitä
   kannattaa tarkistaa. Esikatselut käyttäjä löytää `preview/`-kansiosta. Lyhyesti – kuvat
   kertovat enemmän. Mainitse että sanomalla "valmis" malli exportataan.
9. **Kun käyttäjä hyväksyy** ("valmis", "hyvä, exporttaa", "tää on lopullinen"): aja
   `-Export`, varmista `Simple: yes` / `Valid: yes`, commitoi viestillä
   `V<n> <nimi>: lopullinen, exportattu`, tagaa se (`git tag -a <nimi>-v<n> -m "..."`),
   pushaa tagin kanssa (`git push origin main <nimi>-v<n>`) ja kerro polku
   `export/<kategoria>/<nimi>.step` (moniosaisesta `export/<kategoria>/<nimi>/`, pelkästä
   .scad-mallista `.stl`).

## Versionhallinta

- **Aina kun on milestone tai valmis projekti, se pusketaan omana committinaan.**
  Milestone = lopullinen export, käyttäjän hyväksymä versio, uusi malli ensimmäisen toimivan
  version jälkeen, tai työtilan työkalu-/sääntömuutos.
- **Mallin commit-viesti alkaa versionumerolla:** `V<n> <nimi>: <mitä tehtiin>`, esim.
  `V6 kotelo: lisätty kantokahva ja fillet reunoihin` tai `V7 kotelo: lopullinen,
  exportattu`. `n` on mallin oma juokseva versio: se kasvaa jokaisella käyttäjälle
  näytetyllä iteraatiolla, ja vastauksessa käyttäjälle käytetään samaa numeroa. Edellinen
  numero löytyy `git log --oneline -- mallit/<kategoria>/<nimi>`.
- **Lähdetiedostot ovat oma committinsa:** inboxista siirretyt kuvat, piirrokset ja ladatut
  STEP/STL:t commitoidaan ennen mallin muutosta viestillä `Ref <nimi>: <tiedostot ja mitä ne
  ovat>`, ilman mallin muutoksia samassa commitissa. Silloin version voi vaihtaa tai
  perua ilman että lähdetiedostot katoavat, ja historiasta näkee, mistä commitista mikin
  tuli. Vanhan version lähde palautetaan näin:
  `git checkout <commit> -- mallit/<kategoria>/<nimi>/<nimi>.py` (ref/ säilyy ennallaan).
- Työtilan työkalu- ja sääntömuutokset ilman versionumeroa: `työtila: STEP-tuki`.
- **Jokainen exportattu versio tagataan** `<nimi>-v<n>` (annotoitu tagi). `export/` ei ole
  gitissä, koska sen tiedostot syntyvät lähteestä uudelleen ja paisuttaisivat historiaa.
  Tagista näkee, mistä versiosta tulosteet ovat, ja sen tiedostot saa takaisin:
  `git worktree add ../vanha <nimi>-v<n>` ja siellä `-Export`. Tiedosto, jota ei synny
  lähteestä (käyttäjän oma STEP, käsin maalattu 3MF), tallennetaan myös mallin `ref/`-kansioon.
- **Tulostusohje** `mallit/<kategoria>/<nimi>/<nimi>.md` (gitissä) vain, kun tieto ei ole
  ilmeistä ja se on tärkeää säilyttää (esim. kappalemäärä, poikkeava materiaali tai
  asento). Muuten ei mitään.
- Pienet välikorjaukset saavat kertyä paikallisiin committeihin; ne lähtevät mukana
  seuraavan milestonen pushissa. Älä squashaa tai rebasea – historia pysyy sellaisenaan.
- Push tehdään aina ilman `--force`. Jos push hylätään, `git pull --rebase` ensin ja kerro
  käyttäjälle, jos tuli konflikti.
- `export/` ja `.venv/` eivät mene gittiin (.gitignore); lopulliset mallit syntyvät
  lähteistä uudelleen `-Export`-ajolla.

## Koodikonventiot

- Mitat millimetreinä. Kaikki mitat muuttujina tiedoston alussa, jokaisella rivillä lyhyt
  selitys. Ryhmät erotetaan tyhjällä rivillä, eikä `# ---------- Otsikko ----------`
  -bannereita tarvita.
- Kommentit suomeksi. Muuttujanimet suomeksi ilman ääkkösiä (`seinama`, `sade`).
- Tiedoston alkuun kommentti: mikä kappale, mistä mitat, tulostusasento, tarvitseeko tukia.
- `include <../../../lib/yleiset.scad>` – käytä kirjaston moduuleja (`putki`, `letkuhelma`,
  `ruuvireika`, `mutteriupotus`, `pyoristetty_kuutio`, `pyoristetty_levy`,
  `viistetty_sylinteri`, `ympyralle`) äläkä kirjoita niitä uudestaan. Kirjasto määrittelee
  `eps`-muuttujan; älä määrittele sitä mallissa. Kun jokin apumoduuli toistuu toisessa
  mallissa, siirrä se kirjastoon.
- `$fn = 128` päägeometrialle, pienille rei'ille `$fn = 32`. Renderöintiaika 2021.01:ssä
  kasvaa nopeasti, älä nosta turhaan.
- Boolean-leikkauksissa aina `eps`-ylitys, ettei jää nollapaksuisia pintoja.
- Kappale origossa niin, että tulostusalusta on z=0 ja malli kasvaa +z.
- Kun malli koostuu useasta tulostettavasta osasta, tee jokaisesta oma moduuli ja
  `osa = "kaikki";` -muuttuja alkuun, jolla valitaan mikä exportataan. Kokoonpano
  näytetään kun `osa == "kaikki"`; export ajetaan osa kerrallaan `--osa kansi`
  (build.py antaa `-Dosa="kansi"`), tiedostonimeksi tulee `<nimi>_kansi.*`.

## STEP-mallit (CadQuery)

OpenSCAD ei osaa STEPiä. Kun käyttäjä tarvitsee STEPin (koneistus, Fusion/SolidWorks,
"tee tästä step"), malli kirjoitetaan **CadQuerylla**: `mallit/<kategoria>/<nimi>/<nimi>.py`.
`tools/build.py` tunnistaa `.py`-tiedoston ja käyttää venvin CadQuerya (`.venv/`,
Python 3 + cadquery 2.8). Samat komennot, samat kansiot; `-Export` tuottaa
`export/<kategoria>/<nimi>.step` (ei STL:ää, ks. Kansiosäännöt). Esikatselut renderöidään
OpenSCADilla väli-STL:stä, joten kuvien katsominen toimii samalla tavalla.

**Jos mallilla on sekä .scad että .py, ne jakavat työn:** .scad tekee esikatselut ja
`-Testi`-STL:n, .py ajetaan vain `-Export`issa (STEP) ja `-Dxf`:ssä (tarkka DXF).
Syy: OpenSCAD meshaa proseduraalisen pinnan sekunneissa, kun taas saman NURBS-kappaleen
tessellointi OCC:llä kestää 20–40 min ja tuottaa 200–300 MB STL:n. `--lahde py|scad`
pakottaa toisen lähteen tekemään kaiken.

- Malli määrittelee `result = <Workplane>` tai moniosaisena `osat = {"kansi": ..., "pohja": ...}`.
  Moniosaiseen malliin voi lisätä `kokoonpano = {"nimi": (wp, "#rrggbb[aa]"), ...}`: silloin
  `{iso,front,side,top}.png` näyttävät kokoonpanon ja osat saavat omat `_<osa>`-kuvansa
  tulostusasennossa. Alfa (`aa`) toimii OpenSCADin PNG:ssä, joten käyttöyhteyden (esim.
  läppärin) voi näyttää haamuna. Kokoonpanoa ei exportata.
  Moniosaisen mallin osa voi olla itsekin monivärinen: `osat = {"kansi": {"pohja": (wp, "#hex"),
  "teksti": (wp, "#hex")}, ...}` tuottaa osasta oman assemblyn `<nimi>_kansi.step` (body per
  väri, samat säännöt kuin `varit`-mallissa alla).
- **Monivärinen (AMS) kappale:** `varit = {"runko": (wp, "#2e7d32"), "teksti": (wp, "#f5f5f5")}`.
  Export tekee yhden `export/<kategoria>/<nimi>.step`-assemblyn (body per väri, nimetty ja
  värjätty); slicer avaa sen yhtenä kappaleena, jossa osa per väri. Esikatselu näyttää värit.
  Bodyt eivät saa mennä päällekkäin (leikkaa toinen toisesta), ja kunkin värin pitää olla
  **yksi solidi**, muuten slicer näyttää jokaisen kirjaimen omana osanaan. Kirjaimet
  yhdistetään piilolevyllä. Fontti: `lib/fontit.py`.
  Poikkeus: kun käyttäjä haluaa valita värit slicerissä itse osa kerrallaan, jokainen
  kirjain ja koriste on oma nimetty body (`varit`-avain per osa). Tasainen yksivärinen
  pohja on alin body. Pohjaväri nousee jokaisen kuvion alle 0,2 mm jalustaksi, ja värilliset
  osat alkavat vasta sen päältä, ettei värillisen kerroksen suutin raavi rantuja taustaan.
- **`offset2D`-käyrät rikkovat STEPin**: kappale on muistissa `isValid()`, mutta
  takaisin luettuna pelkkiä avoimia pintoja. Muunna offsetista tehty pinta NURBSiksi
  (`BRepBuilderAPI_NurbsConvert`) ennen extrudea. build.py lukee jokaisen exportatun STEPin
  takaisin ja pysähtyy, jos solideja puuttuu tai kuoria jää auki.
- Sama parametrikonventio kuin .scad:ssa: mitat muuttujina alussa, kommentit suomeksi.
- 2D-hull: `cq.Sketch().arc(c, r, 0, 360)...hull()`. Pyöristykset `.edges(sel).fillet(r)`,
  viisteet `.chamfer(d)` – käytä näitä, ne ovat CadQueryn vahvuus SCADiin nähden.
- Jos kappale on jo .scad:na ja STEP tulee tarpeeseen, portataan .py:ksi samaan kansioon.
  Pidä .scad: se jää verkon tekijäksi (ks. yllä) ja OpenSCAD-ikkunaan.
- **Oletus uusille malleille on .py**, jotta STEP syntyy aina ilman erillistä porttausta.
- Proseduraaliset pinnat (ruukut yms.): `lib/ruukku.py` tarjoaa kolme tapaa – `pyorahdyskappale`
  (pyörähdyssymmetrinen siluetti -> pieni, tarkka STEP), `pyorahdyspinta_nurbs` (r(t,z)
  sovitetaan yhdeksi B-splinipinnaksi -> muutama MB) ja `pyorahdyspinta` (kolmioverkko
  ommellaan solidiksi; vain matalapolygonisille, koska verkon jokainen kolmio on oma tahko).
  Älä vie tiheää verkkoa STEPiin: 400 000 kolmiota = noin gigatavun tiedosto.
- Orgaaniset aukotetut levyt (Voronoi-aukot, luumaiset ripojen liitokset, pyöristetty
  ääriviiva): `lib/orgaaninen.py`. Umpeen jäävä solmu (esim. loven ympärys) tehdään
  `umpisolut`-keskuksella. Pelkkä raja-alue ei riitä, koska viereinen aukko kiertyy sen
  ympäri ja jättää ohuita suikaleita. 1 mm fillet aukkojen spline-reunoihin kasvattaa
  STEPin noin 0,6 Mt:stä 8 Mt:hen. Slicer avaa sen silti hyvin.
- `pyorahdyspinta_nurbs`-sovituksen `tol` kannattaa tarkistaa tilavuudesta: vertaa STEPin
  tilavuutta saman mallin STL:ään, alle 1 % on hyvä. Terävillä V-harjoilla liian tiukka tol
  saa sovituksen värisemään ja lihottaa kappaletta (tol=0.2 parempi), kun taas aidot raot
  (punos) vaativat tiukan tol=0.02, ettei sovitus täytä niitä. Kirjasto havaitsee pahimman
  värinän itse ja löysää tol:ia, mutta lievä värinä näkyy vain tilavuudessa.
- CadQueryn `Volume()` on epätarkka B-spline-pinnoilla (havaittu -4 %, ja
  `BRepGProp.VolumeProperties_s(..., 1e-7)` +3 %, kun pinta-ala × paksuus ja STL-verkon
  tilavuus osuivat 0,2 %:n päähän toisistaan). Laske vertailutilavuudet verkosta.
- Ajo suoraan: `<venv-python> tools/build.py <nimi> [--testi] [--export]`. Windowsissa
  tulkki kaatuu OCP:n takia lopussa; build.py tekee `os._exit(0)` kun kaikki on kirjoitettu.
  Omissa analyysiskripteissä sama: `print(..., flush=True)` tai `python -u` ennen
  `os._exit(0)`:aa, muuten tuloste katoaa.
- STEP-tuonti: `cq.importers.importStep(polku)`; tasaiset pinnat löytyvät
  `faces().vals()` + `geomType() == "PLANE"` + `normalAt()`. Alkuperäinen STEP talletetaan
  `ref/`-kansioon ja malli lukee sen sieltä.

## DXF-piirrokset

`-Dxf` / `--dxf` tekee jokaisesta osasta DXF:n (laserleikkaus, levytyö, CAD-tuonti):
`preview/<nimi>[_osa].dxf` ja tarkistuskuva `mallit/<kategoria>/<nimi>/preview/dxf[_osa].png`;
`-Export`in kanssa myös `export/<kategoria>/<nimi>[_osa].dxf`.

- CadQuery-malli: tarkka poikkileikkaus (oikeat kaaret ja splinit) korkeudella `dxf_z`
  (mallin muuttuja, oletus kappaleen puoliväli), siirrettynä z=0:aan.
- Malli voi määritellä omat piirroksensa `dxf = {"levy": shape_tai_2d, ...}` (Workplane,
  Sketch, face/wire tai solidi, joka leikataan). Silloin DXF:t kirjoitetaan myös ilman
  `--dxf`-lippua, koska malli kertoo niiden olevan tuotos.
- .scad- ja verkkomalli: OpenSCADin `projection(cut=true)` testi-STL:stä (`--dxf` ajaa
  `--testi`n). Kaaret ovat silloin monikulmioita.
- Katso aina `dxf.png` ennen kuin kerrot DXF:n olevan valmis: väärä `dxf_z` leikkaa
  helposti upotuksen tai viisteen kohdalta.

## Verkkomallit (valmiin STL:n muokkaus)

Kun lähde on ladattu STL (esim. puhelinkuori, johon leikataan lovi), malli on `.py`, joka
käyttää `lib/verkko.py`:tä ja määrittelee `verkko = verkoksi(...)` (trimesh.Trimesh).
Leikkaukset tehdään manifold3d:llä (`kuori - lovi`, `a + b`), eivät OpenSCADilla:
2021.01:n CGAL kaatuu ladattuihin verkkoihin, joissa on degeneroituneita kolmioita
(`CGAL ERROR: assertion violation`), vaikka trimesh pitää niitä vesitiiviinä.

- Alkuperäinen STL talletetaan `ref/`-kansioon ja malli lukee sen `pathlib`-polulla.
- Mitat luetaan verkosta `trimesh`-leikkeillä (`mesh.section(plane_origin, plane_normal)`),
  esim. seinämän paksuus ja kohoumien y/z-alue. Kerro vastauksessa mitä luettiin.
- build.py kirjoittaa `work/<nimi>.stl`:n, tulostaa `Simple: yes/no` (vesitiivis + ehjä
  kiertosuunta) ja renderöi esikatselut siitä. `-Export` tuottaa `export/<kategoria>/<nimi>.stl`,
  koska verkosta ei saa STEPiä.
- Apurit: `lue_stl`, `laatikko`, `pyoristetty_laatikko(koko, r, nurkka, akseli)`,
  `sylinteri`, `verkoksi`. Lisää puuttuvat muodot kirjastoon, ei malliin.
- Verkkoon ei voi tehdä fillettiä; pyöristykset tehdään leikkaavaan muotoon.

## Maalattu 3MF väritetystä STEPistä (Bambu Studio)

Bambu Studio ei lue STEPin tai STL:n värejä, mutta sen 3MF:ssä jokaisella kolmiolla voi
olla `paint_color`-attribuutti (sama koodaus kuin PrusaSlicerin mmu_segmentation: tila n =
filamentti n; `"4"`,`"8"`,`"0C"`,`"1C"` = filamentit 1–4). `tools/maalaus3mf.py <step>
<pohja.3mf> <kohde.3mf>` tesselloi STEPin tahkoittain, antaa väritetyille tahkoille pohjan
`filament_colour`-listasta lähimmän filamentin ja kirjoittaa pohjaprojektin asetusten päälle
yhden objektin, jossa maalaus on valmiina. Oletuksena kappale käännetään maalattu pinta
alustaa vasten (`--ylos`, `--paikallaan` vaihtoehtoina); `--max-ala` ohittaa CAD:ssa
vahingossa väritetyt isot tahkot, `--vari ffffff=2` pakottaa kuvauksen. Bambu Studion CLI
slicettää vain yhdellä filamentilla, joten monivärisyys tarkistetaan Studion ikkunassa;
CLI:n uudelleenkirjoittama 3MF säilyttää attribuutit, mikä kertoo että ne luettiin.

## Print profilet (Bambu Studio)

`-Profiili [<pohja>]` / `--profiili [<pohja>]` tekee mallista MakerWorld-kelpoisen print
profilen `export/<kategoria>/<nimi>.3mf`. Käyttäjä tallentaa kerran Bambu Studiossa projektin
(**File → Save Project As**, tavallinen `.3mf`, ei `.gcode.3mf`) viritetyillä asetuksilla.
Se talletetaan `lib/profiilit/<pohja>_pohja.3mf`. `tools/profiili.py` vaihtaa pohjan
verkon mallin `work/`-STL:ään, keskittää sen levylle ja slicettää Bambu Studion CLI:llä.
Asetukset tulevat pohjasta sellaisinaan.

- Pohja valitaan mallin nimen pisimmästä etuliitteestä (`ruukku_*` → `ruukku_pohja.3mf`),
  tai sen voi antaa itse: `-Profiili -Pohja ruukku`.
- Tulosteessa näkyvät kolmiot, grammat ja tunnit. Vertaa niitä järkevyyteen, ja jos
  slicer antaa varoituksen, kerro se käyttäjälle.
- Pohjan kansikuvat ja G-code jätetään pois, jolloin CLI renderöi ne uudelleen. Muuten
  jokaisen profiilin kansikuvana olisi pohjan malli.
- Bambu Studio löytyy `$BAMBU_STUDIO`-muuttujasta, PATHista tai vakiopolusta. CLI jää
  Windowsissa joskus roikkumaan tulosten jälkeen, joten profiili.py odottaa `result.json`ia
  ja tappaa prosessin.
- Tuettuna on vain yksiosainen malli (ei `varit`-monivärimalleja).
- MakerWorld vaatii jokaiselle profiilille oman valokuvan tulosteesta. Muistuta siitä.

## Tulostusoletukset (ellei käyttäjä sano muuta)

- FDM, PLA/PETG, 0.4 mm suutin. Seinämä 3 mm toiminnallisissa osissa, 2 mm koteloissa.
- Läpireiät pulteille `pultti_lapireika(M)` -taulukosta, kierrereiät `kierre_pora(M)`.
- Sovitukset: sisäkkäin menevät osat 0.2–0.3 mm välys per puoli. Painesovitus 0.1 mm.
- Reiät tulostuvat hieman pieninä – halkaisijoihin +0.2 mm kun toleranssilla on väliä.
- Viisteet ja pyöristykset 45°/1 mm ulkoreunoihin jos kappale on näkyvä.
- Ulokkeet yli 45° mainitaan vastauksessa (tarvitsee tuet) tai suunnitellaan pois.

## Alustat (Windows + Linux)

Kaikki logiikka on `tools/build.py`:ssä (Python 3, alustariippumaton). `build.ps1` ja
`build.sh` ovat ohuita kuoria.

| | Windows | Linux |
|---|---|---|
| Asennus kloonin jälkeen | `powershell -ExecutionPolicy Bypass -File tools\setup.ps1` | `tools/setup.sh` |
| Build | `powershell -NoProfile -ExecutionPolicy Bypass -File tools/build.ps1 <nimi>` | `tools/build.sh <nimi>` |
| venv-python | `.venv\Scripts\python.exe` | `.venv/bin/python` |
| OpenSCAD | `C:\Program Files\OpenSCAD\openscad.exe` | `/usr/bin/openscad` (apt, myös 2021.01) |

- build.py etsii OpenSCADin: `$OPENSCAD`-ympäristömuuttuja → PATH → vakiopolut.
- Linuxissa ilman näyttöä (ssh) PNG-renderöinti käyttää automaattisesti `xvfb-run`ia.
- Polut koodissa aina `pathlib`illa ja `/`-erottimella; ei kovakoodattuja `C:\`-polkuja
  mallitiedostoihin. Mallit lukevat ref-tiedostot `pathlib.Path(__file__).parent`-suhteessa.
- Tiedostonimet pieninä kirjaimina ilman ääkkösiä – Linux erottaa kirjainkoon.
- Rivinvaihdot: `.gitattributes` pakottaa LF:n (paitsi .ps1 CRLF). Älä säädä `core.autocrlf`ia.
- Kun jokin toimii vain toisella alustalla, korjaa build.py:tä – älä lisää alustakohtaista
  logiikkaa kuoriin tai malleihin.

## OpenSCAD 2021.01 komentorivi

- Kuva: `-o x.png --camera=0,0,0,rotx,roty,rotz,dist --viewall --autocenter --imgsize=1000,1000 --colorscheme=Tomorrow`
- Kameran kulmat: iso 55,0,25 · edestä 90,0,0 · sivulta 90,0,90 · päältä 0,0,0 · alta 180,0,0
- Lisänäkymä (alta, leikkaus `-D` -muuttujalla tms.) ajetaan suoraan openscadilla
  `mallit/<kategoria>/<nimi>/preview/`-kansioon, ja kopio juuren `preview/`-kansioon
  nimellä `<nimi>_<kuva>.png`; build.py tekee vakionäkymät. CadQuery-mallista lisänäkymä
  renderöidään `work/<nimi>.stl`:stä (`--testi` jättää sen paikalleen)
  väliaikaisella `import("...stl");`-scadilla. Leikkaus (`difference()` tuodusta STL:stä)
  vaatii `--render`-lipun, muuten kuva jää tyhjäksi.
- Ei Manifold-moottoria: CGAL-export voi kestää minuutteja monimutkaisilla malleilla.
  Iteroi pelkillä kuvilla (sekunteja) ja exportaa vasta lopuksi.
- Muuttujan ylikirjoitus komentoriviltä: `-D 'seinama=2'`.
