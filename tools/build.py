#!/usr/bin/env python3
"""Cross-platform build for one model in mallit/<kategoria>/<nimi>/ (Windows + Linux).

    python tools/build.py <nimi> [--testi] [--export] [--osa OSA]

Models are grouped by category: mallit/<kategoria>/<nimi>/. <nimi> is unique across
categories and is looked up from all of them (kategoria/nimi also works). The category
also groups the exports: everything goes to export/<kategoria>/.

Model source is either
    <nimi>.scad   OpenSCAD  -> previews, STL
    .py with `verkko = trimesh.Trimesh`  (edited STL, lib/verkko.py) -> previews, STL
    <nimi>.py     CadQuery  -> previews, STL, STEP
If both exist they split the work: .scad renders the previews and meshes the STL, .py is
evaluated on --export only and writes the STEP. --lahde forces one source to do everything.

(default)  preview PNGs only         -> <malli>/preview/{iso,front,side,top}.png
                                        + copies in preview/<nimi>_*.png (top level, emptied
                                        on every build: always the latest previews only)
                                        + the 3D model in preview/ for a look in the slicer:
                                        <nimi>.step (CadQuery, varit as one assembly) or
                                        <nimi>.stl (mesh models; .scad models with --testi)
--testi    also a test STL           -> <malli>/work/<nimi>.stl        (not in git)
--export   also the FINAL file       -> export/<kategoria>/<nimi>.step  (CadQuery: STEP is the
                                        primary format, no STL/3MF is exported next to it)
                                        export/<kategoria>/<nimi>.stl   (OpenSCAD-only models)
--dxf      also a DXF drawing per part (laser/plate cutting, CAD) -> preview/<nimi>.dxf +
           <malli>/preview/dxf.png; with --export also export/<kategoria>/<nimi>.dxf.
           CadQuery: exact section (true arcs) at the model's `dxf_z` (default: mid-height),
           or the model's own `dxf = {"nimi": shape_or_2d, ...}` (then written without --dxf too).
           .scad / mesh models: section of the test STL (implies --testi).
--osa X    one part of a multi-part model: .scad gets -D osa="X", .py uses osat["X"];
           output files are named <nimi>_X.*
A multi-part model (`osat` with several parts, or a .scad built with --osa) exports into
its own project folder export/<kategoria>/<nimi>/<nimi>_<osa>.*; single-part models stay
directly in export/<kategoria>/.
--lahde T  force source type (py|scad) when both exist

A `varit` model may also define `sarja = {"tiedosto": varit | callable}` (+ `sarja_kansio`):
--export then also writes every variant to export/<kategoria>/<sarja_kansio>/, --testi renders them all
into preview/sarja.png.

A CadQuery model module defines `result` (one part) or `osat = {"kansi": ..., ...}`.
A multi-part CadQuery model may add `kokoonpano = {"nimi": (shape, "#rrggbb[aa]"), ...}`: the
plain {iso,front,side,top}.png then show that assembly, the parts keep their _<osa> previews.
The assembly is never exported.
A part may itself be multi-colour: `osat = {"kansi": {"pohja": (shape, "#hex"), "teksti": ...}}`
is written like a `varit` model, one STEP assembly <nimi>_kansi.step with a body per colour.
An OpenSCAD multi-part model uses an `osa = "kaikki";` variable (see CLAUDE.md).

OpenSCAD is looked up from $OPENSCAD, PATH, then the usual install locations.
On Linux without a display, `xvfb-run` is used automatically for PNG rendering.
"""
import argparse
import importlib.util
import os
import pathlib
import shutil
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
MALLIT = ROOT / "mallit"
PREVIEW = ROOT / "preview"          # top-level copies of the latest build's previews
EXPORT = ROOT / "export"            # set to export/<kategoria> in main()
RENDERED = []                       # preview PNGs written in this run
VIEWS = {"iso": "55,0,25", "front": "90,0,0", "side": "90,0,90", "top": "0,0,0"}
COMMON = ["--imgsize=1000,1000", "--colorscheme=Tomorrow", "--viewall", "--autocenter"]


def say(msg):
    print(msg, flush=True)


