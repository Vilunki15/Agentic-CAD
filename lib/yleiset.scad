// DEPRECATED: old Finnish names of lib/common.scad. Kept so existing models keep working;
// `python tools/migrate.py` rewrites them to the new names.
include <common.scad>
echo("NOTE: lib/yleiset.scad is deprecated, use lib/common.scad (old names still work). Migrate with: python tools/migrate.py --apply --verify");

function kierre_pora(M) = tap_drill(M);
function pultti_lapireika(M) = bolt_clearance_hole(M);
function mutteri_s(M) = nut_af(M);
function mutteri_m(M) = nut_height(M);
module ruuvireika(M, syvyys, lapi = false) screw_hole(M, syvyys, lapi);
module mutteriupotus(M, syvyys, valys = 0.3) nut_pocket(M, syvyys, valys);
module pyoristetty_nelio(koko, r) rounded_square(koko, r);
module pyoristetty_levy(koko, r) rounded_plate(koko, r);
module pyoristetty_kuutio(koko, r) rounded_cube(koko, r);
module viistetty_sylinteri(d, h, viiste, ala = true, yla = true) chamfered_cylinder(d, h, viiste, ala, yla);
module putki(ulko_d, seinama, h) tube(ulko_d, seinama, h);
module letkuhelma(ulko_r, z, korkeus = 1, sade = 1.5) hose_barb(ulko_r, z, korkeus, sade);
module ympyralle(n, r) on_circle(n, r) children();
module peilaa_ja_pida(v) mirror_copy(v) children();
