// Yleiset apumoduulit kaikille malleille.
// Käyttö mallitiedostossa:  include <../../../lib/yleiset.scad>
// Mitat millimetreinä.

eps = 0.01;   // pieni ylitys boolean-operaatioihin, ettei jää nollapaksuisia pintoja

// ---------- Kierteet ja ruuvit ----------

// Porahalkaisija metriselle karkeakierteelle (kierteytetään jälkikäteen tai ruuvi leikkaa itse muoviin)
function kierre_pora(M) = lookup(M, [[2,1.6],[2.5,2.05],[3,2.5],[4,3.3],[5,4.2],[6,5],[8,6.8],[10,8.5]]);

// Läpireiän halkaisija pultille (normaali välys)
function pultti_lapireika(M) = lookup(M, [[2,2.4],[2.5,2.9],[3,3.4],[4,4.5],[5,5.5],[6,6.6],[8,9],[10,11]]);

// Kuusiomutterin avainväli (s) ja paksuus (m), DIN 934
function mutteri_s(M) = lookup(M, [[2,4],[2.5,5],[3,5.5],[4,7],[5,8],[6,10],[8,13],[10,17]]);
function mutteri_m(M) = lookup(M, [[2,1.6],[2.5,2],[3,2.4],[4,3.2],[5,4],[6,5],[8,6.5],[10,8]]);

// Reikä z-akselin suuntaan origosta ylös. lapi=true -> läpireikä välyksellä, muuten kierrereikä.
module ruuvireika(M, syvyys, lapi = false) {
    d = lapi ? pultti_lapireika(M) : kierre_pora(M);
    translate([0, 0, -eps]) cylinder(d = d, h = syvyys + 2 * eps, $fn = 32);
}

// Kuusiomutterin upotus, tulostusvälys mukana. Pohja z=0, syvyys ylöspäin.
module mutteriupotus(M, syvyys, valys = 0.3) {
    translate([0, 0, -eps]) cylinder(d = (mutteri_s(M) + valys) / cos(30), h = syvyys + eps, $fn = 6);
}

// ---------- Perusmuodot ----------

// Pyöristetty suorakaide 2D, keskitetty
module pyoristetty_nelio(koko, r) {
    offset(r = r) offset(delta = -r) square(koko, center = true);
}

// Pyöristetty levy (pystykulmat pyöristetty), keskitetty xy, pohja z=0
module pyoristetty_levy(koko, r) {
    linear_extrude(koko[2]) pyoristetty_nelio([koko[0], koko[1]], r);
}

// Kaikilta reunoilta pyöristetty kuutio, keskitetty xy, pohja z=0
module pyoristetty_kuutio(koko, r) {
    translate([0, 0, r])
    hull()
        for (x = [-1, 1], y = [-1, 1], z = [0, 1])
            translate([x * (koko[0] / 2 - r), y * (koko[1] / 2 - r), z * (koko[2] - 2 * r)])
                sphere(r = r, $fn = 24);
}

// Sylinteri, jossa 45° viiste molemmissa päissä (tai vain toisessa)
module viistetty_sylinteri(d, h, viiste, ala = true, yla = true) {
    va = ala ? viiste : 0;
    vy = yla ? viiste : 0;
    rotate_extrude()
        polygon([[0, 0], [d / 2 - va, 0], [d / 2, va], [d / 2, h - vy], [d / 2 - vy, h], [0, h]]);
}

// ---------- Putket ----------

// Putki z-akselilla, pohja z=0
module putki(ulko_d, seinama, h) {
    difference() {
        cylinder(d = ulko_d, h = h);
        translate([0, 0, -eps]) cylinder(d = ulko_d - 2 * seinama, h = h + 2 * eps);
    }
}

// Letkuhelma putken ulkopinnalle: torus, jonka keskiö on putken pinnan sisäpuolella
// ulko_r = putken ulkosäde, z = helman keskikohta, korkeus = ulkonema pinnasta
module letkuhelma(ulko_r, z, korkeus = 1, sade = 1.5) {
    translate([0, 0, z])
    rotate_extrude()
        translate([ulko_r - sade + korkeus, 0]) circle(r = sade, $fn = 32);
}

// ---------- Apuvälineet ----------

// Toista lapsi n kertaa tasaisesti ympyrälle säteellä r
module ympyralle(n, r) {
    for (i = [0 : n - 1]) rotate([0, 0, i * 360 / n]) translate([r, 0, 0]) children();
}

// Peilaa lapsi ja pidä alkuperäinen
module peilaa_ja_pida(v) {
    children();
    mirror(v) children();
}
