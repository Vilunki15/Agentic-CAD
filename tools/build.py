#!/usr/bin/env python3
"""Cross-platform build for one model in models/<category>/<name>/ (Windows, Linux, macOS).

    python tools/build.py <name> [--test] [--export] [--part PART] [--dxf] [--profile [T]]

Models are grouped by category: models/<category>/<name>/. <name> is unique across
categories and is looked up from all of them (category/name also works). The category
also groups the exports: everything goes to export/<category>/.

Model source is either
    <name>.scad   OpenSCAD  -> previews, STL
    .py with `mesh = trimesh.Trimesh`  (edited STL, lib/meshtools.py) -> previews, STL
    <name>.py     CadQuery  -> previews, STL, STEP
If both exist they split the work: .scad renders the previews and meshes the STL, .py is
evaluated on --export only and writes the STEP. --source forces one source to do everything.

(default)  preview PNGs only         -> <model>/preview/{iso,front,side,top}.png
                                        + copies in preview/<name>_*.png (top level, emptied
                                        on every build: always the latest previews only)
                                        + the 3D model in preview/ for a look in the slicer:
                                        <name>.step (CadQuery, `colors` as one assembly) or
                                        <name>.stl (mesh models; .scad models with --test)
--test     also a test STL           -> <model>/work/<name>.stl        (not in git)
--export   also the FINAL file       -> export/<category>/<name>.step  (CadQuery: STEP is the
                                        primary format, no STL/3MF is exported next to it)
                                        export/<category>/<name>.stl   (OpenSCAD-only models)
--dxf      also a DXF drawing per part (laser/plate cutting, CAD) -> preview/<name>.dxf +
           <model>/preview/dxf.png; with --export also export/<category>/<name>.dxf.
           CadQuery: exact section (true arcs) at the model's `dxf_z` (default: mid-height),
           or the model's own `dxf = {"name": shape_or_2d, ...}` (then written without --dxf too).
           .scad / mesh models: section of the test STL (implies --test).
--part X   one part of a multi-part model: .scad gets -D part="X", .py uses parts["X"];
           output files are named <name>_X.*
A multi-part model (`parts` with several parts, or a .scad built with --part) exports into
its own project folder export/<category>/<name>/<name>_<part>.*; single-part models stay
directly in export/<category>/.
--source T force source type (py|scad) when both exist
--profile [T]  also a Bambu Studio print profile export/<category>/<name>.3mf from the
           template lib/profiles/<T>_template.3mf (default: longest prefix of <name>)

A `colors` model may also define `series = {"file": colors | callable}` (+ `series_folder`):
--export then also writes every variant to export/<category>/<series_folder>/, --test renders
them all into <model>/preview/series.png.

A CadQuery model module defines `result` (one part) or `parts = {"lid": ..., ...}`.
A multi-part CadQuery model may add `assembly = {"name": (shape, "#rrggbb[aa]"), ...}`: the
plain {iso,front,side,top}.png then show that assembly, the parts keep their _<part> previews.
The assembly is never exported.
A part may itself be multi-colour: `parts = {"lid": {"base": (shape, "#hex"), "text": ...}}`
is written like a `colors` model, one STEP assembly <name>_lid.step with a body per colour.
An OpenSCAD multi-part model uses a `part = "all";` variable (see AGENTS.md).

Old Finnish names (models in mallit/, osat/varit/kokoonpano/sarja/sarja_kansio/verkko,
the .scad variable `osa`, --testi/--osa/--lahde/--profiili, lib/profiilit/*_pohja.3mf) still
work and print a notice; `python tools/migrate.py` converts a workspace to the new names.

OpenSCAD is looked up from $OPENSCAD, PATH, then the usual install locations.
On Linux without a display, `xvfb-run` is used automatically for PNG rendering.
"""
import argparse
import importlib.util
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
MODELS = ROOT / "models"
LEGACY_MODELS = ROOT / "mallit"     # old folder name, still searched
PREVIEW = ROOT / "preview"          # top-level copies of the latest build's previews
EXPORT = ROOT / "export"            # set to export/<category> in main()
RENDERED = []                       # preview PNGs written in this run
LEGACY_USED = []                    # old names seen in this run (one notice at the end)
VIEWS = {"iso": "55,0,25", "front": "90,0,0", "side": "90,0,90", "top": "0,0,0"}
COMMON = ["--imgsize=1000,1000", "--colorscheme=Tomorrow", "--viewall", "--autocenter"]

