# Agentic CAD – kuvaile kappale, saat STEP-mallin

Työtila 3D-tulostettavien osien suunnitteluun koodaavan tekoälyagentin (esim.
[Claude Code](https://claude.com/claude-code)) kanssa. Kerrot sanoin, mitä tarvitset, ja
pudotat halutessasi kuvan tai mittapiirroksen `inbox/`-kansioon. Agentti kirjoittaa
parametrisen mallin (CadQuery tai OpenSCAD), renderöi siitä esikatselukuvat, tarkistaa ne
itse ja korjaa, kunnes malli näyttää oikealta. Lopuksi saat valmiin tiedoston slicerille.

- **STEP** on oletusmuoto: tarkka geometria, jonka Bambu Studio, OrcaSlicer, PrusaSlicer ja
  CAD-ohjelmat (Fusion, FreeCAD, SolidWorks) avaavat suoraan.
- **DXF** laserleikkaukseen ja levytöihin.
- **STL** malleista, joista STEPiä ei saa (OpenSCAD, muokatut verkot).
- Moniväriset (AMS) mallit, moniosaiset kokoonpanot ja Bambu Studion print profilet.

## Asennus

Tarvitset gitin, Python 3:n ja OpenSCADin (2021.01 tai uudempi). Setup-skripti asentaa ne
ja tekee työtilalle oman Python-ympäristön CadQuerylla (`.venv/`, noin 1,8 Gt).

```
git clone https://github.com/Vilunki15/Agentic-CAD.git
cd Agentic-CAD
tools/setup.sh                                             # Ubuntu / Debian
powershell -ExecutionPolicy Bypass -File tools\setup.ps1   # Windows
```

Kokeile, että kaikki toimii:

```
tools/build.sh kiinnityslevy --dxf                         # Linux
powershell -ExecutionPolicy Bypass -File tools\build.ps1 kiinnityslevy -Dxf   # Windows
```

Esikatselukuvat, STEP ja DXF ilmestyvät `preview/`-kansioon.

## Käyttö agentin kanssa

Avaa agentti työtilan kansiossa (Claude Code: `claude`). Agentin ohjeet ovat tiedostossa
[`AGENTS.md`](AGENTS.md), jonka Claude Code lukee `CLAUDE.md`:n kautta automaattisesti.
Kirjoita esimerkiksi:

> Tee seinäkiinnike 25 mm putkelle, kaksi M4-ruuvia, seinämä 3 mm

> inboxissa on kuva rikkinäisestä nupista, tee siitä uusi. Halkaisija on 32 mm

Agentti näyttää kuvat ja kertoo oletuksensa. Iteroi vapaasti: "paksumpi seinämä", "lisää
viiste alareunaan", "käännä kiinnike 90°". Kun sanot **"valmis"**, lopullinen tiedosto
kirjoitetaan `export/`-kansioon.

## Kansiot

| Kansio | Sisältö |
|---|---|
| `inbox/` | Pudota tänne kuvat ja piirrokset. Agentti siirtää ne mallin `ref/`-kansioon. |
| `preview/` | Viimeisimmän ajon esikatselukuvat ja 3D-malli slicerissä katsottavaksi. Tyhjenee joka ajolla. |
| `mallit/<kategoria>/<nimi>/` | Yksi kansio per malli: lähdekoodi, `ref/`, `preview/`, `work/` |
| `export/<kategoria>/` | Valmiit tiedostot (STEP / STL / DXF / 3MF). Ei gitissä, syntyy lähteestä uudelleen. |
| `lib/` | Yhteiset apufunktiot: ruuvireiät, pyöristykset, ruukkupinnat, fontit, verkot |
| `tools/` | `build.py` ja sen kuoret, setup-skriptit, Bambu Studio -apurit |

## Komennot käsin

Agentti ajaa nämä itse, mutta ne toimivat myös suoraan. Liput ovat suomeksi.

```
tools/build.sh <nimi>               # esikatselukuvat
tools/build.sh <nimi> --testi       # + testi-STL ja manifold-tarkistus
tools/build.sh <nimi> --dxf         # + DXF-poikkileikkaus ja sen kuva
tools/build.sh <nimi> --export      # + lopullinen STEP/STL (ja DXF) export/-kansioon
tools/build.sh <nimi> --osa kansi   # moniosaisen mallin yksi osa
tools/build.sh <nimi> --profiili    # Bambu Studio -print profile (vaatii pohjan, ks. lib/profiilit)
```

Windowsissa samat liput ovat muodossa `-Testi`, `-Dxf`, `-Export`, `-Osa kansi`,
`-Profiili`.

## Oma malli ilman agenttia

Malli on tavallinen Python-tiedosto `mallit/<kategoria>/<nimi>/<nimi>.py`, joka määrittelee
`result`-muuttujan (CadQuery Workplane). Mitat ovat muuttujina tiedoston alussa. Katso
esimerkki: [`mallit/esimerkit/kiinnityslevy`](mallit/esimerkit/kiinnityslevy/kiinnityslevy.py).

## Lisenssi

MIT, © Vilunki15. Saat käyttää, muokata ja jakaa vapaasti, kunhan tekijänoikeusilmoitus
säilyy. Ks. [LICENSE](LICENSE).
