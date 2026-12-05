"""Coloured STEP -> Bambu Studio 3MF with the face colours as ready-made painting (paint_color).

Bambu Studio does not read the colours of a STEP or STL, but in its 3MF project every
triangle can carry a `paint_color` attribute (same encoding as PrusaSlicer's
mmu_segmentation). This tool tessellates the STEP face by face, gives the triangles of each
coloured face the filament number of that colour and writes the 3MF on top of a template
project (printer, filament and process settings). The result opens in Bambu Studio as one
object with the painting in place, as if it had been painted by hand.

    python tools/paint_3mf.py ref/left.step ref/template.3mf work/left.3mf [--down|--up|--in-place]
           [--max-area 5000] [--color ffffff=2 ...] [--images work/paint]

Colours map to the nearest colour of the template's `filament_colour` list (1-based number);
the body's own colour (no face colour) stays the default filament 1. `--color` overrides.
`--max-area` leaves coloured faces larger than this unpainted (a whole side coloured by
accident in CAD). `--down` (default) turns the body so that the mean normal of the painted
faces points at the bed, so the colours go into the first layers like in the template.

Encoding (TriangleSelector::serialize): the triangle string is read from its last character
as hex nibbles, bits LSB first: 2 bits split (0 = not split), 2 bits state; state 3 means
"3 + the next 4 bits". State n = filament n. So 1->"4", 2->"8", 3->"0C", 4->"1C", 5->"2C".

The old Finnish flags (--alas, --ylos, --paikallaan, --max-ala, --vari, --poikkeama, --kuvat)
still work.
"""
import argparse
import json
import os
import pathlib
import re
import sys
import zipfile

import numpy as np


def encode_state(state):
    """Filament number -> paint_color string (unsplit triangle)."""
    if state <= 0:
        return ""
    if state < 3:
        return f"{state << 2:X}"
    return f"{state - 3:X}C"


def read_step(path, deflection=0.05, angle=0.3):
    """STEP -> (V, T, face id per triangle, faces: [(rgb|None, area)], body colour)."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepGProp import BRepGProp
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.GProp import GProp_GProps
    from OCP.Quantity import Quantity_Color
    from OCP.STEPCAFControl import STEPCAFControl_Reader
    from OCP.TCollection import TCollection_ExtendedString
    from OCP.TDF import TDF_LabelSequence
    from OCP.TDocStd import TDocStd_Document
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS
    from OCP.XCAFDoc import XCAFDoc_ColorType, XCAFDoc_DocumentTool

    doc = TDocStd_Document(TCollection_ExtendedString("doc"))
    r = STEPCAFControl_Reader()
    r.SetColorMode(True)
    if r.ReadFile(str(path)) != 1:
        raise RuntimeError(f"reading the STEP failed: {path}")
    r.Transfer(doc)
    st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    ct = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    labels = TDF_LabelSequence()
    st.GetFreeShapes(labels)
    if labels.Length() != 1:
        raise RuntimeError(f"expected one body, the STEP has {labels.Length()}")
    shape = st.GetShape_s(labels.Value(1))
    BRepMesh_IncrementalMesh(shape, deflection, False, angle, True)

    c = Quantity_Color()

    def colour(s):
        for t in (XCAFDoc_ColorType.XCAFDoc_ColorSurf, XCAFDoc_ColorType.XCAFDoc_ColorGen):
            if ct.GetColor(s, t, c):
                return (round(c.Red(), 3), round(c.Green(), 3), round(c.Blue(), 3))
        return None

    V, T, face_id, faces = [], [], [], []
    ex = TopExp_Explorer(shape, TopAbs_FACE)
    while ex.More():
        f = TopoDS.Face_s(ex.Current())
        ex.Next()
        gp = GProp_GProps()
        BRepGProp.SurfaceProperties_s(f, gp)
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(f, loc)
        if tri is None:
            continue
        trsf = loc.Transformation()
        off = len(V)
        for i in range(1, tri.NbNodes() + 1):
            p = tri.Node(i).Transformed(trsf)
            V.append((p.X(), p.Y(), p.Z()))
        reversed_ = f.Orientation().name == "TopAbs_REVERSED"
        for i in range(1, tri.NbTriangles() + 1):
            a, b, d = tri.Triangle(i).Get()
            if reversed_:
                T.append((a - 1 + off, d - 1 + off, b - 1 + off))
            else:
                T.append((a - 1 + off, b - 1 + off, d - 1 + off))
            face_id.append(len(faces))
        faces.append((colour(f), gp.Mass()))
    return np.array(V), np.array(T), np.array(face_id), faces, colour(shape)


def clean_mesh(V, T, states):
    """Merge points repeated on face borders, drop degenerate triangles, turn the normals
    outwards. Returns (V, T, states) and checks that the mesh is watertight."""
    import trimesh
    m = trimesh.Trimesh(V, T, process=False)
    m.merge_vertices(merge_tex=True, merge_norm=True)
    ok = m.nondegenerate_faces()
    states = states[ok]
    m.update_faces(ok)
    m.remove_unreferenced_vertices()
    if not m.is_watertight:
        raise RuntimeError("the tessellated mesh is not watertight: raise --tolerance or fix the STEP")
    if m.volume < 0:
        m.invert()
    return np.asarray(m.vertices), np.asarray(m.faces), states


def rotation_to(n, target):
    """Rotation matrix taking the unit vector n to the unit vector target (Rodrigues)."""
    n, target = n / np.linalg.norm(n), target / np.linalg.norm(target)
    v = np.cross(n, target)
    s, cth = np.linalg.norm(v), float(np.dot(n, target))
    if s < 1e-9:
        if cth > 0:
            return np.eye(3)
        # opposite: 180 degrees around some perpendicular axis
        a = np.cross(n, [1, 0, 0]) if abs(n[0]) < 0.9 else np.cross(n, [0, 1, 0])
        a /= np.linalg.norm(a)
        return 2 * np.outer(a, a) - np.eye(3)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K * ((1 - cth) / s ** 2)


def nearest_filament(rgb, filaments):
    """rgb (0..1) -> 1-based index into the template's filament_colour list."""
    f = np.array([[int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)] for h in filaments])
    return int(np.argmin(((f - np.array(rgb)) ** 2).sum(axis=1))) + 1


