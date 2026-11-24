// Pyörähdyspinta vase-mode-tulostukseen (kukkaruukut, maljakot).
// Kappale on UMPINAINEN: vase mode käyttää vain ulkoreunaa, joten sisäseinää ei mallinneta.
// Pohja tasainen z=0, ylös +z.
//
// Käyttö:
//   include <../../../lib/ruukku.scad>
//   pyorahdyspinta(h = 110, r = function(t, z) 40 + 2 * cos(12 * t), nt = 180, nz = 220);
//
// r(t, z)   säde kulmassa t (astetta) korkeudella z (mm)
// nt, nz    pisteitä kehällä / renkaita korkeussuunnassa
// kierto(i) renkaan i kulmasiirtymä asteina (fasettikuvioihin; oletus 0)
// Kolmiointi valitaan siirtymän suunnan mukaan, jotta fasetit tulevat symmetrisiksi.

module pyorahdyspinta(h, r, nt = 180, nz = 200, kierto = function(i) 0) {
    idx = function(i, j) i * nt + (j % nt);
    pts = [ for (i = [0 : nz]) for (j = [0 : nt - 1])
              let (z = h * i / nz, t = j * 360 / nt + kierto(i), rr = r(t, z))
              [rr * cos(t), rr * sin(t), z] ];
    B = (nz + 1) * nt;      // pohjan keskipiste
    T = B + 1;              // kannen keskipiste
    sivut = [ for (i = [0 : nz - 1]) for (j = [0 : nt - 1])
                let (a = idx(i, j), b = idx(i, j + 1), c = idx(i + 1, j + 1), d = idx(i + 1, j),
                     siirto = kierto(i + 1) - kierto(i))
                each (siirto > 0 ? [[a, d, b], [b, d, c]] : [[a, d, c], [a, c, b]]) ];
    pohja = [ for (j = [0 : nt - 1]) [B, idx(0, j), idx(0, j + 1)] ];
    kansi = [ for (j = [0 : nt - 1]) [T, idx(nz, j + 1), idx(nz, j)] ];
    polyhedron(points = concat(pts, [[0, 0, 0], [0, 0, h]]),
               faces = concat(sivut, pohja, kansi), convexity = 10);
}

// Häivytys 0..1: kuvio nousee pohjasta `ala` mm matkalla ja laskee reunaan `yla` mm matkalla,
// jotta pohja ja suun reuna jäävät sileiksi (vase modessa ensimmäiset kerrokset tarttuvat paremmin)
function haivytys(z, h, ala = 6, yla = 4) =
    min(1, max(0, z / ala)) * min(1, max(0, (h - z) / yla));

// Pehmeä porras 0..1 välillä a..b
function pehmea(x, a, b) = let (u = min(1, max(0, (x - a) / (b - a)))) u * u * (3 - 2 * u);

// ---------- Poikkileikkaukset (säde kulman funktiona) ----------
// Muotolähtöinen lähestymistapa: runko ei ole pyöreä, vaan leikkaus on monikulmio, superellipsi
// tms., ja sitä kierretään/morffataan korkeuden mukaan. Kaikki palauttavat säteen kulmassa t.

// Säännöllinen n-kulmio, kärkisäde r_karki, kärki kulmassa 0. Terävät kulmat.
function monikulmio_r(t, n, r_karki) =
    let (a = 360 / n, d = abs(((t % a) + a) % a - a / 2))
    r_karki * cos(180 / n) / cos(d);

// Superellipsi |x|^p + |y|^p = r^p; p = 2 ympyrä, 4 pyöristetty neliö, 8 lähes neliö
function superellipsi_r(t, p, r) = r / pow(pow(abs(cos(t)), p) + pow(abs(sin(t)), p), 1 / p);

// Lehtimuoto: n pehmeää lohkoa, a = lohkon suhteellinen korkeus (0.1 = 10 %)
function lehti_r(t, n, r, a) = r * (1 + a * cos(n * t));

// Lineaarinen sekoitus u = 0 -> a, u = 1 -> b
function sekoita(a, b, u) = a + (b - a) * u;

// ---------- Kulmikkaat kuviot ----------

// Murto-osa 0..1 (toimii myös negatiivisille)
function murto(x) = x - floor(x);

// Kolmioaalto 0..1, jakso 1 (huippu u = 0.5)
function kolmioaalto(u) = 1 - 2 * abs(u - floor(u) - 0.5);

// V-harja: kolmioaalto, jonka alaosa leikataan pois. leveys = harjan osuus jaksosta (0..1);
// 1 = harjat vierekkäin ilman tasaista pohjaa
function v_harja(u, leveys) = max(0, (kolmioaalto(u) - (1 - leveys)) / leveys);

// Ristikko: kaksi vastakkaisiin suuntiin kiertyvää V-harjasarjaa, max() -> harjat risteävät.
// n = salmiakkeja kehällä, jako_z = salmiakin korkeus mm, leveys = harjan osuus.
// ura = true kääntää kuvion negatiiviksi: tasaiset salmiakit koholla, V-urat välissä.
// Palauttaa 0..1 (1 = korkeimmalla).
function ristikko(t, z, n, jako_z, leveys = 0.55, ura = false) =
    let (a = v_harja(n * t / 360 + z / jako_z, leveys),
         b = v_harja(n * t / 360 - z / jako_z, leveys))
    ura ? 1 - max(a, b) : max(a, b);