def die(msg):
    say(f"ERROR: {msg}")
    sys.exit(1)


# ---------- OpenSCAD ----------

def find_openscad():
    cands = [os.environ.get("OPENSCAD"), shutil.which("openscad"), shutil.which("openscad-nightly")]
    if os.name == "nt":
        cands += [r"C:\Program Files\OpenSCAD\openscad.exe",
                  r"C:\Program Files\OpenSCAD (Nightly)\openscad.exe"]
    else:
        cands += ["/usr/bin/openscad", "/usr/local/bin/openscad", "/snap/bin/openscad",
                  "/var/lib/flatpak/exports/bin/org.openscad.OpenSCAD"]
    for c in cands:
        if c and pathlib.Path(c).exists():
            return c
    die("OpenSCAD not found. Install it (apt install openscad / winget install OpenSCAD.OpenSCAD) "
        "or set OPENSCAD=<path to executable>.")


def openscad_cmd():
    cmd = [find_openscad()]
    headless = sys.platform.startswith("linux") and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    if headless and shutil.which("xvfb-run"):
        cmd = ["xvfb-run", "-a"] + cmd
    return cmd


def run_openscad(out, extra, scad, yritykset=3):
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [*openscad_cmd(), "-o", str(out), *extra, str(scad)]
    for yritys in range(1, yritykset + 1):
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
        if yritys < yritykset and "ERROR" not in text:
            say(f"  openscad exit {r.returncode}, retry {yritys}/{yritykset - 1}")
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
    say(f"export   {out}   {simple}")
    if simple and "yes" not in simple:
        say("  WARNING: mesh is not manifold (Simple: no)")


# ---------- OpenSCAD model ----------

def projektikansio(nimi):
    """Multi-part model: its exports go to export/<kategoria>/<nimi>/ instead of the category
    folder, so a project's parts stay together. Single-file models stay in the category."""
    global EXPORT
    if EXPORT.name != nimi:
        EXPORT = EXPORT / nimi


def build_scad(nimi, scad, a, paths, stl_export=True):
    if a.osa:
        projektikansio(nimi)
    extra = [f'-Dosa="{a.osa}"'] if a.osa else []
    render_previews(scad, paths["preview"], paths["suffix"], extra)
    if a.testi:
        stl = paths["work"] / f"{paths['fname']}.stl"
        export_scad(scad, stl, extra)
        shutil.copyfile(stl, PREVIEW / stl.name)        # 3D look in the slicer
    if a.export and stl_export:
        export_scad(scad, EXPORT / f"{paths['fname']}.stl", extra)
    if a.dxf and stl_export:
        dxf_stlsta(paths["work"] / f"{paths['fname']}.stl", a, paths)


# ---------- CadQuery model ----------

def load_model(path):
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
        tarkista_step(path, len(shape.Solids()))
    say(f"export   {path}")


def tarkista_step(path, odotetut):
    """Read the STEP back: every solid must survive as a closed solid.

    An in-memory shape can pass isValid() and still be written as open shells (e.g. raw
    offset2D curves), which slicers then show as broken geometry.
    """
    import cadquery as cq
    luettu = cq.importers.importStep(str(path)).val()
    saatiin = len(luettu.Solids())
    auki = sum(1 for sh in luettu.Shells() if not sh.Closed())
    if saatiin != odotetut or auki:
        die(f"STEP round-trip failed for {path}: {saatiin}/{odotetut} solids, {auki} open shells")