# model attribute: (new name, old Finnish name)
MODEL_ATTRS = {"parts": "osat", "colors": "varit", "assembly": "kokoonpano", "series": "sarja",
               "series_folder": "sarja_kansio", "mesh": "verkko"}
OLD_LIB_PY = re.compile(r"^\s*(from|import)\s+(fontit|orgaaninen|ruukku|verkko)\b", re.M)
OLD_LIB_SCAD = re.compile(r"lib/(yleiset|ruukku)\.scad")
OLD_LIB_NEW = {"fontit": "fonts", "orgaaninen": "organic", "verkko": "meshtools", "yleiset": "common",
               "ruukku": "revolve"}


def say(msg):
    print(msg, flush=True)


def die(msg):
    say(f"ERROR: {msg}")
    sys.exit(1)


def legacy(what):
    if what not in LEGACY_USED:
        LEGACY_USED.append(what)


def _fits(name, value):
    """Does `value` look like the model attribute `name`? (A helper variable that happens to
    have the same name, e.g. a list called `parts`, is not mistaken for the model output.)"""
    if name == "mesh":
        return type(value).__module__.split(".")[0] == "trimesh"
    if name == "series_folder":
        return isinstance(value, str)
    return isinstance(value, dict)


def model_attr(mod, name):
    """Model attribute by its new name, falling back to the old Finnish one."""
    old = MODEL_ATTRS.get(name)
    if hasattr(mod, name) and (_fits(name, getattr(mod, name)) or not (old and hasattr(mod, old))):
        return getattr(mod, name)
    if old and hasattr(mod, old):
        legacy(f"`{old}` (now `{name}`)")
        return getattr(mod, old)
    return None


def has_attr(mod, name):
    return model_attr(mod, name) is not None


# ---------- OpenSCAD ----------

def find_openscad():
    cands = [os.environ.get("OPENSCAD"), shutil.which("openscad"), shutil.which("openscad-nightly")]
    if os.name == "nt":
        cands += [r"C:\Program Files\OpenSCAD\openscad.exe",
                  r"C:\Program Files\OpenSCAD (Nightly)\openscad.exe"]
    elif sys.platform == "darwin":
        apps = [pathlib.Path("/Applications"), pathlib.Path.home() / "Applications"]
        cands += [str(d / app / "Contents/MacOS/OpenSCAD") for d in apps
                  for app in ("OpenSCAD.app", "OpenSCAD-2021.01.app")]
    else:
        cands += ["/usr/bin/openscad", "/usr/local/bin/openscad", "/snap/bin/openscad",
                  "/var/lib/flatpak/exports/bin/org.openscad.OpenSCAD"]
    for c in cands:
        if c and pathlib.Path(c).exists():
            return c
    die("OpenSCAD not found. Install it (Windows: winget install OpenSCAD.OpenSCAD, Linux: "
        "apt install openscad, macOS: brew install --cask openscad@snapshot) "
        "or set OPENSCAD=<path to executable>.")


def openscad_cmd():
    cmd = [find_openscad()]
    headless = sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    if headless and shutil.which("xvfb-run"):
        cmd = ["xvfb-run", "-a"] + cmd
    return cmd


def run_openscad(out, extra, scad, attempts=3):
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [*openscad_cmd(), "-o", str(out), *extra, str(scad)]
    for attempt in range(1, attempts + 1):
        r = subprocess.run(cmd, capture_output=True, text=True)
        text = r.stdout + r.stderr
        for line in text.splitlines():
            if "WARNING" in line or "ERROR" in line:
                say(f"  {line.strip()}")
        if r.returncode == 0:
            return text
        # Windows: PNG write occasionally fails with exit 1 and no message (file briefly locked
        # by indexer/AV). Retry a couple of times before giving up; a real .scad error shows
        # an ERROR line above and repeats identically.
        if attempt < attempts and "ERROR" not in text:
            say(f"  openscad exit {r.returncode}, retry {attempt}/{attempts - 1}")
            time.sleep(1.5)
            continue
        for line in text.strip().splitlines()[-3:]:
            say(f"  | {line.strip()}")
        die(f"openscad failed for {out} (exit {r.returncode})")


