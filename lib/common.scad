// Common helper modules for all models.
// Usage in a model file:  include <../../../lib/common.scad>
// Dimensions in millimetres.

eps = 0.01;   // small overlap for boolean operations, so no zero-thickness faces are left

// ---------- Threads and screws ----------

// Tap drill diameter for a metric coarse thread (tapped afterwards or the screw cuts into the plastic)
function tap_drill(M) = lookup(M, [[2,1.6],[2.5,2.05],[3,2.5],[4,3.3],[5,4.2],[6,5],[8,6.8],[10,8.5]]);

// Clearance hole diameter for a bolt (normal fit)
function bolt_clearance_hole(M) = lookup(M, [[2,2.4],[2.5,2.9],[3,3.4],[4,4.5],[5,5.5],[6,6.6],[8,9],[10,11]]);

// Hex nut width across flats (s) and thickness (m), DIN 934
function nut_af(M) = lookup(M, [[2,4],[2.5,5],[3,5.5],[4,7],[5,8],[6,10],[8,13],[10,17]]);
function nut_height(M) = lookup(M, [[2,1.6],[2.5,2],[3,2.4],[4,3.2],[5,4],[6,5],[8,6.5],[10,8]]);

// Hole along the z axis from the origin up. through=true -> clearance hole, otherwise a tap hole.
module screw_hole(M, depth, through = false) {
    d = through ? bolt_clearance_hole(M) : tap_drill(M);
    translate([0, 0, -eps]) cylinder(d = d, h = depth + 2 * eps, $fn = 32);
}

// Hex nut pocket, print clearance included. Bottom at z=0, depth upwards.
module nut_pocket(M, depth, clearance = 0.3) {
    translate([0, 0, -eps]) cylinder(d = (nut_af(M) + clearance) / cos(30), h = depth + eps, $fn = 6);
}

// ---------- Basic shapes ----------

// Rounded rectangle 2D, centred
module rounded_square(size, r) {
    offset(r = r) offset(delta = -r) square(size, center = true);
}

// Rounded plate (vertical corners rounded), centred in xy, bottom at z=0
module rounded_plate(size, r) {
    linear_extrude(size[2]) rounded_square([size[0], size[1]], r);
}

// Cube rounded on all edges, centred in xy, bottom at z=0
module rounded_cube(size, r) {
    translate([0, 0, r])
    hull()
        for (x = [-1, 1], y = [-1, 1], z = [0, 1])
            translate([x * (size[0] / 2 - r), y * (size[1] / 2 - r), z * (size[2] - 2 * r)])
                sphere(r = r, $fn = 24);
}

// Cylinder with a 45° chamfer at both ends (or only one)
module chamfered_cylinder(d, h, chamfer, bottom = true, top = true) {
    cb = bottom ? chamfer : 0;
    ct = top ? chamfer : 0;
    rotate_extrude()
        polygon([[0, 0], [d / 2 - cb, 0], [d / 2, cb], [d / 2, h - ct], [d / 2 - ct, h], [0, h]]);
}

// ---------- Tubes ----------

// Tube along the z axis, bottom at z=0
module tube(outer_d, wall, h) {
    difference() {
        cylinder(d = outer_d, h = h);
        translate([0, 0, -eps]) cylinder(d = outer_d - 2 * wall, h = h + 2 * eps);
    }
}

// Hose barb on the outside of a tube: a torus whose centre is inside the tube surface
// outer_r = outer radius of the tube, z = barb centre, height = how far it protrudes
module hose_barb(outer_r, z, height = 1, radius = 1.5) {
    translate([0, 0, z])
    rotate_extrude()
        translate([outer_r - radius + height, 0]) circle(r = radius, $fn = 32);
}

// ---------- Utilities ----------

// Repeat the children n times evenly on a circle of radius r
module on_circle(n, r) {
    for (i = [0 : n - 1]) rotate([0, 0, i * 360 / n]) translate([r, 0, 0]) children();
}

// Mirror the children and keep the original
module mirror_copy(v) {
    children();
    mirror(v) children();
}