def build_cq(nimi, py, a, paths, vain_step=False):
    try:
        import cadquery as cq
    except ImportError:
        die("cadquery not installed in this Python. Run tools/setup.sh (Linux) or tools/setup.ps1 (Windows).")
    mod = load_model(py)
    if hasattr(mod, "verkko"):
        build_verkko(nimi, mod.verkko, a, paths)
        return
    if hasattr(mod, "varit"):
        build_cq_varit(nimi, mod.varit, a, paths, vain_step)
        if hasattr(mod, "sarja") and (a.export or a.testi):
            build_cq_sarja(mod, a, paths)
        return
    if hasattr(mod, "osat"):
        parts = dict(mod.osat)
        if len(parts) > 1:
            projektikansio(nimi)
        if a.osa:
            if a.osa not in parts:
                die(f"osa '{a.osa}' not in osat: {list(parts)}")
            parts = {a.osa: parts[a.osa]}
        elif hasattr(mod, "kokoonpano") and not vain_step:
            stls = render_varit(varit_osat(nimi, mod.kokoonpano), paths, "_kokoonpano")
            for p in stls.values():
                p.unlink()
    elif hasattr(mod, "result"):
        parts = {"": mod.result}
    else:
        die("CadQuery model must define `result` or `osat`")

    work = paths["work"]
    work.mkdir(parents=True, exist_ok=True)
    for osa, obj in parts.items():
        suffix = f"_{osa}" if osa else ""
        fname = f"{nimi}{suffix}"
        if isinstance(obj, dict):                   # multi-colour part, same as a varit model
            build_cq_varit(fname, obj, a, paths, vain_step, suffix)
            continue
        shape = obj.val() if isinstance(obj, cq.Workplane) else obj
        valid = shape.isValid()
        say(f"part     {fname}   Valid: {'yes' if valid else 'NO'}")

        if not vain_step:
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
            if not a.testi and not a.export:
                stl.unlink()

        if a.export:
            if not valid:
                die("Refusing to export an invalid shape")
            # STEP only: slicers (Bambu/Orca/Prusa) import it directly, an STL next to it
            # would just be the same geometry in a lossy format.
            cq_export(obj, EXPORT / f"{fname}.step")

    if hasattr(mod, "dxf"):
        for osa, obj in mod.dxf.items():
            if not a.osa or a.osa == osa:
                vie_dxf(obj, f"{nimi}_{osa}" if osa else nimi, a, paths, getattr(mod, "dxf_z", None))
    elif a.dxf:
        for osa, obj in parts.items():
            if isinstance(obj, dict):               # multi-colour part: section all bodies
                obj = cq.Compound.makeCompound([varit_osat(osa, {k: v})[k][1] for k, v in obj.items()])
            vie_dxf(obj, f"{nimi}_{osa}" if osa else nimi, a, paths, getattr(mod, "dxf_z", None))


def build_verkko(nimi, verkko, a, paths):
    """Mesh model (`verkko = trimesh.Trimesh`, see lib/verkko.py): an edited STL.

    The source is a mesh, so the export is an STL (there is no exact geometry for STEP).
    Previews come from work/<nimi>.stl like for CadQuery models.
    """
    import trimesh
    if not isinstance(verkko, trimesh.Trimesh):
        die("`verkko` must be a trimesh.Trimesh (use verkko.verkoksi())")
    valid = verkko.is_watertight and verkko.is_winding_consistent
    say(f"mesh     {nimi}   {len(verkko.faces)} tris, {verkko.volume:.0f} mm3   "
        f"Simple: {'yes' if valid else 'no'}")
    work = paths["work"]
    work.mkdir(parents=True, exist_ok=True)
    stl = work / f"{paths['fname']}.stl"
    verkko.export(str(stl))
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
        dxf_stlsta(stl, a, paths)
    if not a.testi and not a.export:
        stl.unlink()


# ---------- DXF ----------

def vie_dxf(obj, fname, a, paths, z=None):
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
        poikki = cq.Workplane("XY").add(shape).section(zz).val().translate((0, 0, -zz))
    else:
        poikki = shape
    kohteet = [paths["work"] / f"{fname}.dxf", PREVIEW / f"{fname}.dxf"]
    if a.export:
        kohteet.append(EXPORT / f"{fname}.dxf")
    for k in kohteet:
        k.parent.mkdir(parents=True, exist_ok=True)
        cq.exporters.export(cq.Workplane("XY").add(poikki), str(k))
        say(f"export   {k}")
    render_dxf(kohteet[0], paths, fname)