def render_previews(scad, preview_dir, suffix, extra=()):
    for name, cam in VIEWS.items():
        png = preview_dir / f"{name}{suffix}.png"
        run_openscad(png, [*COMMON, f"--camera=0,0,0,{cam},140", *extra], scad)
        RENDERED.append(png)
        say(f"preview  {png}")


def export_scad(scad, out, extra=()):
    # 2021.01 writes ASCII STL by default (4x the size); slicers all read binary.
    fmt = ["--export-format=binstl"] if out.suffix == ".stl" else []
    text = run_openscad(out, [*fmt, *extra], scad)
    simple = next((l.strip() for l in text.splitlines() if "Simple:" in l), "")
    if not simple and out.suffix == ".stl":
        simple = stl_simple(out)       # newer OpenSCAD (Manifold backend) prints no Simple line
    say(f"export   {out}   {simple}")
    if simple and "yes" not in simple:
        say("  WARNING: mesh is not manifold (Simple: no)")


def stl_simple(stl):
    """'Simple: yes/no' for an STL from trimesh (watertight + consistent winding), or '' if
    trimesh is not installed (a pure .scad workspace without the venv)."""
    try:
        import trimesh
    except ImportError:
        return ""
    m = trimesh.load_mesh(str(stl))
    return f"Simple: {'yes' if m.is_watertight and m.is_winding_consistent else 'no'}"


# ---------- OpenSCAD model ----------

def project_folder(name):
    """Multi-part model: its exports go to export/<category>/<name>/ instead of the category
    folder, so a project's parts stay together. Single-file models stay in the category."""
    global EXPORT
    if EXPORT.name != name:
        EXPORT = EXPORT / name


def scad_part_var(scad):
    """Name of the part selector variable of a .scad model: `part`, or the old `osa`."""
    src = scad.read_text(encoding="utf-8", errors="replace")
    for old in dict.fromkeys(OLD_LIB_SCAD.findall(src)):
        legacy(f"lib/{old}.scad (now lib/{OLD_LIB_NEW[old]}.scad)")
    if re.search(r"^\s*part\s*=", src, re.M):
        return "part"
    if re.search(r"^\s*osa\s*=", src, re.M):
        legacy("the .scad variable `osa` (now `part`)")
        return "osa"
    return "part"


def build_scad(name, scad, a, paths, stl_export=True):
    if a.part:
        project_folder(name)
    extra = [f'-D{scad_part_var(scad)}="{a.part}"'] if a.part else []
    if not a.part:
        scad_part_var(scad)                             # notices only
    render_previews(scad, paths["preview"], paths["suffix"], extra)
    if a.test:
        stl = paths["work"] / f"{paths['fname']}.stl"
        export_scad(scad, stl, extra)
        shutil.copyfile(stl, PREVIEW / stl.name)        # 3D look in the slicer
    if a.export and stl_export:
        export_scad(scad, EXPORT / f"{paths['fname']}.stl", extra)
    if a.dxf and stl_export:
        dxf_from_stl(paths["work"] / f"{paths['fname']}.stl", a, paths)


# ---------- CadQuery model ----------

def load_model(path):
    for _, old in dict.fromkeys(OLD_LIB_PY.findall(path.read_text(encoding="utf-8", errors="replace"))):
        legacy(f"lib/{old}.py (now lib/{OLD_LIB_NEW[old]}.py)")
    sys.path.insert(0, str(path.parent))
    sys.path.insert(0, str(ROOT / "lib"))
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def cq_export(obj, path):
    import cadquery as cq
    path.parent.mkdir(parents=True, exist_ok=True)
    # Default tessellation (0.1 mm / 0.1 rad) is visibly faceted on curved pots, 0.01 mm
    # explodes the file (90 MB for a NURBS pot). 0.05 mm is smooth and well under what a
    # 0.4 mm nozzle resolves. STEP keeps the exact surfaces either way.
    cq.exporters.export(obj, str(path), tolerance=0.05, angularTolerance=0.1)
    if path.suffix == ".step":
        shape = obj.val() if isinstance(obj, cq.Workplane) else obj
        check_step(path, len(shape.Solids()))
    say(f"export   {path}")


