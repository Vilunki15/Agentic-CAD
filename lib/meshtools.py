"""Mesh models: editing a ready-made STL (notches, holes, add-ons) with manifold3d.

The CGAL of OpenSCAD 2021.01 often crashes on loaded meshes (degenerate triangles), and
CadQuery does no booleans on meshes. manifold3d does the cuts in seconds and the result is
always watertight if the source is. The model defines `mesh = to_trimesh(...)`
(trimesh.Trimesh); build.py writes an STL from it.

The working type is manifold3d.Manifold; the helpers return it and `to_trimesh` converts the
result to trimesh at the end. Operators: a - b cuts, a + b unions, a ^ b intersects.

    from meshtools import load_stl, rounded_box, to_trimesh
"""
import numpy as np
import trimesh
import manifold3d as mf


def to_manifold(t):
    """trimesh -> Manifold. Stops if the mesh is not usable (hole, flipped triangle)."""
    m = mf.Manifold(mf.Mesh(vert_properties=np.asarray(t.vertices, dtype=np.float32),
                            tri_verts=np.asarray(t.faces, dtype=np.uint32)))
    if m.status() != mf.Error.NoError:
        raise ValueError(f"mesh not usable for manifold3d: {m.status()}")
    return m


def load_stl(path):
    """Load an STL as a Manifold. Give the path relative to the model file (pathlib)."""
    return to_manifold(trimesh.load(str(path), force="mesh"))


def to_trimesh(m):
    """Manifold -> trimesh.Trimesh (the type build.py expects)."""
    mesh = m.to_mesh()
    return trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts))


def box(size, corner=(0, 0, 0)):
    """Box with its minimum corner at `corner` and size [x, y, z]."""
    return mf.Manifold.cube(size).translate(list(corner))


def rounded_box(size, r, corner=(0, 0, 0), axis="z", n=48):
    """Box whose edges parallel to `axis` are rounded with radius r.

    size = [x, y, z], corner = minimum corner. axis "z": rounding in the xy plane (like
    rounded_plate in common.scad), "x": rounding in the yz plane (e.g. a wall notch seen
    from the side).
    """
    size = list(size)
    j = {"x": [1, 2, 0], "y": [2, 0, 1], "z": [0, 1, 2]}[axis]   # (width, height, depth)
    w, h, d = size[j[0]], size[j[1]], size[j[2]]
    prof = mf.CrossSection.square([w - 2 * r, h - 2 * r], center=True)
    prof = prof.offset(r, mf.JoinType.Round, circular_segments=n)
    body = mf.Manifold.extrude(prof, d).translate([0, 0, -d / 2])  # centred
    if axis == "x":
        body = body.rotate([90, 0, 90])     # xy profile -> yz plane, extruded along x
    elif axis == "y":
        body = body.rotate([90, 0, 0])      # xy profile -> xz plane, extruded along y
    centre = [corner[i] + size[i] / 2 for i in range(3)]
    return body.translate(centre)


def cylinder(d, h, base=(0, 0, 0), axis="z", n=64):
    """Cylinder with its base centre at `base`, growing along +axis."""
    s = mf.Manifold.cylinder(h, d / 2, d / 2, n)
    if axis == "x":
        s = s.rotate([0, 90, 0])
    elif axis == "y":
        s = s.rotate([-90, 0, 0])
    return s.translate(list(base))


def to_corner(m, corner=(0, 0, 0)):
    """Move the body so that the minimum corner of its bounding box is at `corner`.

    Downloaded STLs often sit at an arbitrary origin; this puts different versions of the
    same part in one frame, so the cut dimensions are shared.
    """
    lo = np.array(m.bounding_box()[:3], dtype=float)   # (xmin, ymin, zmin, xmax, ymax, zmax)
    return m.translate(list(np.array(corner, dtype=float) - lo))
