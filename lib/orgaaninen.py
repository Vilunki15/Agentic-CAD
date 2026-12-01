"""Orgaaniset aukotetut levyt: pyöristetty ääriviiva ja Voronoi-solujen aukot (STEP-kelpoinen).

Ääriviiva on monikulmio, jonka kulmat pyöristetään tarkoiksi kaariksi. Aukot ovat
Voronoi-soluja, joiden väliin jää ripa. Solujen kulmat pehmennetään smooth minillä, joten
ripojen liitokset paisuvat kuin luussa. Aukkojen reunat poimitaan etäisyyskentästä
marching squaresilla ja sovitetaan jaksollisiksi B-splineiksi: STEPiin tulee yksi pinta
per aukko eikä verkkoa.

    from orgaaninen import Aariviiva, aukotettu_levy, etaisyys_janaan

Levy on XY-tasossa ja paksuus kasvaa +z, eli se on valmiiksi tulostusasennossa.
"""
import math

import cadquery as cq
import numpy as np


class Aariviiva:
    """Pyöristetty monikulmio. karjet = [(x, y, r), ...]; r > 0 pyöristää kulman
    (kuperan tai koveran), r = 0 jättää sen teräväksi."""

    def __init__(self, karjet):
        n = len(karjet)
        kulmat = [self._kulma(karjet[i - 1], karjet[i], karjet[(i + 1) % n]) for i in range(n)]
        for i in range(n):
            loppu, alku = kulmat[i][-1], kulmat[(i + 1) % n][0]
            pituus = math.dist(karjet[i][:2], karjet[(i + 1) % n][:2])
            if math.dist(karjet[i][:2], loppu) + math.dist(alku, karjet[(i + 1) % n][:2]) > pituus + 1e-9:
                raise ValueError(f"pyöristykset eivät mahdu kärkien {i} ja {(i + 1) % n} väliin")
        self.osat = []
        for i in range(n):
            if len(kulmat[i]) == 3:
                self.osat.append(("kaari", *kulmat[i]))
            seuraava = kulmat[(i + 1) % n][0]
            if math.dist(kulmat[i][-1], seuraava) > 1e-9:
                self.osat.append(("viiva", kulmat[i][-1], seuraava))

    @staticmethod
    def _kulma(edellinen, karki, seuraava):
        """Kulman pyöristyskaari (alku, keski, loppu), tai pelkkä kärki jos r = 0."""
        x, y, r = karki
        if r <= 0:
            return [(x, y)]
        V = np.array([x, y], float)
        d1 = np.array(edellinen[:2], float) - V
        d2 = np.array(seuraava[:2], float) - V
        d1, d2 = d1 / np.linalg.norm(d1), d2 / np.linalg.norm(d2)
        puolikas = math.acos(float(np.clip(d1 @ d2, -1, 1))) / 2
        t1 = V + d1 * r / math.tan(puolikas)
        t2 = V + d2 * r / math.tan(puolikas)
        puolittaja = (d1 + d2) / np.linalg.norm(d1 + d2)
        keski = V + puolittaja * r / math.sin(puolikas) - puolittaja * r
        return [tuple(t1), tuple(keski), tuple(t2)]

    def lanka(self):
        reunat = []
        for osa in self.osat:
            p = [cq.Vector(x, y, 0) for x, y in osa[1:]]
            reunat.append(cq.Edge.makeThreePointArc(*p) if osa[0] == "kaari" else cq.Edge.makeLine(*p))
        return cq.Wire.assembleEdges(reunat)

    def pisteet(self, askel=0.5):
        """Tiheä suljettu murtoviiva (kaaret pilkottuina), viimeinen piste ei toistu."""
        pts = []
        for osa in self.osat:
            if osa[0] == "viiva":
                pts.append(osa[1])
                continue
            a, m, b = (np.array(p) for p in osa[1:])
            kp, r = _ympyra(a, m, b)
            k1, km, k2 = (math.atan2(*(p - kp)[::-1]) for p in (a, m, b))
            kierto = (k2 - k1) % (2 * math.pi)
            if (km - k1) % (2 * math.pi) > kierto:
                kierto -= 2 * math.pi
            n = max(2, math.ceil(abs(kierto) * r / askel))
            pts += [tuple(kp + r * np.array([math.cos(k1 + kierto * i / n), math.sin(k1 + kierto * i / n)]))
                    for i in range(n)]
        return np.array(pts)

    def etaisyys(self, P):
        pts = self.pisteet()
        d = np.full(len(P), np.inf)
        for a, b in zip(pts, np.roll(pts, -1, axis=0)):
            d = np.minimum(d, etaisyys_janaan(P, a, b))
        return d

    def sisalla(self, P):
        pts = self.pisteet()
        x, y = P[:, 0], P[:, 1]
        sisa = np.zeros(len(P), bool)
        for (x1, y1), (x2, y2) in zip(pts, np.roll(pts, -1, axis=0)):
            if y1 == y2:
                continue
            ylittaa = (y1 > y) != (y2 > y)
            sisa ^= ylittaa & (x < x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        return sisa


def _ympyra(a, b, c):
    """Kolmen pisteen kautta kulkevan ympyrän keskipiste ja säde."""
    d = 2 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]))
    ux = ((a @ a) * (b[1] - c[1]) + (b @ b) * (c[1] - a[1]) + (c @ c) * (a[1] - b[1])) / d
    uy = ((a @ a) * (c[0] - b[0]) + (b @ b) * (a[0] - c[0]) + (c @ c) * (b[0] - a[0])) / d
    kp = np.array([ux, uy])
    return kp, float(np.linalg.norm(a - kp))