def check_step(path, expected):
    """Read the STEP back: every solid must survive as a closed solid.

    An in-memory shape can pass isValid() and still be written as open shells (e.g. raw
    offset2D curves), which slicers then show as broken geometry.
    """
    import cadquery as cq
    read = cq.importers.importStep(str(path)).val()
    got = len(read.Solids())
    open_shells = sum(1 for sh in read.Shells() if not sh.Closed())
    if got != expected or open_shells:
        die(f"STEP round-trip failed for {path}: {got}/{expected} solids, {open_shells} open shells")


def build_cq(name, py, a, paths, step_only=False):
    try:
        import cadquery as cq
    except ImportError:
        die("cadquery not installed in this Python. Run tools/setup.sh (Linux) or tools/setup.ps1 (Windows).")
    mod = load_model(py)
    mesh = model_attr(mod, "mesh")
    if mesh is not None and _fits("mesh", mesh):
        build_mesh(name, mesh, a, paths)
        return
    if has_attr(mod, "colors"):
        build_cq_colors(name, model_attr(mod, "colors"), a, paths, step_only)
        if has_attr(mod, "series") and (a.export or a.test):
            build_cq_series(mod, a, paths)
        return
    if has_attr(mod, "parts"):
        parts = dict(model_attr(mod, "parts"))
        if len(parts) > 1:
            project_folder(name)
        if a.part:
            if a.part not in parts:
                die(f"part '{a.part}' not in parts: {list(parts)}")
            parts = {a.part: parts[a.part]}
        elif has_attr(mod, "assembly") and not step_only:
            stls = render_colors(color_bodies(name, model_attr(mod, "assembly")), paths, "_assembly")
            for p in stls.values():
                p.unlink()
    elif hasattr(mod, "result"):
        parts = {"": mod.result}
    else:
        die("CadQuery model must define `result` or `parts`")

    work = paths["work"]
    work.mkdir(parents=True, exist_ok=True)
    for part, obj in parts.items():
        suffix = f"_{part}" if part else ""
        fname = f"{name}{suffix}"
        if isinstance(obj, dict):                   # multi-colour part, same as a colors model
            build_cq_colors(fname, obj, a, paths, step_only, suffix)
            continue
        shape = obj.val() if isinstance(obj, cq.Workplane) else obj
        valid = shape.isValid()
        say(f"part     {fname}   Valid: {'yes' if valid else 'NO'}")

        if not step_only:
            if valid:
                cq_export(obj, PREVIEW / f"{fname}.step")   # 3D look in the slicer
            stl = work / f"{fname}.stl"
            cq_export(obj, stl)
            tmp = work / f"_import{suffix}.scad"
            tmp.write_text(f'import("{stl.name}");\n', encoding="utf-8")
            try:
                render_previews(tmp, paths["preview"], suffix)
            finally:
                tmp.unlink(missing_ok=True)
            if not a.test and not a.export:
                stl.unlink()

        if a.export:
            if not valid:
                die("Refusing to export an invalid shape")
            # STEP only: slicers (Bambu/Orca/Prusa) import it directly, an STL next to it
            # would just be the same geometry in a lossy format.
            cq_export(obj, EXPORT / f"{fname}.step")

    if hasattr(mod, "dxf"):
        for part, obj in mod.dxf.items():
            if not a.part or a.part == part:
                write_dxf(obj, f"{name}_{part}" if part else name, a, paths, getattr(mod, "dxf_z", None))
    elif a.dxf:
        for part, obj in parts.items():
            if isinstance(obj, dict):               # multi-colour part: section all bodies
                obj = cq.Compound.makeCompound([color_bodies(part, {k: v})[k][1] for k, v in obj.items()])
            write_dxf(obj, f"{name}_{part}" if part else name, a, paths, getattr(mod, "dxf_z", None))


