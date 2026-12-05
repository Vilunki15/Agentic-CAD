#!/usr/bin/env python3
"""Migrate a workspace from the old Finnish interface names to the English ones.

    python tools/migrate.py                    # dry run: list what would change
    python tools/migrate.py --diff             # dry run with a unified diff of every file
    python tools/migrate.py --apply            # make the changes (needs a clean git tree)
    python tools/migrate.py --apply --verify   # ... and prove that no model's geometry changed

What changes (only the workspace interface - your model, category, part and file names and
your own variables stay as they are):

- folders: mallit/ -> models/ (mallit/esimerkit/ -> models/examples/),
           lib/profiilit/<x>_pohja.3mf -> lib/profiles/<x>_template.3mf
- .py models: the model variables osat, varit, kokoonpano, sarja, sarja_kansio, verkko ->
  parts, colors, assembly, series, series_folder, mesh; the library modules fontit,
  orgaaninen, ruukku, verkko -> fonts, organic, revolve, meshtools with their function,
  keyword argument and method names
- .scad models: include <.../lib/yleiset.scad> / ruukku.scad -> common.scad / revolve.scad
  with their module, function and named argument names; the part selector `osa` -> `part`

Renames are done on code tokens only (never inside strings or comments, except Python
f-string expressions). A rename whose new name is already used in the file is skipped and
reported, so nothing gets shadowed; the old names keep working through the compatibility
layer, so a skipped rename never breaks a model.

--verify measures every model before and after (CadQuery: volume, bounding box, validity of
every exported shape; OpenSCAD: STL volume and bounds) and fails if anything differs. The old
names keep working, so --verify compares the same geometry built through both interfaces.

The tool never commits. After --apply, review with `git status` / `git diff -M` and commit,
e.g. `git add -A && git commit -m "workspace: migrate to the English interface"`.
Files that still mention old names (CLAUDE.md, notes, scripts) are listed at the end: those
are for you (or your agent) to update by hand.
"""
import argparse
import concurrent.futures as cf
import difflib
import io
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import tokenize

ROOT = pathlib.Path(__file__).resolve().parent.parent

# ---------- name tables ----------

MODEL_VARS = {"osat": "parts", "varit": "colors", "kokoonpano": "assembly", "sarja": "series",
              "sarja_kansio": "series_folder", "verkko": "mesh"}

PY_MODULES = {"fontit": "fonts", "orgaaninen": "organic", "ruukku": "revolve", "verkko": "meshtools"}
PY_NAMES = {
    "fontit": {"lihava_fontti": "bold_font", "bookman": "bookman"},
    "orgaaninen": {"Aariviiva": "Outline", "aukotettu_levy": "perforated_plate",
                   "etaisyys_janaan": "dist_to_segment", "etaisyys_suorakaiteeseen": "dist_to_rect",
                   "smin": "smin", "lloyd": "lloyd", "aukkokentta": "hole_field", "isokayrat": "contours",
                   "pinta_ala": "polygon_area", "splinilanka": "spline_wire"},
    "ruukku": {"pyoristys": "scad_round", "sekoita": "mix", "pyorahdyspinta": "revolved_surface",
               "cosd": "cosd", "sind": "sind", "haivytys": "fade", "pehmea": "smoothstep", "murto": "fract",
               "kolmioaalto": "triangle_wave", "v_harja": "v_ridge", "ristikko": "lattice",
               "pyorahdyspinta_nurbs": "revolved_surface_nurbs", "pyorahdyskappale": "revolved_solid"},
    "verkko": {"manifoldiksi": "to_manifold", "lue_stl": "load_stl", "verkoksi": "to_trimesh",
               "laatikko": "box", "pyoristetty_laatikko": "rounded_box", "sylinteri": "cylinder",
               "nurkkaan": "to_corner"},
}
PY_KWARGS = {   # by new function name
    "bookman": {"kursiivi": "italic"},
    "Outline": {"karjet": "vertices"},
    "perforated_plate": {"aariviiva": "outline", "paksuus": "thickness", "raja": "limit", "ripa": "rib",
                         "solut": "cells", "pyoristys": "rounding", "tiheys": "density", "siemen": "seed",
                         "umpisolut": "solid_cells", "ruutu": "grid", "pienin_aukko": "min_hole",
                         "venytys": "stretch", "keskukset": "centers"},
    "lloyd": {"tiheys": "density", "siemen": "seed", "kierrokset": "rounds", "kiinteat": "fixed"},
    "hole_field": {"keskukset": "centers", "ripa": "rib", "raja": "limit", "pyoristys": "rounding",
                   "umpi": "solid"},
    "spline_wire": {"askel": "step"},
    "revolved_surface": {"kierto": "twist", "siisti": "clean"},
    "fade": {"ala": "bottom", "yla": "top"},
    "v_ridge": {"leveys": "width"},
    "lattice": {"jako_z": "pitch_z", "leveys": "width", "ura": "groove"},
    "revolved_solid": {"profiili": "profile"},
    "load_stl": {"polku": "path"},
    "box": {"koko": "size", "nurkka": "corner"},
    "rounded_box": {"koko": "size", "nurkka": "corner", "akseli": "axis"},
    "cylinder": {"keski": "base", "akseli": "axis"},
    "to_corner": {"nurkka": "corner"},
}
PY_METHODS = {"lanka": "wire", "pisteet": "points", "etaisyys": "distance", "sisalla": "inside"}
PY_METHOD_KWARGS = {"points": {"askel": "step"}}

