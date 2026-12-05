"""Procedural surfaces of revolution (vases, pots) - CadQuery version of lib/revolve.scad
(STEP export).

Three ways to build the body, from the smallest STEP to the most general:

- revolved_solid(h, profile)         rotationally symmetric silhouette -> one revolved surface
- revolved_surface_nurbs(h, r)       r(t, z) fitted as one B-spline surface -> a few MB
- revolved_surface(h, r)             the same point cloud and triangulation as the .scad
                                     polyhedron, sewn into a solid (Shell -> Solid). With
                                     clean=True coplanar triangles merge into one polygon
                                     face, so the STEP gets real facets, not a mesh. Only for
                                     low-poly bodies: every triangle becomes its own face.

    import sys, pathlib; sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[3] / "lib"))
    from revolve import revolved_surface, mix

r(t, z)    radius at angle t (degrees) and height z (mm)
nt, nz     points around / rings up the height
twist(i)   angular offset of ring i in degrees (for facet patterns; default 0)
"""
import math

import cadquery as cq


def scad_round(x):
    """OpenSCAD's round(): halves away from zero (Python's round() rounds to even)."""
    return math.floor(x + 0.5) if x >= 0 else math.ceil(x - 0.5)


def mix(a, b, u):
    """Linear blend u = 0 -> a, u = 1 -> b."""
    return a + (b - a) * u


def revolved_surface(h, r, nt=180, nz=200, twist=lambda i: 0, clean=True):
    pts = []
    for i in range(nz + 1):
        z = h * i / nz
        for j in range(nt):
            t = j * 360 / nt + twist(i)
            rr = r(t, z)
            pts.append(cq.Vector(rr * math.cos(math.radians(t)), rr * math.sin(math.radians(t)), z))
    B = len(pts)            # centre of the bottom
    T = B + 1               # centre of the top
    pts += [cq.Vector(0, 0, 0), cq.Vector(0, 0, h)]

    def idx(i, j):
        return i * nt + (j % nt)

    # The triangulation follows the direction of the twist, so the facets come out symmetric.
    faces = []
    for i in range(nz):
        shift = twist(i + 1) - twist(i)
        for j in range(nt):
            a, b = idx(i, j), idx(i, j + 1)
            c, d = idx(i + 1, j + 1), idx(i + 1, j)
            faces += [(a, d, b), (b, d, c)] if shift > 0 else [(a, d, c), (a, c, b)]
    for j in range(nt):
        faces.append((B, idx(0, j), idx(0, j + 1)))
        faces.append((T, idx(nz, j + 1), idx(nz, j)))

    # OpenSCAD faces are clockwise seen from outside, OCC counter-clockwise -> reverse.
    triangles = [cq.Face.makeFromWires(cq.Wire.makePolygon([pts[k] for k in reversed(t)], close=True))
                 for t in faces]
    body = cq.Solid.makeSolid(cq.Shell.makeShell(triangles))
    wp = cq.Workplane("XY").newObject([body])
    return wp.clean() if clean else wp

# ---------- Degrees (same formulas as in the .scad) ----------

def cosd(a):
    return math.cos(math.radians(a))


def sind(a):
    return math.sin(math.radians(a))


# ---------- Helpers (counterparts of lib/revolve.scad) ----------

def fade(z, h, bottom=6, top=4):
    """The pattern rises from the bottom and fades out at the rim, so both stay smooth."""
    return min(1, max(0, z / bottom)) * min(1, max(0, (h - z) / top))


def smoothstep(x, a, b):
    """Smooth step 0..1 between a..b."""
    u = min(1, max(0, (x - a) / (b - a)))
    return u * u * (3 - 2 * u)


def fract(x):
    """Fractional part 0..1 (works for negatives too)."""
    return x - math.floor(x)


def triangle_wave(u):
    """Triangle wave 0..1, period 1 (peak at u = 0.5)."""
    return 1 - 2 * abs(fract(u) - 0.5)


def v_ridge(u, width):
    """V ridge: a triangle wave with its lower part cut off."""
    return max(0.0, (triangle_wave(u) - (1 - width)) / width)