def build_mesh(name, mesh, a, paths):
    """Mesh model (`mesh = trimesh.Trimesh`, see lib/meshtools.py): an edited STL.

    The source is a mesh, so the export is an STL (there is no exact geometry for STEP).
    Previews come from work/<name>.stl like for CadQuery models.
    """
    import trimesh
    if not isinstance(mesh, trimesh.Trimesh):
        die("`mesh` must be a trimesh.Trimesh (use meshtools.to_trimesh())")
    valid = mesh.is_watertight and mesh.is_winding_consistent
    say(f"mesh     {name}   {len(mesh.faces)} tris, {mesh.volume:.0f} mm3   "
        f"Simple: {'yes' if valid else 'no'}")
    work = paths["work"]
    work.mkdir(parents=True, exist_ok=True)
    stl = work / f"{paths['fname']}.stl"
    mesh.export(str(stl))
    tmp = work / f"_import{paths['suffix']}.scad"
    tmp.write_text(f'import("{stl.name}");\n', encoding="utf-8")
    try:
        render_previews(tmp, paths["preview"], paths["suffix"])
    finally:
        tmp.unlink(missing_ok=True)
    shutil.copyfile(stl, PREVIEW / stl.name)            # 3D look in the slicer
    if a.export:
        if not valid:
            die("Refusing to export a non-manifold mesh")
        out = EXPORT / f"{paths['fname']}.stl"
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(stl, out)
        say(f"export   {out}")
    if a.dxf:
        dxf_from_stl(stl, a, paths)
    if not a.test and not a.export:
        stl.unlink()


# ---------- DXF ----------

def write_dxf(obj, fname, a, paths, z=None):
    """2D drawing as DXF: a 3D solid is sectioned at z (default: mid-height) and moved to z=0,
    2D content (faces, wires, sketch) is written as is. OCC keeps true arcs and splines."""
    import cadquery as cq
    if isinstance(obj, cq.Sketch):
        obj = cq.Workplane("XY").placeSketch(obj)
    shape = obj.val() if isinstance(obj, cq.Workplane) and len(obj.vals()) == 1 else (
        cq.Compound.makeCompound(obj.vals()) if isinstance(obj, cq.Workplane) else obj)
    if shape.Solids():
        bb = shape.BoundingBox()
        zz = (bb.zmin + bb.zmax) / 2 if z is None else z
        section = cq.Workplane("XY").add(shape).section(zz).val().translate((0, 0, -zz))
    else:
        section = shape
    targets = [paths["work"] / f"{fname}.dxf", PREVIEW / f"{fname}.dxf"]
    if a.export:
        targets.append(EXPORT / f"{fname}.dxf")
    for t in targets:
        t.parent.mkdir(parents=True, exist_ok=True)
        cq.exporters.export(cq.Workplane("XY").add(section), str(t))
        say(f"export   {t}")
    render_dxf(targets[0], paths, fname)


def dxf_from_stl(stl, a, paths, z=None):
    """DXF of a mesh model: OpenSCAD section of the test STL at z (default: mid-height)."""
    zz = sum(stl_z(stl)) / 2 if z is None else z
    tmp = stl.parent / "_dxf.scad"
    tmp.write_text(f'projection(cut=true) translate([0,0,{-zz:.4f}]) import("{stl.name}");\n',
                   encoding="utf-8")
    targets = [stl.with_suffix(".dxf"), PREVIEW / f"{stl.stem}.dxf"]
    if a.export:
        targets.append(EXPORT / f"{stl.stem}.dxf")
    try:
        for t in targets:
            run_openscad(t, [], tmp)
            say(f"export   {t}")
    finally:
        tmp.unlink(missing_ok=True)
    render_dxf(targets[0], paths, stl.stem)


def stl_z(stl):
    """(zmin, zmax) of an STL, binary or ASCII, without extra libraries."""
    import struct
    data = stl.read_bytes()
    n = struct.unpack_from("<I", data, 80)[0] if len(data) >= 84 else 0
    if len(data) == 84 + 50 * n:
        zs = [struct.unpack_from("<f", data, 84 + 50 * i + 12 + 12 * v + 8)[0]
              for i in range(n) for v in range(3)]
    else:
        zs = [float(l.split()[3]) for l in data.decode(errors="ignore").splitlines()
              if l.strip().startswith("vertex")]
    return min(zs), max(zs)