def dxf_stlsta(stl, a, paths, z=None):
    """DXF of a mesh model: OpenSCAD section of the test STL at z (default: mid-height)."""
    zz = sum(stl_z(stl)) / 2 if z is None else z
    tmp = stl.parent / "_dxf.scad"
    tmp.write_text(f'projection(cut=true) translate([0,0,{-zz:.4f}]) import("{stl.name}");\n',
                   encoding="utf-8")
    kohteet = [stl.with_suffix(".dxf"), PREVIEW / f"{stl.stem}.dxf"]
    if a.export:
        kohteet.append(EXPORT / f"{stl.stem}.dxf")
    try:
        for k in kohteet:
            run_openscad(k, [], tmp)
            say(f"export   {k}")
    finally:
        tmp.unlink(missing_ok=True)
    render_dxf(kohteet[0], paths, stl.stem)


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
    """Top-view PNG of a DXF (what a laser would cut) -> <malli>/preview/dxf[_osa].png."""
    tmp = dxf.parent / "_dxf_kuva.scad"
    tmp.write_text(f'linear_extrude(1) import("{dxf.name}");\n', encoding="utf-8")
    png = paths["preview"] / f"dxf{fname[len(paths['fname']) - len(paths['suffix']):]}.png"
    try:
        run_openscad(png, ["--imgsize=1000,1000", "--colorscheme=Tomorrow", "--viewall",
                           "--autocenter", "--camera=0,0,0,0,0,0,140"], tmp)
    finally:
        tmp.unlink(missing_ok=True)
    RENDERED.append(png)
    say(f"preview  {png}")


def build_cq_varit(nimi, varit, a, paths, vain_step=False, suffix=""):
    """Multi-colour print: one object, one body per filament.

    `varit = {"runko": (shape, "#2e7d32"), "teksti": shape, ...}` (colour optional).
    STEP -> export/<nimi>.step as an assembly, one named + coloured solid per entry
    (the slicer loads it as one object with a part per colour). No STL is exported.
    `suffix` names the previews of one multi-colour part of a multi-part model (_<osa>).
    """
    osat = varit_osat(nimi, varit)
    if not vain_step:
        stls = render_varit(osat, paths, nimi, suffix)
        if not a.testi and not a.export:
            for p in stls.values():
                p.unlink()
        if all(o[3] for o in osat.values()):
            vie_varit(nimi, osat, PREVIEW)                # 3D look in the slicer, one assembly

    if a.export:
        vie_varit(nimi, osat, EXPORT)


def render_varit(osat, paths, stem, suffix=""):
    """Coloured previews of varit_osat() bodies; returns the work/<stem>_<vari>.stl meshes."""
    work = paths["work"]
    work.mkdir(parents=True, exist_ok=True)
    stls = {}
    for vari, (obj, _, hexa, _) in osat.items():
        stls[vari] = work / f"{stem}_{vari}.stl"
        cq_export(obj, stls[vari])
    tmp = work / "_import_varit.scad"
    tmp.write_text("".join(f'color("{osat[v][2]}") import("{p.name}");\n'
                           for v, p in stls.items()), encoding="utf-8")
    try:
        render_previews(tmp, paths["preview"], suffix)
    finally:
        tmp.unlink(missing_ok=True)
    return stls


def varit_osat(nimi, varit):
    """varit-dict -> {vari: (obj, shape, hexa, valid)}, prints validity per body."""
    import cadquery as cq
    oletus = ["#2e7d32", "#f5f5f5", "#1565c0", "#c62828"]
    osat = {}
    for i, (vari, v) in enumerate(varit.items()):
        obj, hexa = v if isinstance(v, tuple) else (v, oletus[i % len(oletus)])
        shape = obj.val() if isinstance(obj, cq.Workplane) else obj
        valid = shape.isValid()
        say(f"body     {nimi}_{vari}   Valid: {'yes' if valid else 'NO'}   V={shape.Volume():.1f} mm3")
        osat[vari] = (obj, shape, hexa, valid)
    return osat


def vie_varit(nimi, osat, kohde):
    """One STEP assembly <kohde>/<nimi>.step, one named + coloured body per colour."""
    import cadquery as cq
    if not all(o[3] for o in osat.values()):
        die("Refusing to export an invalid shape")
    assy = cq.Assembly(name=nimi)
    for vari, (_, shape, hexa, _) in osat.items():
        rgb = [int(hexa.lstrip("#")[k:k + 2], 16) / 255 for k in (0, 2, 4)]
        assy.add(shape, name=vari, color=cq.Color(*rgb, 1.0))
    step = kohde / f"{nimi}.step"
    step.parent.mkdir(parents=True, exist_ok=True)
    assy.export(str(step), exportType="STEP")
    tarkista_step(step, sum(len(o[1].Solids()) for o in osat.values()))
    say(f"export   {step}   ({len(osat)} bodies, round-trip ok)")