def etaisyys_janaan(P, a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    ab = b - a
    t = np.clip(((P - a) @ ab) / (ab @ ab), 0, 1)
    return np.linalg.norm(P - (a + t[:, None] * ab), axis=1)


def etaisyys_suorakaiteeseen(P, x0, x1, y0, y1):
    dx = np.maximum(np.maximum(x0 - P[:, 0], P[:, 0] - x1), 0)
    dy = np.maximum(np.maximum(y0 - P[:, 1], P[:, 1] - y1), 0)
    return np.hypot(dx, dy)


def smin(a, b, k):
    """Polynominen smooth min: pyöristää kahden kentän yhtymäkohdan noin k:n leveydeltä."""
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k / 4


def lloyd(P, n, tiheys=None, siemen=1, kierrokset=60, kiinteat=np.empty((0, 2))):
    """n solun sentroidinen Voronoi-jako pisteille P. tiheys(P) > 1 pienentää soluja.
    kiinteat: keskukset, jotka pysyvät paikallaan mutta työntävät muita solujaan."""
    paino = np.ones(len(P)) if tiheys is None else tiheys(P)
    vapaat = P[np.random.default_rng(siemen).choice(len(P), n, replace=False)].copy()
    for _ in range(kierrokset):
        lahin = ((P[:, None, :] - np.r_[vapaat, kiinteat][None]) ** 2).sum(-1).argmin(1)
        for k in range(n):
            m = lahin == k
            if m.any():
                vapaat[k] = (P[m] * paino[m, None]).sum(0) / paino[m].sum()
    return vapaat


def aukkokentta(P, keskukset, ripa, raja, pyoristys, umpi=None):
    """> 0 aukon sisällä. ripa: ripojen leveys (luku tai arvo per piste). raja: etäisyys
    sallitun alueen reunaan (> 0 sisällä), aukot pyöristyvät myös sitä vasten.
    umpi: totuusarvo per keskus, tosi = solu jää umpeen."""
    D = np.linalg.norm(P[:, None, :] - keskukset[None], axis=2)
    lahin = D.argmin(1)
    rivit = np.arange(len(P))
    valit = np.linalg.norm(keskukset[:, None] - keskukset[None], axis=2)
    with np.errstate(divide="ignore", invalid="ignore"):
        solun_reunaan = (D ** 2 - D[rivit, lahin][:, None] ** 2) / (2 * valit[lahin])
    solun_reunaan[rivit, lahin] = np.inf
    arvot = np.sort(np.c_[solun_reunaan - np.reshape(ripa, (-1, 1)) / 2, raja], axis=1)[:, :4]
    H = arvot[:, 0]
    for j in range(1, arvot.shape[1]):
        H = smin(H, arvot[:, j], pyoristys)
    if umpi is not None:
        H[umpi[lahin]] = -1.0
    return H


# Marching squares: solun kärjet 1 = vasen ala, 2 = oikea ala, 4 = oikea ylä, 8 = vasen ylä.
# Reunat: A = ala, O = oikea, Y = ylä, V = vasen. Satulat 5 ja 10 ratkaistaan keskiarvolla.
_JANAT = {1: ["VA"], 2: ["AO"], 3: ["VO"], 4: ["OY"], 6: ["AY"], 7: ["VY"], 8: ["YV"], 9: ["AY"],
          11: ["OY"], 12: ["VO"], 13: ["AO"], 14: ["VA"]}
_SATULAT = {(5, True): ["AO", "YV"], (5, False): ["VA", "OY"],
            (10, True): ["VA", "OY"], (10, False): ["AO", "YV"]}


def isokayrat(F, x0, y0, h):
    """Suljetut käyrät F = 0 ruudukolla F[j, i] = F(x0 + i h, y0 + j h). Alue F > 0 ei saa
    koskea ruudukon reunaan."""
    F = np.where(F == 0, 1e-12, F)
    ny, nx = F.shape
    s = F > 0
    tapaus = s[:-1, :-1] * 1 + s[:-1, 1:] * 2 + s[1:, 1:] * 4 + s[1:, :-1] * 8
    keski = (F[:-1, :-1] + F[:-1, 1:] + F[1:, 1:] + F[1:, :-1]) > 0

    def avain(j, i, reuna):
        return {"A": (j * nx + i) * 2, "Y": ((j + 1) * nx + i) * 2,
                "V": (j * nx + i) * 2 + 1, "O": (j * nx + i + 1) * 2 + 1}[reuna]

    naapurit = {}
    for j, i in zip(*np.nonzero((tapaus > 0) & (tapaus < 15))):
        t = int(tapaus[j, i])
        for jana in _SATULAT.get((t, bool(keski[j, i])), _JANAT.get(t, [])):
            p, q = avain(j, i, jana[0]), avain(j, i, jana[1])
            naapurit.setdefault(p, []).append(q)
            naapurit.setdefault(q, []).append(p)

    def piste(k):
        solmu, pysty = divmod(k, 2)
        j, i = divmod(solmu, nx)
        f1 = F[j, i]
        f2 = F[j + 1, i] if pysty else F[j, i + 1]
        t = f1 / (f1 - f2)
        return (x0 + i * h, y0 + (j + t) * h) if pysty else (x0 + (i + t) * h, y0 + j * h)

    kayrat, kayty = [], set()
    for alku in naapurit:
        if alku in kayty:
            continue
        kayra, edellinen, nyt = [], None, alku
        while nyt not in kayty:
            kayty.add(nyt)
            kayra.append(piste(nyt))
            a, b = naapurit[nyt]
            edellinen, nyt = nyt, (b if a == edellinen else a)
        kayrat.append(np.array(kayra))
    return kayrat


def pinta_ala(pts):
    x, y = pts[:, 0], pts[:, 1]
    return 0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def splinilanka(pts, askel=0.8):
    """Suljettu murtoviiva -> tasavälein näytteistetty jaksollinen B-spline."""
    suljettu = np.r_[pts, pts[:1]]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(suljettu, axis=0), axis=1))]
    n = max(12, round(s[-1] / askel))
    t = np.linspace(0, s[-1], n, endpoint=False)
    x, y = np.interp(t, s, suljettu[:, 0]), np.interp(t, s, suljettu[:, 1])
    reuna = cq.Edge.makeSpline([cq.Vector(a, b, 0) for a, b in zip(x, y)], periodic=True)
    return cq.Wire.assembleEdges([reuna])