def render_dxf(dxf, paths, fname):
    """Top-view PNG of a DXF (what a laser would cut) -> <model>/preview/dxf[_part].png."""
    tmp = dxf.parent / "_dxf_image.scad"
    tmp.write_text(f'linear_extrude(1) import("{dxf.name}");\n', encoding="utf-8")
    png = paths["preview"] / f"dxf{fname[len(paths['fname']) - len(paths['suffix']):]}.png"
    try:
        run_openscad(png, ["--imgsize=1000,1000", "--colorscheme=Tomorrow", "--viewall",
                           "--autocenter", "--camera=0,0,0,0,0,0,140"], tmp)
    finally:
        tmp.unlink(missing_ok=True)
    RENDERED.append(png)
    say(f"preview  {png}")


def build_cq_colors(name, colors, a, paths, step_only=False, suffix=""):
    """Multi-colour print: one object, one body per filament.

    `colors = {"body": (shape, "#2e7d32"), "text": shape, ...}` (colour optional).
    STEP -> export/<name>.step as an assembly, one named + coloured solid per entry
    (the slicer loads it as one object with a part per colour). No STL is exported.
    `suffix` names the previews of one multi-colour part of a multi-part model (_<part>).
    """
    bodies = color_bodies(name, colors)
    if not step_only:
        stls = render_colors(bodies, paths, name, suffix)
        if not a.test and not a.export:
            for p in stls.values():
                p.unlink()
        if all(b[3] for b in bodies.values()):
            write_colors(name, bodies, PREVIEW)           # 3D look in the slicer, one assembly

    if a.export:
        write_colors(name, bodies, EXPORT)


def render_colors(bodies, paths, stem, suffix=""):
    """Coloured previews of color_bodies(); returns the work/<stem>_<colour>.stl meshes."""
    work = paths["work"]
    work.mkdir(parents=True, exist_ok=True)
    stls = {}
    for colour, (obj, _, hexa, _) in bodies.items():
        stls[colour] = work / f"{stem}_{colour}.stl"
        cq_export(obj, stls[colour])
    tmp = work / "_import_colors.scad"
    tmp.write_text("".join(f'color("{bodies[c][2]}") import("{p.name}");\n'
                           for c, p in stls.items()), encoding="utf-8")
    try:
        render_previews(tmp, paths["preview"], suffix)
    finally:
        tmp.unlink(missing_ok=True)
    return stls


def color_bodies(name, colors):
    """colors dict -> {colour: (obj, shape, hexa, valid)}, prints validity per body."""
    import cadquery as cq
    default = ["#2e7d32", "#f5f5f5", "#1565c0", "#c62828"]
    bodies = {}
    for i, (colour, v) in enumerate(colors.items()):
        obj, hexa = v if isinstance(v, tuple) else (v, default[i % len(default)])
        shape = obj.val() if isinstance(obj, cq.Workplane) else obj
        valid = shape.isValid()
        say(f"body     {name}_{colour}   Valid: {'yes' if valid else 'NO'}   V={shape.Volume():.1f} mm3")
        bodies[colour] = (obj, shape, hexa, valid)
    return bodies


def write_colors(name, bodies, target):
    """One STEP assembly <target>/<name>.step, one named + coloured body per colour."""
    import cadquery as cq
    if not all(b[3] for b in bodies.values()):
        die("Refusing to export an invalid shape")
    assy = cq.Assembly(name=name)
    for colour, (_, shape, hexa, _) in bodies.items():
        rgb = [int(hexa.lstrip("#")[k:k + 2], 16) / 255 for k in (0, 2, 4)]
        assy.add(shape, name=colour, color=cq.Color(*rgb, 1.0))
    step = target / f"{name}.step"
    step.parent.mkdir(parents=True, exist_ok=True)
    assy.export(str(step), exportType="STEP")
    check_step(step, sum(len(b[1].Solids()) for b in bodies.values()))
    say(f"export   {step}   ({len(bodies)} bodies, round-trip ok)")