SCAD_LIBS = {"yleiset.scad": "common.scad", "ruukku.scad": "revolve.scad"}
SCAD_NAMES = {
    "yleiset.scad": {"kierre_pora": "tap_drill", "pultti_lapireika": "bolt_clearance_hole",
                     "mutteri_s": "nut_af", "mutteri_m": "nut_height", "ruuvireika": "screw_hole",
                     "mutteriupotus": "nut_pocket", "pyoristetty_nelio": "rounded_square",
                     "pyoristetty_levy": "rounded_plate", "pyoristetty_kuutio": "rounded_cube",
                     "viistetty_sylinteri": "chamfered_cylinder", "putki": "tube", "letkuhelma": "hose_barb",
                     "ympyralle": "on_circle", "peilaa_ja_pida": "mirror_copy"},
    "ruukku.scad": {"pyorahdyspinta": "revolved_surface", "haivytys": "fade", "pehmea": "smoothstep",
                    "monikulmio_r": "polygon_r", "superellipsi_r": "superellipse_r", "lehti_r": "leaf_r",
                    "sekoita": "mix", "murto": "fract", "kolmioaalto": "triangle_wave", "v_harja": "v_ridge",
                    "ristikko": "lattice"},
}
SCAD_KWARGS = {
    "screw_hole": {"syvyys": "depth", "lapi": "through"},
    "nut_pocket": {"syvyys": "depth", "valys": "clearance"},
    "rounded_square": {"koko": "size"}, "rounded_plate": {"koko": "size"}, "rounded_cube": {"koko": "size"},
    "chamfered_cylinder": {"viiste": "chamfer", "ala": "bottom", "yla": "top"},
    "tube": {"ulko_d": "outer_d", "seinama": "wall"},
    "hose_barb": {"ulko_r": "outer_r", "korkeus": "height", "sade": "radius"},
    "revolved_surface": {"kierto": "twist"},
    "fade": {"ala": "bottom", "yla": "top"},
    "polygon_r": {"r_karki": "r_vertex"},
    "v_ridge": {"leveys": "width"},
    "lattice": {"jako_z": "pitch_z", "leveys": "width", "ura": "groove"},
}

# old names worth reporting in other text files
OLD_TEXT = re.compile(r"\bmallit/|lib/profiilit|_pohja\.3mf|lib/(yleiset|ruukku)\.scad|"
                      r"lib/(fontit|orgaaninen|ruukku|verkko)\.py|^\s*(from|import)\s+(fontit|orgaaninen|verkko)\b|"
                      r"--testi\b|--osa\b|--lahde\b|--profiili\b|"
                      r"-Testi\b|-Osa\b|-Lahde\b|-Profiili\b|-Pohja\b|julkaise\.py|maalaus3mf\.py|"
                      r"profiili\.py|julkinen\.txt|julkaisu_esto\.txt", re.M)