def build_cq_sarja(mod, a, paths):
    """Series of variants: `sarja = {"tiedosto": varit_dict | callable -> varit_dict}`.

    --export writes each into export/<kategoria>/<sarja_kansio>/ (default: model name).
    --testi  renders all of them side by side into preview/sarja.png (top view).
    """
    kansio = getattr(mod, "sarja_kansio", paths["fname"])
    work = paths["work"] / "sarja"
    work.mkdir(parents=True, exist_ok=True)
    rivit, x, y, korkein = [], 0.0, 0.0, 0.0
    per_rivi = 7                     # previews: this many variants per row
    for n, (tiedosto, v) in enumerate(mod.sarja.items()):
        osat = varit_osat(tiedosto, v() if callable(v) else v)
        if a.export:
            vie_varit(tiedosto, osat, EXPORT / kansio)
        if a.testi:
            bb = next(iter(osat.values()))[1].BoundingBox()
            if n and n % per_rivi == 0:
                x, y, korkein = 0.0, y - korkein - 10, 0.0
            korkein = max(korkein, bb.ylen)
            x += -bb.xmin if x else 0
            for vari, (obj, _, hexa, _) in osat.items():
                stl = work / f"{tiedosto}_{vari}.stl"
                cq_export(obj, stl)
                rivit.append(f'translate([{x:.2f},{y:.2f},0]) color("{hexa}") import("{stl.name}");\n')
            x += bb.xmax + 5
    if a.testi and rivit:
        tmp = work / "_sarja.scad"
        tmp.write_text("".join(rivit), encoding="utf-8")
        png = paths["preview"] / "sarja.png"
        try:
            run_openscad(png, ["--imgsize=2400,1400", "--colorscheme=Tomorrow", "--viewall",
                               "--autocenter", "--camera=0,0,0,0,0,0,140"], tmp)
        finally:
            tmp.unlink(missing_ok=True)
        RENDERED.append(png)
        say(f"preview  {png}")


# ---------- Bambu Studio print profile ----------

def build_profiili(a, paths):
    """work/<fname>.stl + template project -> sliced export/<fname>.3mf (see profiili.py)."""
    sys.path.insert(0, str(ROOT / "tools"))
    import profiili
    pohjat = {p.name[:-len("_pohja.3mf")]: p for p in (ROOT / "lib" / "profiilit").glob("*_pohja.3mf")}
    if a.profiili:
        if a.profiili not in pohjat:
            die(f"no template lib/profiilit/{a.profiili}_pohja.3mf (have: {list(pohjat)})")
        pohja = pohjat[a.profiili]
    else:
        sopivat = sorted((k for k in pohjat if a.nimi.startswith(k)), key=len)
        if not sopivat:
            die(f"no template matches '{a.nimi}'; give one: --profiili <{'|'.join(pohjat)}>")
        pohja = pohjat[sopivat[-1]]
    stl = paths["work"] / f"{paths['fname']}.stl"
    if not stl.exists():
        die(f"no mesh for the profile: {stl} (multi-colour models are not supported yet)")
    kohde = EXPORT / f"{paths['fname']}.3mf"
    try:
        yhteenveto = profiili.tee_profiili(pohja, stl, paths["fname"], kohde,
                                           paths["work"] / "profiili")
    except Exception as e:
        die(f"profile failed: {e}")
    say(f"profile  {kohde}   ({pohja.name}: {yhteenveto})")


# ---------- model lookup + top-level previews ----------