def hexa(rgb):
    return "".join(f"{int(round(x * 255)):02x}" for x in rgb)


def mesh_xml(V, T, states):
    verts = "".join(f'     <vertex x="{x:.6g}" y="{y:.6g}" z="{z:.6g}"/>\n' for x, y, z in V)
    rows = []
    for (a, b, c), t in zip(T, states):
        paint = f' paint_color="{encode_state(t)}"' if t else ""
        rows.append(f'     <triangle v1="{a}" v2="{b}" v3="{c}"{paint}/>\n')
    tris = "".join(rows)
    return f"<mesh>\n    <vertices>\n{verts}    </vertices>\n    <triangles>\n{tris}    </triangles>\n   </mesh>"


def write_3mf(template, target, name, V, T, states):
    """Template project settings + this mesh (centred on the origin) -> target.3mf."""
    with zipfile.ZipFile(template) as z:
        files = {i.filename: z.read(i.filename) for i in z.infolist()}
    model = files["3D/3dmodel.model"].decode()
    paths = re.findall(r'<component p:path="([^"]+)"', model)
    if len(paths) != 1:
        raise ValueError(f"the template must have exactly one object, found {len(paths)}")
    mesh_path = paths[0].lstrip("/")
    conf = json.loads(files["Metadata/project_settings.config"])
    area = np.array([[float(c) for c in p.split("x")] for p in conf["printable_area"]])
    centre = (area.min(axis=0) + area.max(axis=0)) / 2
    size = V.max(axis=0) - V.min(axis=0)
    if size[0] > np.ptp(area[:, 0]) or size[1] > np.ptp(area[:, 1]):
        raise ValueError(f"{size[0]:.0f} x {size[1]:.0f} mm does not fit the bed")
    half_z = size[2] / 2

    files[mesh_path] = re.sub(r"<mesh>.*</mesh>", lambda _: mesh_xml(V, T, states),
                              files[mesh_path].decode(), flags=re.S).encode()
    model = re.sub(r'(<item [^>]*transform=")([^"]*)(")',
                   lambda m: f'{m[1]}1 0 0 0 1 0 0 0 1 {centre[0]:g} {centre[1]:g} {half_z:g}{m[3]}', model)
    model = re.sub(r'(<metadata name="Title">)[^<]*(</metadata>)', rf"\g<1>{name}\g<2>", model)
    files["3D/3dmodel.model"] = model.encode()

    ms = files["Metadata/model_settings.config"].decode()
    ms = re.sub(r'(key="name" value=")[^"]*', rf"\g<1>{name}", ms)
    ms = re.sub(r'(key="source_file" value=")[^"]*', rf"\g<1>{name}.step", ms)
    for axis, value in zip("xyz", (size[0] / 2, size[1] / 2, half_z)):
        ms = re.sub(rf'(key="source_offset_{axis}" value=")[^"]*', rf"\g<1>{value:g}", ms)
    ms = re.sub(r'(<assemble_item [^>]*transform=")[^"]*', rf"\g<1>1 0 0 0 1 0 0 0 1 0 0 {half_z:g}", ms)
    files["Metadata/model_settings.config"] = ms.encode()

    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for fname, data in files.items():
            if fname.endswith((".gcode", ".gcode.md5", ".png")):
                continue  # the template's G-code and thumbnails; Studio makes new ones
            z.writestr(fname, data)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", type=pathlib.Path)
    ap.add_argument("template", type=pathlib.Path, help="Bambu Studio project (.3mf) whose settings are used")
    ap.add_argument("target", type=pathlib.Path)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--down", "--alas", dest="down", action="store_true", help="painted side on the bed (default)")
    g.add_argument("--up", "--ylos", dest="up", action="store_true", help="painted side up")
    g.add_argument("--in-place", "--paikallaan", dest="in_place", action="store_true",
                   help="do not rotate, only centre")
    ap.add_argument("--max-area", "--max-ala", dest="max_area", type=float, default=None,
                    help="coloured faces larger than this are left unpainted (mm2)")
    ap.add_argument("--color", "--vari", dest="color", action="append", default=[], metavar="RRGGBB=N",
                    help="force a colour to filament N")
    ap.add_argument("--tolerance", "--poikkeama", dest="tolerance", type=float, default=0.05,
                    help="tessellation tolerance in mm")
    ap.add_argument("--images", "--kuvat", dest="images", type=pathlib.Path,
                    help="write one STL per state into this folder for previews")
    a = ap.parse_args()

    V, T, face_id, faces, body = read_step(a.step, a.tolerance)
    with zipfile.ZipFile(a.template) as z:
        filaments = json.loads(z.read("Metadata/project_settings.config"))["filament_colour"]
    forced = {k.lower().lstrip("#"): int(v) for k, v in (s.split("=") for s in a.color)}

    mapping = {}
    for rgb, _ in faces:
        if rgb is None or rgb in mapping:
            continue
        mapping[rgb] = forced.get(hexa(rgb), nearest_filament(rgb, filaments))
    print(f"body colour {body} -> filament 1 ({filaments[0]})")
    for rgb, n in mapping.items():
        print(f"face colour #{hexa(rgb)} -> filament {n} ({filaments[n - 1]})")

    face_state = np.zeros(len(faces), dtype=int)
    for i, (rgb, area) in enumerate(faces):
        if rgb is None:
            continue
        if a.max_area is not None and area > a.max_area:
            print(f"skipping coloured face #{hexa(rgb)} {area:.0f} mm2 (> --max-area {a.max_area:g})")
            continue
        face_state[i] = mapping[rgb]
    states = face_state[face_id]
    V, T, states = clean_mesh(V, T, states)

    if not a.in_place:
        painted = states > 0
        if not painted.any():
            raise RuntimeError("no painted faces")
        e1 = V[T[painted, 1]] - V[T[painted, 0]]
        e2 = V[T[painted, 2]] - V[T[painted, 0]]
        n = np.cross(e1, e2).sum(axis=0)  # area-weighted mean normal
        R = rotation_to(n, np.array([0, 0, 1.0 if a.up else -1.0]))
        V = V @ R.T
    V = V - (V.min(axis=0) + V.max(axis=0)) / 2

    name = a.target.stem
    write_3mf(a.template, a.target, name, V, T, states)
    size = V.max(axis=0) - V.min(axis=0)
    print(f"{a.target}: {len(T)} triangles, {int((states > 0).sum())} painted, "
          f"size {size[0]:.1f} x {size[1]:.1f} x {size[2]:.1f} mm")
    for t in sorted(set(states.tolist())):
        if t:
            print(f"   filament {t}: {int((states == t).sum())} triangles, paint_color=\"{encode_state(t)}\"")

    if a.images:
        import trimesh
        a.images.mkdir(parents=True, exist_ok=True)
        for t in sorted(set(states.tolist())):
            trimesh.Trimesh(V, T[states == t], process=False).export(a.images / f"{name}_state{t}.stl")
    sys.stdout.flush()
    os._exit(0)  # OCP crashes the interpreter at exit on Windows


if __name__ == "__main__":
    main()