# unambiguous library paths, also rewritten in the comments of migrated sources
LIB_PATH_NEW = {f"lib/{o}.py": f"lib/{n}.py" for o, n in PY_MODULES.items()}
LIB_PATH_NEW.update({f"lib/{o}": f"lib/{n}" for o, n in SCAD_LIBS.items()})
LIB_PATH_TEXT = re.compile("|".join(re.escape(k) + r"(?!\w)" for k in LIB_PATH_NEW))
# upstream documents that explain the migration and so mention the old names on purpose
UPSTREAM_DOCS = {"AGENTS.md", "README.md"}


# ---------- Python ----------

def _offsets(src):
    """Character offset of the start of every line (tokenize counts lines by newline only)."""
    return [0] + [m.end() for m in re.finditer(r"\n", src)] + [len(src)]


def migrate_py(src):
    """-> (new source, notes). Token based: strings and comments are never touched (except
    expressions inside f-strings)."""
    toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
    starts = _offsets(src)

    def off(pos):
        return starts[pos[0] - 1] + pos[1]

    notes, edits = [], []
    names_in_file = {t.string for t in toks if t.type == tokenize.NAME}
    sig = [i for i, t in enumerate(toks) if t.type not in (tokenize.NL, tokenize.COMMENT, tokenize.INDENT,
                                                           tokenize.DEDENT, tokenize.NEWLINE)]
    prev = {sig[k]: (sig[k - 1] if k else None) for k in range(len(sig))}
    nxt = {sig[k]: (sig[k + 1] if k + 1 < len(sig) else None) for k in range(len(sig))}

    def s(i):
        return toks[i].string if i is not None else None

    bare = {}            # old bare name -> new (functions imported from the old lib modules)
    call_kw = {}         # local callable name -> new lib function name (for keyword arguments)
    module_alias = {}    # local module name -> old module (import ruukku / import ruukku as r)
    module_rename = {}   # local module name -> new module name (import ruukku, no alias)
    import_toks = set()  # token indices inside import statements (handled here, skipped below)
    uses_outline = False
    # 1. imports from the old library modules
    for i, t in enumerate(toks):
        if t.type != tokenize.NAME or t.string not in ("from", "import") or t.start[1] != _indent(src, starts, t):
            continue
        k = i
        while toks[k].type not in (tokenize.NEWLINE, tokenize.ENDMARKER) and toks[k].string != ";":
            import_toks.add(k)
            k += 1
        stmt = [m for m in range(i, k) if toks[m].type not in (tokenize.NL, tokenize.COMMENT)]
        words = [toks[m].string for m in stmt]
        if t.string == "from" and len(words) > 1 and words[1] in PY_MODULES and "*" in words:
            old_mod = words[1]
            star = {o: n for o, n in PY_NAMES[old_mod].items() if o in names_in_file}
            clash = [o for o, n in star.items() if n != o and n in names_in_file]
            if clash:
                notes.append(f"kept `from {old_mod} import *` (`{clash[0]}` -> `{star[clash[0]]}` would clash "
                             f"with a name used in the file; the old module keeps working)")
                continue
            edits.append((off(toks[stmt[1]].start), off(toks[stmt[1]].end), PY_MODULES[old_mod]))
            for o, n in star.items():
                bare[o] = n
                call_kw[o] = n
                call_kw[n] = n
            uses_outline |= "Aariviiva" in star
        elif t.string == "from" and len(words) > 1 and words[1] in PY_MODULES:
            old_mod = words[1]
            edits.append((off(toks[stmt[1]].start), off(toks[stmt[1]].end), PY_MODULES[old_mod]))
            names = stmt[words.index("import") + 1:]
            for n, m in enumerate(names):
                tk = toks[m]
                if tk.type != tokenize.NAME or tk.string == "as" or (n and toks[names[n - 1]].string == "as"):
                    continue
                name = tk.string
                if name not in PY_NAMES[old_mod]:
                    continue
                new = PY_NAMES[old_mod][name]
                alias = toks[names[n + 2]].string if n + 2 < len(names) and toks[names[n + 1]].string == "as" else None
                if name == "Aariviiva":
                    uses_outline = True
                if alias:                           # from x import a as b: only the source name
                    edits.append((off(tk.start), off(tk.end), new))
                    call_kw[alias] = new
                elif new != name and new in names_in_file:
                    edits.append((off(tk.start), off(tk.end), f"{new} as {name}"))
                    call_kw[name] = new
                    notes.append(f"kept the local name {name} (`{new}` is already used in the file)")
                else:
                    edits.append((off(tk.start), off(tk.end), new))
                    bare[name] = new
                    call_kw[new] = new
                    call_kw[name] = new
        elif t.string == "import":
            for n, m in enumerate(stmt[1:], 1):
                tk = toks[m]
                if tk.type == tokenize.NAME and tk.string in PY_MODULES and words[n - 1] in ("import", ","):
                    new_mod = PY_MODULES[tk.string]
                    has_alias = n + 2 < len(words) and words[n + 1] == "as"
                    alias = words[n + 2] if has_alias else tk.string
                    module_alias[alias] = tk.string
                    if has_alias:
                        edits.append((off(tk.start), off(tk.end), new_mod))
                    elif new_mod in names_in_file:          # keep the local module name
                        edits.append((off(tk.start), off(tk.end), f"{new_mod} as {tk.string}"))
                    else:                                   # import ruukku -> import revolve, ruukku.x -> revolve.x
                        edits.append((off(tk.start), off(tk.end), new_mod))
                        module_rename[tk.string] = new_mod
    if any(m == "orgaaninen" for m in module_alias.values()):
        uses_outline = True

    # 2. model variables (whole-file rename of the identifier, skipped on a collision)
    model_vars = {}
    for old, new in MODEL_VARS.items():
        if old not in names_in_file or (old in module_alias and old not in module_rename):
            continue
        if new in names_in_file:
            notes.append(f"NOT renamed `{old}` -> `{new}`: `{new}` is already used in the file "
                         f"(rename that first; `{old}` keeps working)")
            continue
        model_vars[old] = new

    # 3. walk the tokens
    calls = []           # stack of (paren depth at open, kwarg map or None)
    depth = 0
    for i, t in enumerate(toks):
        if t.type == tokenize.OP:
            if t.string in "([{":
                depth += 1
                # call of a renamed function?
                fn = prev.get(i)
                kw = None
                if t.string == "(" and fn is not None and toks[fn].type == tokenize.NAME:
                    name = toks[fn].string
                    before = s(prev[fn])
                    if before == ".":
                        owner = s(prev[prev[fn]])
                        if owner in module_alias:
                            new = PY_NAMES[module_alias[owner]].get(name, name)
                            kw = PY_KWARGS.get(new)
                        elif uses_outline and name in PY_METHODS:
                            kw = PY_METHOD_KWARGS.get(PY_METHODS[name])
                    elif name in call_kw:
                        kw = PY_KWARGS.get(call_kw[name])
                calls.append((depth, kw))
            elif t.string in ")]}":
                if calls and calls[-1][0] == depth:
                    calls.pop()
                depth -= 1
            continue
        if t.type == tokenize.STRING and sys.version_info < (3, 12) and re.match(r"(?i)[rb]*f", t.string):
            new_s = _fstring_rename(t.string, {**bare, **model_vars})
            if new_s != t.string:
                edits.append((off(t.start), off(t.end), new_s))
            continue
        if t.type != tokenize.NAME or i in import_toks:
            continue
        name = t.string
        before = s(prev.get(i))
        after = s(nxt.get(i))
        # keyword argument (of a renamed call: mapped; of any other call: left alone)
        if calls and calls[-1][0] == depth and after == "=" and before in ("(", ","):
            new = (calls[-1][1] or {}).get(name)
            if new:
                edits.append((off(t.start), off(t.end), new))
            continue
        if name in module_rename and after == "." and before != ".":
            edits.append((off(t.start), off(t.end), module_rename[name]))
            continue
        if before == ".":
            owner = s(prev[prev[i]])
            if owner in module_alias:
                new = PY_NAMES[module_alias[owner]].get(name)
                if new and new != name:
                    edits.append((off(t.start), off(t.end), new))
            elif uses_outline and name in PY_METHODS:
                edits.append((off(t.start), off(t.end), PY_METHODS[name]))
            continue
        if name in bare and bare[name] != name:
            edits.append((off(t.start), off(t.end), bare[name]))
        elif name in model_vars:
            edits.append((off(t.start), off(t.end), model_vars[name]))
    return _apply(src, edits), notes


