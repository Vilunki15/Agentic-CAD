"""Pyörähdyspinta vase-mode-ruukuille – CadQuery-versio lib/ruukku.scad:sta (STEP-export).

Rakentaa saman pistepilven ja kolmioinnin kuin .scad:n polyhedron ja ompelee siitä
umpinaisen kappaleen (Shell -> Solid). `siisti()` yhdistää samassa tasossa olevat
kolmiot yhdeksi monikulmiotahkoksi, jolloin STEPiin tulee oikeat fasetit eikä verkkoa.

    import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
    from ruukku import pyorahdyspinta, sekoita

r(t, z)   säde kulmassa t (astetta) korkeudella z (mm)
nt, nz    pisteitä kehällä / renkaita korkeussuunnassa
kierto(i) renkaan i kulmasiirtymä asteina (fasettikuvioihin; oletus 0)
"""
import math

import cadquery as cq


def pyoristys(x):
    """OpenSCADin round(): puolikkaat poispäin nollasta (Pythonin round() pyöristää parilliseen)."""
    return math.floor(x + 0.5) if x >= 0 else math.ceil(x - 0.5)


def sekoita(a, b, u):
    """Lineaarinen sekoitus u = 0 -> a, u = 1 -> b."""
    return a + (b - a) * u


def pyorahdyspinta(h, r, nt=180, nz=200, kierto=lambda i: 0, siisti=True):
    pts = []
    for i in range(nz + 1):
        z = h * i / nz
        for j in range(nt):
            t = j * 360 / nt + kierto(i)
            rr = r(t, z)
            pts.append(cq.Vector(rr * math.cos(math.radians(t)), rr * math.sin(math.radians(t)), z))
    B = len(pts)            # pohjan keskipiste
    T = B + 1               # kannen keskipiste
    pts += [cq.Vector(0, 0, 0), cq.Vector(0, 0, h)]

    def idx(i, j):
        return i * nt + (j % nt)

    # Kolmiointi valitaan siirtymän suunnan mukaan, jotta fasetit tulevat symmetrisiksi.
    tahkot = []
    for i in range(nz):
        siirto = kierto(i + 1) - kierto(i)
        for j in range(nt):
            a, b = idx(i, j), idx(i, j + 1)
            c, d = idx(i + 1, j + 1), idx(i + 1, j)
            tahkot += [(a, d, b), (b, d, c)] if siirto > 0 else [(a, d, c), (a, c, b)]
    for j in range(nt):
        tahkot.append((B, idx(0, j), idx(0, j + 1)))
        tahkot.append((T, idx(nz, j + 1), idx(nz, j)))

    # OpenSCADin tahkot osoittavat myötäpäivään ulkoa katsottuna, OCC vastapäivään -> käännä.
    kolmiot = [cq.Face.makeFromWires(cq.Wire.makePolygon([pts[k] for k in reversed(t)], close=True))
               for t in tahkot]
    kappale = cq.Solid.makeSolid(cq.Shell.makeShell(kolmiot))
    wp = cq.Workplane("XY").newObject([kappale])
    return wp.clean() if siisti else wp

# ---------- Asteet (samat kaavat kuin .scad:ssa) ----------

def cosd(a):
    return math.cos(math.radians(a))


def sind(a):
    return math.sin(math.radians(a))


# ---------- Apufunktiot (vastineet lib/ruukku.scad:lle) ----------

def haivytys(z, h, ala=6, yla=4):
    """Kuvio nousee pohjasta ja laskee reunaan, jotta pohja ja suun reuna jaavat sileiksi."""
    return min(1, max(0, z / ala)) * min(1, max(0, (h - z) / yla))


def pehmea(x, a, b):
    """Pehmea porras 0..1 valilla a..b."""
    u = min(1, max(0, (x - a) / (b - a)))
    return u * u * (3 - 2 * u)


def murto(x):
    """Murto-osa 0..1 (toimii myos negatiivisille)."""
    return x - math.floor(x)


def kolmioaalto(u):
    """Kolmioaalto 0..1, jakso 1 (huippu u = 0.5)."""
    return 1 - 2 * abs(murto(u) - 0.5)


def v_harja(u, leveys):
    """V-harja: kolmioaalto, jonka alaosa leikataan pois."""
    return max(0.0, (kolmioaalto(u) - (1 - leveys)) / leveys)


def ristikko(t, z, n, jako_z, leveys=0.55, ura=False):
    """Kaksi vastakkaisiin suuntiin kiertyvaa V-harjasarjaa, max() -> harjat risteavat."""
    a = v_harja(n * t / 360 + z / jako_z, leveys)
    b = v_harja(n * t / 360 - z / jako_z, leveys)
    return 1 - max(a, b) if ura else max(a, b)


