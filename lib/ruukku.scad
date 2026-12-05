// DEPRECATED: old Finnish names of lib/revolve.scad. Kept so existing models keep working;
// `python tools/migrate.py` rewrites them to the new names.
include <revolve.scad>
echo("NOTE: lib/ruukku.scad is deprecated, use lib/revolve.scad (old names still work). Migrate with: python tools/migrate.py --apply --verify");

module pyorahdyspinta(h, r, nt = 180, nz = 200, kierto = function(i) 0) revolved_surface(h, r, nt, nz, kierto);
function haivytys(z, h, ala = 6, yla = 4) = fade(z, h, ala, yla);
function pehmea(x, a, b) = smoothstep(x, a, b);
function monikulmio_r(t, n, r_karki) = polygon_r(t, n, r_karki);
function superellipsi_r(t, p, r) = superellipse_r(t, p, r);
function lehti_r(t, n, r, a) = leaf_r(t, n, r, a);
function sekoita(a, b, u) = mix(a, b, u);
function murto(x) = fract(x);
function kolmioaalto(u) = triangle_wave(u);
function v_harja(u, leveys) = v_ridge(u, leveys);
function ristikko(t, z, n, jako_z, leveys = 0.55, ura = false) = lattice(t, z, n, jako_z, leveys, ura);