def _indent(src, starts, t):
    line = src[starts[t.start[0] - 1]:starts[t.start[0]]]
    return len(line) - len(line.lstrip())


def _fstring_rename(text, renames):
    """Rename identifiers inside the {...} fields of an f-string token (Python < 3.12)."""
    def field(m):
        return re.sub(r"\b[A-Za-z_]\w*\b", lambda n: renames.get(n.group(0), n.group(0)), m.group(0))
    return re.sub(r"(?<!\{)\{[^{}]*\}", field, text)


def _apply(src, edits):
    out, last = [], len(src)
    for a, b, new in sorted(set(edits), reverse=True):
        if b > last:
            continue
        out.append(src[b:last])
        out.append(new)
        last = a
    out.append(src[:last])
    return "".join(reversed(out))


# ---------- OpenSCAD ----------

_SCAD_TOKEN = re.compile(r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|<[^<>\n]*\.scad>|[A-Za-z_$][\w$]*|'
                         r'==|!=|<=|>=|\S', re.S)


def migrate_scad(src):
    """-> (new source, notes)."""
    notes, edits = [], []
    toks = [(m.group(0), m.start(), m.end()) for m in _SCAD_TOKEN.finditer(src)]
    code = [t for t in toks if not t[0].startswith(("//", "/*"))]
    libs = []
    for text, a, b in code:
        if text.startswith("<") and text.endswith(".scad>"):
            for old, new in SCAD_LIBS.items():
                if text.endswith("/" + old + ">") or text == f"<{old}>":
                    edits.append((a, b, text[:-len(old) - 1] + new + ">"))
                    libs.append(old)
    idents = {t[0] for t in code if re.match(r"[A-Za-z_$]", t[0])}
    defined = {code[k + 1][0] for k in range(len(code) - 1) if code[k][0] in ("module", "function")}
    renames = {}
    for lib in libs:
        for old, new in SCAD_NAMES[lib].items():
            if old not in idents:
                continue
            if old in defined:
                notes.append(f"NOT renamed `{old}`: the file defines its own `{old}`")
            elif new in idents:
                notes.append(f"NOT renamed `{old}` -> `{new}`: `{new}` is already used in the file")
            else:
                renames[old] = new
    blank = list(src)
    for text, a, b in toks:
        if text.startswith(("//", "/*", '"')):
            blank[a:b] = [c if c == "\n" else " " for c in src[a:b]]
    if re.search(r"(?m)^[ \t]*osa[ \t]*=", "".join(blank)):
        if "part" in idents:
            notes.append("NOT renamed the part variable `osa` -> `part`: `part` is already used")
        else:
            renames["osa"] = "part"
    stack = []           # (depth, kwarg map or None)
    depth = 0
    for k, (text, a, b) in enumerate(code):
        if text in "([{" and len(text) == 1:
            depth += 1
            kw = None
            if text == "(" and k:
                fn = code[k - 1][0]
                kw = SCAD_KWARGS.get(renames[fn]) if fn in renames else None
            stack.append((depth, kw))
            continue
        if text in ")]}" and len(text) == 1:
            if stack and stack[-1][0] == depth:
                stack.pop()
            depth -= 1
            continue
        if not re.match(r"[A-Za-z_$]", text):
            continue
        after = code[k + 1][0] if k + 1 < len(code) else ""
        before = code[k - 1][0] if k else ""
        if stack and stack[-1][0] == depth and stack[-1][1] and after == "=" and before in ("(", ","):
            new = stack[-1][1].get(text)
            if new:
                edits.append((a, b, new))
            continue
        if text in renames:
            edits.append((a, b, renames[text]))
    return _apply(src, edits), notes