# ---------- NURBS-pinta (STEP ilman verkkoa) ----------

def pyorahdyspinta_nurbs(h, r, nt=240, nz=160, tol=0.05):
    """Sama r(t, z) kuin pyorahdyspinta(), mutta pinta sovitetaan yhdeksi B-splinipinnaksi.

    Verkon sijaan STEPiin tulee yksi silea pinta + kaksi tasokantta, jolloin tiedosto on
    muutama megatavu satojen sijaan ja malli aukeaa CAD:ssa oikeana kappaleena.
    `tol` on suurin sallittu poikkeama naytepisteista (mm). Teravaharjaisilla kuvioilla
    liian tiukka toleranssi yliohjaa sovituksen ja pinta alkaa varista (sateen kontrolli-
    pisteet karkaavat metrien paahan) - siksi tulos tarkistetaan ja tol loysataan tarvittaessa."""
    rivit = []
    r_max = 0.0
    for i in range(nz + 1):
        z = h * i / nz
        rivi = []
        for j in range(nt + 1):              # viimeinen sarake = ensimmainen -> pinta sulkeutuu
            t = (j % nt) * 360 / nt
            rr = r(t, z)
            r_max = max(r_max, abs(rr))
            rivi.append(cq.Vector(rr * cosd(t), rr * sind(t), z))
        rivit.append(rivi)

    for yritys in range(4):
        kylki = cq.Face.makeSplineApprox(rivit, tol=tol, maxDeg=3)
        bb = kylki.BoundingBox()
        karannut = max(abs(bb.xmin), abs(bb.xmax), abs(bb.ymin), abs(bb.ymax))
        if karannut <= 1.05 * r_max:
            break
        tol *= 4
        print(f"  sovitus varisi (sade {karannut:.0f} mm > {r_max:.0f} mm), tol -> {tol}", flush=True)
    else:
        raise RuntimeError(f"splinisovitus ei vakiintunut (sade {karannut:.0f} mm, r_max {r_max:.0f} mm)")

    reunat = kylki.Edges()
    ala = [e for e in reunat if e.Center().z < h * 0.25]
    yla = [e for e in reunat if e.Center().z > h * 0.75]
    if not ala or not yla:
        raise RuntimeError(f"kannen reunoja ei loytynyt (reunoja {len(reunat)})")
    kannet = [_kansi(r, 0.0, nt, ala), _kansi(r, h, nt, yla)]
    kappale = cq.Solid.makeSolid(_ompele([kylki] + kannet, max(0.2, 4 * tol)))
    return cq.Workplane("XY").newObject([kappale])


def _kansi(r, z, nt, reunat):
    """Pohja- tai kansitahko tasolle z.

    Kuviolliset ruukut haivyttavat kuvion nollaan paissa, joten reuna on ympyra ja kansi
    voidaan tehda tarkkana tasoympyrana. Splinisovitus jattaa oman reunakayransa muutaman
    sadasosan taman tason ulkopuolelle - siksi ompelu tehdaan loysalla toleranssilla.
    Jos reuna ei ole ympyra, kaytetaan kyljen omaa reunakayraa."""
    sateet = [r(j * 360 / 16, z) for j in range(16)]
    if max(sateet) - min(sateet) < 1e-6:
        return cq.Face.makeFromWires(cq.Wire.makeCircle(sateet[0], cq.Vector(0, 0, z), cq.Vector(0, 0, 1)))
    return cq.Face.makeFromWires(cq.Wire.assembleEdges(reunat))


def _ompele(tahkot, tol):
    """Ompelee tahkot kuoreksi annetulla toleranssilla (cq.Shell.makeShell on tiukka)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Sewing
    ompelija = BRepBuilderAPI_Sewing(tol)
    for f in tahkot:
        ompelija.Add(f.wrapped)
    ompelija.Perform()
    kuori = cq.Shape.cast(ompelija.SewedShape())
    if not isinstance(kuori, cq.Shell):
        raise RuntimeError(f"ompelu ei tuottanut kuorta vaan {type(kuori).__name__}")
    return kuori


# ---------- Pyorahdyskappale (pyorahdyssymmetriset muodot) ----------

def pyorahdyskappale(h, profiili, n=80):
    """Aito pyorahdyskappale: siluetti r(u) sovitetaan splineksi ja pyoraytetaan Z-akselin
    ympari. STEPiin tulee yksi pyorahdyspinta -> tiedosto on kilotavuja."""
    pts = [(profiili(i / n), h * i / n) for i in range(n + 1)]
    return (cq.Workplane("XZ")
            .moveTo(*pts[0])
            .spline(pts[1:])
            .lineTo(0, h)
            .lineTo(0, 0)
            .close()
            .revolve(360, (0, 0, 0), (0, 1, 0)))