def lattice(t, z, n, pitch_z, width=0.55, groove=False):
    """Two sets of V ridges twisting in opposite directions, max() -> the ridges cross."""
    a = v_ridge(n * t / 360 + z / pitch_z, width)
    b = v_ridge(n * t / 360 - z / pitch_z, width)
    return 1 - max(a, b) if groove else max(a, b)


# ---------- NURBS surface (STEP without a mesh) ----------

def revolved_surface_nurbs(h, r, nt=240, nz=160, tol=0.05):
    """The same r(t, z) as revolved_surface(), but the side is fitted as one B-spline surface.

    Instead of a mesh the STEP gets one smooth surface + two planar caps, so the file is a
    few megabytes instead of hundreds and opens in CAD as a proper solid.
    `tol` is the largest allowed deviation from the sample points (mm). With sharp ridges a
    too tight tolerance overdrives the fit and the surface starts to oscillate (control
    points fly metres away) - so the result is checked and tol loosened when needed."""
    rows = []
    r_max = 0.0
    for i in range(nz + 1):
        z = h * i / nz
        row = []
        for j in range(nt + 1):              # last column = first -> the surface closes
            t = (j % nt) * 360 / nt
            rr = r(t, z)
            r_max = max(r_max, abs(rr))
            row.append(cq.Vector(rr * cosd(t), rr * sind(t), z))
        rows.append(row)

    for attempt in range(4):
        side = cq.Face.makeSplineApprox(rows, tol=tol, maxDeg=3)
        bb = side.BoundingBox()
        reach = max(abs(bb.xmin), abs(bb.xmax), abs(bb.ymin), abs(bb.ymax))
        if reach <= 1.05 * r_max:
            break
        tol *= 4
        print(f"  fit oscillated (radius {reach:.0f} mm > {r_max:.0f} mm), tol -> {tol}", flush=True)
    else:
        raise RuntimeError(f"spline fit did not settle (radius {reach:.0f} mm, r_max {r_max:.0f} mm)")

    edges = side.Edges()
    bottom = [e for e in edges if e.Center().z < h * 0.25]
    top = [e for e in edges if e.Center().z > h * 0.75]
    if not bottom or not top:
        raise RuntimeError(f"cap edges not found ({len(edges)} edges)")
    caps = [_cap(r, 0.0, nt, bottom), _cap(r, h, nt, top)]
    body = cq.Solid.makeSolid(_sew([side] + caps, max(0.2, 4 * tol)))
    return cq.Workplane("XY").newObject([body])


def _cap(r, z, nt, edges):
    """Bottom or top face at height z.

    Patterned pots fade the pattern to zero at the ends, so the edge is a circle and the cap
    can be an exact planar circle. The spline fit leaves its own boundary curve a few
    hundredths outside this plane - which is why the sewing uses a loose tolerance.
    If the edge is not a circle, the side's own boundary curve is used."""
    radii = [r(j * 360 / 16, z) for j in range(16)]
    if max(radii) - min(radii) < 1e-6:
        return cq.Face.makeFromWires(cq.Wire.makeCircle(radii[0], cq.Vector(0, 0, z), cq.Vector(0, 0, 1)))
    return cq.Face.makeFromWires(cq.Wire.assembleEdges(edges))


def _sew(faces, tol):
    """Sew faces into a shell with the given tolerance (cq.Shell.makeShell is strict)."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_Sewing
    sewing = BRepBuilderAPI_Sewing(tol)
    for f in faces:
        sewing.Add(f.wrapped)
    sewing.Perform()
    shell = cq.Shape.cast(sewing.SewedShape())
    if not isinstance(shell, cq.Shell):
        raise RuntimeError(f"sewing produced a {type(shell).__name__}, not a shell")
    return shell


# ---------- Solid of revolution (rotationally symmetric shapes) ----------

def revolved_solid(h, profile, n=80):
    """A true solid of revolution: the silhouette r(u), u = 0..1, is fitted as a spline and
    revolved around the Z axis. The STEP gets one surface of revolution -> kilobytes."""
    pts = [(profile(i / n), h * i / n) for i in range(n + 1)]
    return (cq.Workplane("XZ")
            .moveTo(*pts[0])
            .spline(pts[1:])
            .lineTo(0, h)
            .lineTo(0, 0)
            .close()
            .revolve(360, (0, 0, 0), (0, 1, 0)))