# ---------- folders ----------

def git(*args, check=True):
    r = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    if check and r.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed:\n{r.stdout}{r.stderr}")
    return r


def is_git():
    return (ROOT / ".git").exists() and git("rev-parse", "--is-inside-work-tree", check=False).returncode == 0


def tracked(path):
    if not is_git():
        return True
    return bool(git("ls-files", "--", str(path.relative_to(ROOT)).replace("\\", "/"), check=False).stdout.strip())


def plan_moves():
    """[(src, dst, note)] for the folder and template renames."""
    moves, notes = [], []
    old, new = ROOT / "mallit", ROOT / "models"
    if old.is_dir():
        for cat in sorted(p for p in old.iterdir()):
            dst_cat = new / ("examples" if cat.name == "esimerkit" else cat.name)
            if not cat.is_dir():
                moves.append((cat, new / cat.name))
                continue
            for item in sorted(cat.iterdir()):
                dst = dst_cat / item.name
                if item.is_dir() and not tracked(item) and not any(item.glob(f"{item.name}.*")):
                    notes.append(f"left {item.relative_to(ROOT)}: only untracked build leftovers "
                                 f"(work/, preview/), safe to delete")
                    continue
                if dst.exists():
                    notes.append(f"CONFLICT: {dst.relative_to(ROOT)} already exists, "
                                 f"{item.relative_to(ROOT)} not moved")
                    continue
                moves.append((item, dst))
    # build outputs whose file name changed: preview/sarja.png is now preview/series.png.
    # (current folder, folder after the moves) for every model, moved or already in models/
    folders = [(src, dst) for src, dst in moves if src.is_dir()]
    folders += [(d, d) for d in sorted(new.glob("*/*")) if d.is_dir()] if new.is_dir() else []
    for now, later in folders:
        if (now / "preview" / "sarja.png").exists() and not (now / "preview" / "series.png").exists():
            moves.append((later / "preview" / "sarja.png", later / "preview" / "series.png"))
    po, pn = ROOT / "lib" / "profiilit", ROOT / "lib" / "profiles"
    if po.is_dir():
        for f in sorted(po.iterdir()):
            name = f.name[:-len("_pohja.3mf")] + "_template.3mf" if f.name.endswith("_pohja.3mf") else f.name
            dst = pn / name
            if dst.exists():
                notes.append(f"CONFLICT: {dst.relative_to(ROOT)} already exists, {f.relative_to(ROOT)} not moved")
                continue
            moves.append((f, dst))
    return moves, notes


