// Surface of revolution for vase-mode printing (flower pots, vases).
// The body is SOLID: vase mode only uses the outer perimeter, so no inner wall is modelled.
// Flat bottom at z=0, up is +z.
//
// Usage:
//   include <../../../lib/revolve.scad>
//   revolved_surface(h = 110, r = function(t, z) 40 + 2 * cos(12 * t), nt = 180, nz = 220);
//
// r(t, z)   radius at angle t (degrees) and height z (mm)
// nt, nz    points around / rings up the height
// twist(i)  angular offset of ring i in degrees (for facet patterns; default 0)
// The triangulation follows the direction of the twist, so the facets come out symmetric.

module revolved_surface(h, r, nt = 180, nz = 200, twist = function(i) 0) {
    idx = function(i, j) i * nt + (j % nt);
    pts = [ for (i = [0 : nz]) for (j = [0 : nt - 1])
              let (z = h * i / nz, t = j * 360 / nt + twist(i), rr = r(t, z))
              [rr * cos(t), rr * sin(t), z] ];
    B = (nz + 1) * nt;      // centre of the bottom
    T = B + 1;              // centre of the top
    sides = [ for (i = [0 : nz - 1]) for (j = [0 : nt - 1])
                let (a = idx(i, j), b = idx(i, j + 1), c = idx(i + 1, j + 1), d = idx(i + 1, j),
                     shift = twist(i + 1) - twist(i))
                each (shift > 0 ? [[a, d, b], [b, d, c]] : [[a, d, c], [a, c, b]]) ];
    bottom = [ for (j = [0 : nt - 1]) [B, idx(0, j), idx(0, j + 1)] ];
    top = [ for (j = [0 : nt - 1]) [T, idx(nz, j + 1), idx(nz, j)] ];
    polyhedron(points = concat(pts, [[0, 0, 0], [0, 0, h]]),
               faces = concat(sides, bottom, top), convexity = 10);
}

// Fade 0..1: the pattern rises over `bottom` mm from the bottom and fades out over `top` mm
// at the rim, so the bottom and the rim stay smooth (in vase mode the first layers stick better)
function fade(z, h, bottom = 6, top = 4) =
    min(1, max(0, z / bottom)) * min(1, max(0, (h - z) / top));

// Smooth step 0..1 between a..b
function smoothstep(x, a, b) = let (u = min(1, max(0, (x - a) / (b - a)))) u * u * (3 - 2 * u);

// ---------- Cross-sections (radius as a function of angle) ----------
// Shape-first approach: the body is not round, the section is a polygon, a superellipse
// etc., twisted/morphed with height. All of them return the radius at angle t.

// Regular n-gon, vertex radius r_vertex, a vertex at angle 0. Sharp corners.
function polygon_r(t, n, r_vertex) =
    let (a = 360 / n, d = abs(((t % a) + a) % a - a / 2))
    r_vertex * cos(180 / n) / cos(d);

// Superellipse |x|^p + |y|^p = r^p; p = 2 circle, 4 rounded square, 8 nearly square
function superellipse_r(t, p, r) = r / pow(pow(abs(cos(t)), p) + pow(abs(sin(t)), p), 1 / p);

// Leaf shape: n soft lobes, a = relative lobe height (0.1 = 10 %)
function leaf_r(t, n, r, a) = r * (1 + a * cos(n * t));

// Linear blend u = 0 -> a, u = 1 -> b
function mix(a, b, u) = a + (b - a) * u;

// ---------- Angular patterns ----------

// Fractional part 0..1 (works for negatives too)
function fract(x) = x - floor(x);

// Triangle wave 0..1, period 1 (peak at u = 0.5)
function triangle_wave(u) = 1 - 2 * abs(u - floor(u) - 0.5);

// V ridge: a triangle wave with its lower part cut off. width = share of the period (0..1);
// 1 = ridges side by side without a flat bottom
function v_ridge(u, width) = max(0, (triangle_wave(u) - (1 - width)) / width);

// Lattice: two sets of V ridges twisting in opposite directions, max() -> the ridges cross.
// n = diamonds around, pitch_z = diamond height in mm, width = ridge share.
// groove = true inverts the pattern: flat raised diamonds, V grooves between them.
// Returns 0..1 (1 = highest).
function lattice(t, z, n, pitch_z, width = 0.55, groove = false) =
    let (a = v_ridge(n * t / 360 + z / pitch_z, width),
         b = v_ridge(n * t / 360 - z / pitch_z, width))
    groove ? 1 - max(a, b) : max(a, b);