def build_cq_series(mod, a, paths):
    """Series of variants: `series = {"file": colors_dict | callable -> colors_dict}`.

    --export writes each into export/<category>/<series_folder>/ (default: model name).
    --test   renders all of them side by side into <model>/preview/series.png (top view).
    """
    folder = model_attr(mod, "series_folder") or paths["fname"]
    work = paths["work"] / "series"
    work.mkdir(parents=True, exist_ok=True)
    rows, x, y, tallest = [], 0.0, 0.0, 0.0
    per_row = 7                      # previews: this many variants per row
    for n, (fname, v) in enumerate(model_attr(mod, "series").items()):
        bodies = color_bodies(fname, v() if callable(v) else v)
        if a.export:
            write_colors(fname, bodies, EXPORT / folder)
        if a.test:
            bb = next(iter(bodies.values()))[1].BoundingBox()
            if n and n % per_row == 0:
                x, y, tallest = 0.0, y - tallest - 10, 0.0
            tallest = max(tallest, bb.ylen)
            x += -bb.xmin if x else 0
            for colour, (obj, _, hexa, _) in bodies.items():
                stl = work / f"{fname}_{colour}.stl"
                cq_export(obj, stl)
                rows.append(f'translate([{x:.2f},{y:.2f},0]) color("{hexa}") import("{stl.name}");\n')
            x += bb.xmax + 5
    if a.test and rows:
        tmp = work / "_series.scad"
        tmp.write_text("".join(rows), encoding="utf-8")
        png = paths["preview"] / "series.png"
        try:
            run_openscad(png, ["--imgsize=2400,1400", "--colorscheme=Tomorrow", "--viewall",
                               "--autocenter", "--camera=0,0,0,0,0,0,140"], tmp)
        finally:
            tmp.unlink(missing_ok=True)
        RENDERED.append(png)
        say(f"preview  {png}")


# ---------- Bambu Studio print profile ----------

def profile_templates():
    """{prefix: path} of lib/profiles/<prefix>_template.3mf (+ old lib/profiilit/*_pohja.3mf)."""
    found = {}
    for folder, ending in ((ROOT / "lib" / "profiilit", "_pohja.3mf"), (ROOT / "lib" / "profiles", "_template.3mf")):
        for p in folder.glob(f"*{ending}"):
            if ending == "_pohja.3mf":
                legacy("lib/profiilit/<x>_pohja.3mf (now lib/profiles/<x>_template.3mf)")
            found[p.name[:-len(ending)]] = p
    return found


def build_profile(a, paths):
    """work/<fname>.stl + template project -> sliced export/<fname>.3mf (see profile_3mf.py)."""
    sys.path.insert(0, str(ROOT / "tools"))
    import profile_3mf
    templates = profile_templates()
    if a.profile:
        if a.profile not in templates:
            die(f"no template lib/profiles/{a.profile}_template.3mf (have: {list(templates)})")
        template = templates[a.profile]
    else:
        matching = sorted((k for k in templates if a.name.startswith(k)), key=len)
        if not matching:
            die(f"no template matches '{a.name}'; give one: --profile <{'|'.join(templates)}>")
        template = templates[matching[-1]]
    stl = paths["work"] / f"{paths['fname']}.stl"
    if not stl.exists():
        die(f"no mesh for the profile: {stl} (multi-colour models are not supported yet)")
    target = EXPORT / f"{paths['fname']}.3mf"
    try:
        summary = profile_3mf.make_profile(template, stl, paths["fname"], target,
                                           paths["work"] / "profile")
    except Exception as e:
        die(f"profile failed: {e}")
    say(f"profile  {target}   ({template.name}: {summary})")


# ---------- model lookup + top-level previews ----------

def find_model(name):
    """models/<category>/<name>/ for a bare name (unique across categories), or category/name.
    The old folder mallit/ is searched too."""
    name = name.replace("\\", "/").strip("/")
    bases = [b for b in (MODELS, LEGACY_MODELS) if b.is_dir()]
    if not bases:
        die(f"No models folder: {MODELS}")
    if "/" in name:
        for base in bases:
            d = base / name
            if d.is_dir():
                if base == LEGACY_MODELS:
                    legacy("the folder mallit/ (now models/)")
                return d
        die(f"Model folder not found: {MODELS / name}")
    hits = [d for base in bases for d in base.glob(f"*/{name}") if d.is_dir()]
    if not hits:
        categories = ", ".join(sorted({k.name for base in bases for k in base.iterdir() if k.is_dir()}))
        die(f"Model '{name}' not found in models/<category>/ (categories: {categories})")
    if len(hits) > 1:
        die(f"Model name '{name}' is ambiguous: {[str(d.relative_to(ROOT)) for d in hits]}")
    if hits[0].parent.parent == LEGACY_MODELS:
        legacy("the folder mallit/ (now models/)")
    return hits[0]