def do_moves(moves):
    for src, dst in moves:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dst))
    for top in (ROOT / "mallit", ROOT / "lib" / "profiilit"):
        if top.is_dir():
            for d in sorted((p for p in top.rglob("*") if p.is_dir()), key=lambda p: -len(p.parts)):
                if not any(d.iterdir()):
                    d.rmdir()
            if not any(top.iterdir()):
                top.rmdir()


# ---------- verify ----------

_WORKER = r'''
import importlib.util, json, os, pathlib, sys
root, py = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
sys.path.insert(0, str(py.parent)); sys.path.insert(0, str(root / "lib"))
os.chdir(py.parent)
spec = importlib.util.spec_from_file_location(py.stem, py)
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
import cadquery as cq
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
out = {}
def meas(key, obj):
    if isinstance(obj, tuple):
        out[key + "#colour"] = obj[1]; obj = obj[0]
    if isinstance(obj, dict):
        for k, v in obj.items(): meas(f"{key}/{k}", v)
        return
    if callable(obj) and not isinstance(obj, (cq.Workplane, cq.Shape, cq.Sketch)):
        meas(key + "()", obj()); return
    if type(obj).__module__.split(".")[0] == "trimesh":
        out[key] = [round(float(obj.volume), 3), [round(float(x), 3) for x in obj.bounds.ravel()], len(obj.faces)]
        return
    if isinstance(obj, cq.Sketch):
        obj = cq.Workplane("XY").placeSketch(obj)
    if isinstance(obj, cq.Workplane):
        vals = obj.vals(); shape = vals[0] if len(vals) == 1 else cq.Compound.makeCompound(vals)
    else:
        shape = obj
    g = GProp_GProps(); BRepGProp.VolumeProperties_s(shape.wrapped, g)
    bb = shape.BoundingBox()
    out[key] = [round(g.Mass(), 2), [round(x, 3) for x in (bb.xmin, bb.ymin, bb.zmin, bb.xmax, bb.ymax, bb.zmax)],
                bool(shape.isValid()), len(shape.Solids()), len(shape.Faces())]
pairs = {"result": "result", "osat": "parts", "parts": "parts", "varit": "colors", "colors": "colors",
         "kokoonpano": "assembly", "assembly": "assembly", "sarja": "series", "series": "series",
         "verkko": "mesh", "mesh": "mesh", "dxf": "dxf", "dxf_z": "dxf_z", "sarja_kansio": "series_folder",
         "series_folder": "series_folder"}
for attr, canon in pairs.items():
    if hasattr(mod, attr) and canon not in out:
        v = getattr(mod, attr)
        if canon in ("dxf_z", "series_folder"):
            out[canon] = v
        elif canon in ("parts", "colors", "assembly", "series") and not isinstance(v, dict):
            continue
        elif canon == "mesh" and type(v).__module__.split(".")[0] != "trimesh":
            continue
        else:
            meas(canon, v)
print("@@SIG@@" + json.dumps(out, sort_keys=True), flush=True)
os._exit(0)
'''