def find_model(nimi):
    """mallit/<kategoria>/<nimi>/ for a bare name (unique across categories), or kategoria/nimi."""
    nimi = nimi.replace("\\", "/").strip("/")
    if "/" in nimi:
        d = MALLIT / nimi
        if not d.is_dir():
            die(f"Model folder not found: {d}")
        return d
    osumat = [d for d in MALLIT.glob(f"*/{nimi}") if d.is_dir()]
    if not osumat:
        kategoriat = ", ".join(sorted(k.name for k in MALLIT.iterdir() if k.is_dir()))
        die(f"Model '{nimi}' not found in mallit/<kategoria>/ (categories: {kategoriat})")
    if len(osumat) > 1:
        die(f"Model name '{nimi}' is ambiguous: {[str(d.relative_to(ROOT)) for d in osumat]}")
    return osumat[0]


def tyhjenna_preview():
    """Empty the top-level preview/ at the start of a run (keeps .gitkeep).

    The build writes the 3D model straight into it, the PNG copies follow at the end.
    """
    PREVIEW.mkdir(exist_ok=True)
    for f in PREVIEW.iterdir():
        if f.is_file() and f.name != ".gitkeep":
            f.unlink()


def kopioi_previewt(nimi):
    """Copy this run's PNGs into the top-level preview/ as <nimi>_<kuva>.png."""
    for png in RENDERED:
        if png.exists():
            shutil.copyfile(png, PREVIEW / f"{nimi}_{png.name}")
    if RENDERED:
        say(f"preview/ {len(RENDERED)} kuvaa -> {PREVIEW}")


# ---------- main ----------

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("nimi")
    ap.add_argument("--testi", action="store_true")
    ap.add_argument("--export", action="store_true")
    ap.add_argument("--osa", default=None)
    ap.add_argument("--dxf", action="store_true",
                    help="also a DXF section/drawing per part (see the module docstring)")
    ap.add_argument("--lahde", choices=["py", "scad"], default=None,
                    help="force the source type when both .py and .scad exist (default: py)")
    ap.add_argument("--profiili", nargs="?", const="", default=None, metavar="POHJA",
                    help="also a Bambu Studio print profile export/<nimi>.3mf from template "
                         "lib/profiilit/<POHJA>_pohja.3mf (default: longest prefix of <nimi>)")
    a = ap.parse_args()
    if a.profiili is not None:
        a.testi = True                    # the profile is built from the work/ STL


    global EXPORT
    model_dir = find_model(a.nimi)
    a.nimi = model_dir.name
    EXPORT = ROOT / "export" / model_dir.parent.name
    py, scad = model_dir / f"{a.nimi}.py", model_dir / f"{a.nimi}.scad"
    if not py.exists() and not scad.exists():
        die(f"Model not found: {py} / {scad}")

    suffix = f"_{a.osa}" if a.osa else ""
    paths = {"preview": model_dir / "preview", "work": model_dir / "work",
             "suffix": suffix, "fname": f"{a.nimi}{suffix}"}
    paths["preview"].mkdir(parents=True, exist_ok=True)
    tyhjenna_preview()

    use_py = py.exists() if a.lahde is None else a.lahde == "py"
    if use_py and not py.exists():
        die(f"no .py source: {py}")
    if not use_py and not scad.exists():
        die(f"no .scad source: {scad}")
    if a.dxf and not use_py:
        a.testi = True                    # .scad DXF is a section of the test STL
    # Both sources present: each does what it is good at. OpenSCAD meshes a procedural
    # surface in seconds, while tessellating the same shape as a NURBS solid takes tens of
    # minutes and yields a 200 MB STL; CadQuery in turn is the only one that writes STEP.
    # The .py is therefore evaluated on --export only, and only for the STEP.
    molemmat = a.lahde is None and py.exists() and scad.exists()
    if molemmat:
        build_scad(a.nimi, scad, a, paths, stl_export=False)
        if a.export or a.dxf:              # .py: STEP (--export) and exact DXF (--dxf)
            build_cq(a.nimi, py, a, paths, vain_step=True)
    elif use_py:
        build_cq(a.nimi, py, a, paths)
    else:
        build_scad(a.nimi, scad, a, paths)

    if a.profiili is not None:
        build_profiili(a, paths)

    kopioi_previewt(a.nimi)
    say("done")
    # OCP/VTK teardown can crash the interpreter on Windows after all files are
    # written; leave hard so callers always see a clean exit code.
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