def empty_preview():
    """Empty the top-level preview/ at the start of a run (keeps .gitkeep).

    The build writes the 3D model straight into it, the PNG copies follow at the end.
    """
    PREVIEW.mkdir(exist_ok=True)
    for f in PREVIEW.iterdir():
        if f.is_file() and f.name != ".gitkeep":
            f.unlink()


def copy_previews(name):
    """Copy this run's PNGs into the top-level preview/ as <name>_<image>.png."""
    for png in RENDERED:
        if png.exists():
            shutil.copyfile(png, PREVIEW / f"{name}_{png.name}")
    if RENDERED:
        say(f"preview/ {len(RENDERED)} images -> {PREVIEW}")


# ---------- main ----------

OLD_FLAGS = {"--testi": "--test", "--osa": "--part", "--lahde": "--source", "--profiili": "--profile"}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("name")
    ap.add_argument("--test", "--testi", dest="test", action="store_true",
                    help="also a test STL <model>/work/<name>.stl")
    ap.add_argument("--export", action="store_true", help="also the final file into export/")
    ap.add_argument("--part", "--osa", dest="part", default=None, help="one part of a multi-part model")
    ap.add_argument("--dxf", action="store_true",
                    help="also a DXF section/drawing per part (see the module docstring)")
    ap.add_argument("--source", "--lahde", dest="source", choices=["py", "scad"], default=None,
                    help="force the source type when both .py and .scad exist (default: py)")
    ap.add_argument("--profile", "--profiili", dest="profile", nargs="?", const="", default=None,
                    metavar="TEMPLATE",
                    help="also a Bambu Studio print profile export/<name>.3mf from the template "
                         "lib/profiles/<TEMPLATE>_template.3mf (default: longest prefix of <name>)")
    for flag, new in OLD_FLAGS.items():
        if flag in sys.argv[1:]:
            legacy(f"the flag {flag} (now {new})")
    a = ap.parse_args()
    if a.profile is not None:
        a.test = True                     # the profile is built from the work/ STL

    global EXPORT
    model_dir = find_model(a.name)
    a.name = model_dir.name
    EXPORT = ROOT / "export" / model_dir.parent.name
    py, scad = model_dir / f"{a.name}.py", model_dir / f"{a.name}.scad"
    if not py.exists() and not scad.exists():
        die(f"Model not found: {py} / {scad}")

    suffix = f"_{a.part}" if a.part else ""
    paths = {"preview": model_dir / "preview", "work": model_dir / "work",
             "suffix": suffix, "fname": f"{a.name}{suffix}"}
    paths["preview"].mkdir(parents=True, exist_ok=True)
    empty_preview()

    use_py = py.exists() if a.source is None else a.source == "py"
    if use_py and not py.exists():
        die(f"no .py source: {py}")
    if not use_py and not scad.exists():
        die(f"no .scad source: {scad}")
    if a.dxf and not use_py:
        a.test = True                     # .scad DXF is a section of the test STL
    # Both sources present: each does what it is good at. OpenSCAD meshes a procedural
    # surface in seconds, while tessellating the same shape as a NURBS solid takes tens of
    # minutes and yields a 200 MB STL; CadQuery in turn is the only one that writes STEP.
    # The .py is therefore evaluated on --export only, and only for the STEP.
    both = a.source is None and py.exists() and scad.exists()
    if both:
        build_scad(a.name, scad, a, paths, stl_export=False)
        if a.export or a.dxf:              # .py: STEP (--export) and exact DXF (--dxf)
            build_cq(a.name, py, a, paths, step_only=True)
    elif use_py:
        build_cq(a.name, py, a, paths)
    else:
        build_scad(a.name, scad, a, paths)

    if a.profile is not None:
        build_profile(a, paths)

    copy_previews(a.name)
    if LEGACY_USED:
        only_flags = all(w.startswith("the flag ") for w in LEGACY_USED)
        say("NOTE: old Finnish names in use: " + "; ".join(LEGACY_USED) + ". They still work. "
            + ("Use the new flag names." if only_flags else
               "Migrate the workspace with: python tools/migrate.py --apply --verify "
               "(see AGENTS.md, 'Migrating from the Finnish interface')."))
    say("done")
    # OCP/VTK teardown can crash the interpreter on Windows after all files are
    # written; leave hard so callers always see a clean exit code.
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