def _openscad():
    for c in (os.environ.get("OPENSCAD"), shutil.which("openscad"), r"C:\Program Files\OpenSCAD\openscad.exe",
              "/usr/bin/openscad", "/usr/local/bin/openscad", "/snap/bin/openscad",
              "/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD",
              "/Applications/OpenSCAD-2021.01.app/Contents/MacOS/OpenSCAD"):
        if c and pathlib.Path(c).exists():
            return c
    sys.exit("OpenSCAD not found (needed by --verify for .scad models)")


def _venv_python():
    for c in (ROOT / ".venv" / "Scripts" / "python.exe", ROOT / ".venv" / "bin" / "python"):
        if c.exists():
            return str(c)
    return sys.executable


def signature(src, timeout):
    """Geometry signature of one model source file."""
    if src.suffix == ".py":
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as f:
            f.write(_WORKER)
        try:
            r = subprocess.run([_venv_python(), "-u", f.name, str(ROOT), str(src)], capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired:
            return {"error": f"timeout {timeout} s"}
        finally:
            os.unlink(f.name)
        line = next((l for l in r.stdout.splitlines() if l.startswith("@@SIG@@")), None)
        return json.loads(line[7:]) if line else {"error": (r.stdout + r.stderr)[-1500:]}
    out = pathlib.Path(tempfile.mkdtemp(prefix="migrate_")) / "m.stl"
    try:
        r = subprocess.run([_openscad(), "-o", str(out), "--export-format=binstl", str(src)],
                           capture_output=True, text=True, errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"error": f"timeout {timeout} s"}
    if r.returncode != 0 or not out.exists():
        return {"error": r.stderr[-1500:]}
    import trimesh
    m = trimesh.load(str(out), force="mesh")
    shutil.rmtree(out.parent, ignore_errors=True)
    return {"stl": [round(float(m.volume), 2), [round(float(x), 2) for x in m.bounds.ravel()], len(m.faces)]}


def signatures(sources, jobs, timeout):
    res = {}
    with cf.ThreadPoolExecutor(jobs) as ex:
        fut = {ex.submit(signature, p, timeout): key for key, p in sources.items()}
        for f in cf.as_completed(fut):
            res[fut[f]] = f.result()
            print(f"  measured {fut[f]}", flush=True)
    return res


def collect(folder, dest):
    """{destination path (posix, relative to ROOT): current file} of the .py/.scad sources in a
    model folder tree, without work/ and ref/ (references and build leftovers stay as they are)."""
    out = {}
    files = [folder] if folder.is_file() else [p for p in folder.rglob("*") if p.is_file()]
    for f in files:
        if f.suffix not in (".py", ".scad"):
            continue
        rel = f.relative_to(folder) if folder.is_dir() else pathlib.Path()
        if {"work", "ref", "__pycache__"} & set(rel.parts):
            continue
        out[((dest / rel) if folder.is_dir() else dest).relative_to(ROOT).as_posix()] = f
    return out


# ---------- main ----------

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true", help="make the changes (default: dry run)")
    ap.add_argument("--diff", action="store_true", help="print a unified diff of every changed file")
    ap.add_argument("--verify", action="store_true", help="measure every model before and after")
    ap.add_argument("--force", action="store_true", help="--apply even if the git tree is not clean")
    ap.add_argument("--jobs", type=int, default=max(1, min(8, (os.cpu_count() or 2) - 1)))
    ap.add_argument("--timeout", type=int, default=3600, help="seconds per model in --verify")
    a = ap.parse_args()

    if a.apply and is_git() and git("status", "--porcelain").stdout.strip() and not a.force:
        sys.exit("The git working tree is not clean. Commit or stash first, so the migration can be "
                 "reviewed and undone on its own (or use --force).")

    moves, move_notes = plan_moves()
    # sources after the move: where each file will be, and its current location
    current = collect(ROOT / "models", ROOT / "models") if (ROOT / "models").is_dir() else {}
    for src, dst in moves:
        current.update(collect(src, dst))

    print("== folders")
    for src, dst in moves:
        print(f"  {src.relative_to(ROOT)} -> {dst.relative_to(ROOT)}")
    for n in move_notes:
        print(f"  {n}")
    if not moves and not move_notes:
        print("  nothing to move")

    print("== sources")
    rewrites, all_notes = {}, []
    for rel, f in sorted(current.items()):
        src = f.read_text(encoding="utf-8")
        try:
            new, notes = (migrate_py if f.suffix == ".py" else migrate_scad)(src)
            new = LIB_PATH_TEXT.sub(lambda m: LIB_PATH_NEW[m.group(0)], new)   # mentions in comments
        except (tokenize.TokenError, SyntaxError, IndentationError) as e:
            all_notes.append(f"{rel}: could not tokenize ({e}), not changed")
            continue
        for n in notes:
            all_notes.append(f"{rel}: {n}")
        if new != src:
            rewrites[rel] = (f, new)
            changed = sum(1 for l in difflib.ndiff(src.splitlines(), new.splitlines()) if l.startswith("+ "))
            print(f"  {rel}: {changed} lines")
            if a.diff:
                sys.stdout.writelines(difflib.unified_diff(src.splitlines(True), new.splitlines(True),
                                                           f"a/{rel}", f"b/{rel}"))
    if not rewrites:
        print("  nothing to rewrite")
    for n in all_notes:
        print(f"  {n}")

    if not a.apply:
        print("\nDry run: nothing changed. Run with --apply (and --verify) to migrate.")
        return

    before = {}
    if a.verify:
        print("== measuring the models before the migration")
        before = signatures({rel: f for rel, f in current.items() if f.stem == f.parent.name},
                            a.jobs, a.timeout)

    do_moves(moves)
    for rel, (_, new) in rewrites.items():
        (ROOT / rel).write_text(new, encoding="utf-8", newline="\n")
    if is_git():
        git("add", "-A", "--", *[p for p in ("mallit", "models", "lib/profiilit", "lib/profiles")
                                  if (ROOT / p).exists() or tracked_any(p)])
    print("== applied")

    ok = True
    if a.verify:
        print("== measuring the models after the migration")
        after = signatures({rel: ROOT / rel for rel in before}, a.jobs, a.timeout)
        for rel in sorted(before):
            b, c = before[rel], after.get(rel, {"error": "missing"})
            if "error" in b or "error" in c:
                print(f"  ERROR {rel}: before={b.get('error', 'ok')[:300]} after={c.get('error', 'ok')[:300]}")
                ok = False
            elif b != c:
                print(f"  DIFFERS {rel}:")
                for k in sorted(set(b) | set(c)):
                    if b.get(k) != c.get(k):
                        print(f"     {k}: {b.get(k)} -> {c.get(k)}")
                ok = False
            else:
                print(f"  same    {rel}")
        print("== verify: " + ("all models identical" if ok else "DIFFERENCES FOUND - review before committing; "
                               "undo with: git reset --hard HEAD"))

    leftovers = []
    for p in ROOT.rglob("*"):
        rel = p.relative_to(ROOT)
        if (p.is_file() and p.suffix in (".md", ".txt", ".ps1", ".sh", ".py", ".scad")
                and not {".venv", ".git", "work", "export", "__pycache__"} & set(rel.parts)
                and rel.parts[0] not in ("tools", "lib") and rel.as_posix() not in UPSTREAM_DOCS):
            try:
                text = p.read_text(encoding="utf-8")
            except (UnicodeDecodeError, OSError):
                continue
            hits = sorted({m.group(0).strip() for m in OLD_TEXT.finditer(text)})
            if hits:
                leftovers.append(f"  {p.relative_to(ROOT)}: {', '.join(hits)}")
    if leftovers:
        print("== files that still mention old names (update by hand):")
        print("\n".join(leftovers))
    print("\nReview with `git status` and `git diff -M --stat`, then commit, e.g.\n"
          "  git add -A && git commit -m \"workspace: migrate to the English interface\"")
    sys.exit(0 if ok else 1)


def tracked_any(p):
    return is_git() and bool(git("ls-files", "--", p, check=False).stdout.strip())


if __name__ == "__main__":
    main()