def aukotettu_levy(aariviiva, paksuus, raja, ripa, solut, pyoristys, tiheys=None, siemen=1,
                   umpisolut=(), ruutu=0.25, pienin_aukko=30.0, venytys=(1.0, 1.0), keskukset=None):
    """Ääriviivan muotoinen levy, jossa on `solut` orgaanista aukkoa.

    raja(P, d) -> etäisyys alueen reunaan, jonka sisällä aukot saavat olla (> 0 sallittu);
                  d on pisteen etäisyys ääriviivaan. Tällä jätetään reunanauhat ja umpialueet.
    ripa       ripojen leveys: luku tai ripa(P).
    pyoristys  ripojen liitosten pyöristys (smooth minin leveys).
    tiheys(P)  solujen tiheys Lloydin jaossa (> 1 pienempiä soluja).
    umpisolut  kiinteät solukeskukset [(x, y), ...], joiden solu jää umpeen. Pelkkä raja
               ei riitä esim. loven ympärille: viereinen aukko kiertyisi umpialueen ympäri
               ja jättäisi ohuita suikaleita reunanauhaa vasten.
    pienin_aukko  tätä pienemmät aukot (mm²) jätetään pois, niistä tulisi tulostumaton rako.
    venytys    (sx, sy): solut lasketaan koordinaatistossa (x / sx, y / sy), joten aukot
               venyvät sx- ja sy-kertaisiksi ja sen suuntaiset ripat levenevät samassa suhteessa.
               Pystyyn tulostettavassa levyssä (y ylös) sy = 1.5-2 jyrkentää aukkojen kattoja,
               jolloin ne tulostuvat ilman tukia.
    keskukset  aukkojen keskukset [(x, y), ...] Lloydin jaon sijaan (solut ja tiheys jäävät
               käyttämättä). Esim. vinoneliöhila (x, y) = (i w, j w sy), i + j parillinen,
               antaa vinoneliöaukot, joiden reunat ovat atan(sy) kulmassa (sy = 1 -> 45°):
               satunnaiseen jakoon jää usein vaakasuoria ripoja, jotka pystytulostuksessa
               tarvitsevat tuet.
    """
    pts = aariviiva.pisteet()
    x0, y0 = pts.min(0) - 2
    x1, y1 = pts.max(0) + 2
    xs, ys = np.arange(x0, x1, ruutu), np.arange(y0, y1, ruutu)
    X, Y = np.meshgrid(xs, ys)
    P = np.c_[X.ravel(), Y.ravel()]
    sisa = aariviiva.sisalla(P)
    Ps = P[sisa]
    sallittu = raja(Ps, aariviiva.etaisyys(Ps))
    S = np.asarray(venytys, float)
    kiinteat = np.reshape(np.asarray(umpisolut, float), (-1, 2)) / S
    paino = None if tiheys is None else (lambda Q: tiheys(Q * S))
    if keskukset is None:
        keskukset = lloyd(Ps[sallittu > 0][::3] / S, solut, paino, siemen, kiinteat=kiinteat)
    else:
        keskukset = np.reshape(np.asarray(keskukset, float), (-1, 2)) / S
    umpi = np.r_[np.zeros(len(keskukset), bool), np.ones(len(kiinteat), bool)]
    leveys = ripa(Ps) if callable(ripa) else ripa
    H = np.full(len(P), -1.0)
    H[sisa] = aukkokentta(Ps / S, np.r_[keskukset, kiinteat], leveys, sallittu, pyoristys, umpi)
    aukot = [k for k in isokayrat(H.reshape(X.shape), xs[0], ys[0], ruutu) if pinta_ala(k) >= pienin_aukko]
    pinta = cq.Face.makeFromWires(aariviiva.lanka(), [splinilanka(k) for k in aukot])
    return cq.Workplane("XY").newObject([cq.Solid.extrudeLinear(pinta, cq.Vector(0, 0, paksuus))])
