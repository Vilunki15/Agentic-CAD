# scad workspace: prompt → CAD → STEP

This is a 3D modelling workspace for a coding agent (Claude Code etc.). The user describes a
part (and may drop images into `inbox/`); you write a finished parametric model, check it
from rendered images and finally export a STEP (STL only for pure .scad models). Answer in
the user's language.

**The default source is CadQuery (`.py`)**, because only it can produce STEP – see
"STEP models". OpenSCAD (`.scad`) is an alternative when the user wants the model in the
OpenSCAD window or the geometry is clearly easier to write in SCAD; then there is no STEP.

Workspace-specific instructions (categories, remotes, example models, language of comments)
are in `CLAUDE.md`, if there is one; it overrides this file. Example model:
`models/examples/mounting_plate`.

## Folder rules

- **Models are grouped into categories:** `models/<category>/<name>/`. A new model goes
  into the most suitable existing category (`ls models`). A new category is created only
  if nothing fits. Category names in lowercase ASCII, plural or with an `_parts` suffix
  (`bike_parts`). Say in the answer which category the model went to.
- The model name is unique across all categories. The build takes only the name
  (`build.ps1 mounting_plate`) and looks for it in the category folders. Moving a model to
  another category is just a folder move, because in the code the category shows only in
  the library path (`../../../lib/`, `parents[3]`).
- Model and category names may be in any language (lowercase ASCII, no accents). The tools
  never rename them: they are the user's names and also appear in export file names.
- **Exports are grouped the same way:** `export/<category>/<name>.step`. build.py infers
  the category from the model's folder, so it is not given separately.
- **A multi-part model gets its own project folder in export:** `export/<category>/<name>/`
  with `<name>_<part>.step` for every part, so the files of one project stay together.
  Multi-part = more than one part in the `parts` dict, or a .scad model whose parts are run
  with `--part`; build.py chooses the folder itself. The single file of a single-part
  model stays directly in the category folder. Hand-made files of the same project (e.g. a
  painted 3MF) go into the same project folder.
- **`preview/` (in the workspace root) is the user's preview folder.** build.py empties it
  on every run and copies the freshly rendered images there as `<name>_<view>.png`.
  **The 3D model itself always goes there too**, so the user can look at it in a slicer in
  3D already while iterating: from a CadQuery model `<name>.step` (from a colour model one
  assembly, from a multi-part model `<name>_<part>.step`), from a mesh model `<name>.stl`
  and from a pure .scad model `<name>.stl` with a `-Test` run (CGAL meshing is slow, so a
  plain image run does not do it). Tell the user in the answer that the model is in
  `preview/`. A geometry-only 3MF is not made here either (see below).
  So the user always finds the latest images in the same place. In git the folder is empty
  (only `.gitkeep`). Extra views you render yourself (section, from below) are copied there
  too with the same naming. The versioned source is still the model's own `preview/`
  folder.
- **STEP is the primary export format.** Slicers (Bambu Studio, Orca, Prusa) open STEP
  directly, and it is exact geometry, not a mesh. When a model produces a STEP (CadQuery
  model), **no STL or 3MF is written** next to it in export: the same geometry in a lossy
  format only clutters the folder. STL is exported only from models that cannot produce
  STEP (pure .scad).
- `export/` contains **only final** files, nothing else – category folders with
  `<name>.step` (a multi-part model: project folder `<name>/`), or `<name>.stl` if the model
  has only a .scad source, and on request `<name>.dxf` (see "DXF drawings"). Exception: a
  variation series of one model (e.g. signs with different names) goes into its own folder
  under the category, `export/<category>/<series_folder>/` – the model's
  `series = {"file": colors | function}`. It is written only when the user says the model
  is finished/approves it. Test STLs during iteration go to
  `models/<category>/<name>/work/` (`-Test`).
- A geometry-only 3MF is not produced: Bambu Studio complains about the missing config
  ("invalid config, load geometry data only"), and it contains nothing but the same
  geometry as an STL.
- **Exception: print profile** `export/<category>/<name>.3mf` (`-Profile`) is allowed next
  to the STEP or STL. It is a sliced Bambu Studio project with settings and G-code, i.e. a
  MakerWorld print profile. See "Print profiles".
- Export never replaces the project: source code, ref images and preview images stay in
  `models/<category>/<name>/` and in git also after export.
- `inbox/` is a drop folder – keep it empty by moving the images to the model's `ref/`
  folder.
- Never delete the user's images anywhere else (e.g. Downloads) – only inbox is moved from.
- All iteration, images and source code live in `models/<category>/<name>/`.

## Workflow for a new model

1. **Look at `inbox/`** – if there are images, read them. Take dimensions from the image:
   if it has one known dimension, scale the others from it by pixel ratio and say what you
   calculated.
2. **Ask only if it changes the model substantially** (main dimensions missing, purpose
   unclear, several readings of the image). Otherwise make assumptions, make the first
   version and list the assumptions in the answer. The user would rather iterate with an
   image than answer a list of questions.
3. **Choose the category and create `models/<category>/<name>/<name>.py`** (CadQuery;
   `.scad` only when agreed) – a short name in lowercase with underscores
   (`maf_adapter`, `shelf_bracket`). Move (`mv`, do not copy) the inbox images to
   `models/<category>/<name>/ref/` with descriptive names (`drawing.png`, `product.png`).
   Commit the move right away as its own commit before any model changes (`Ref <name>: ...`,
   see "Version control"). The same applies to inbox in later iterations.
4. **Run the build** (see "Platforms" – the same command on every operating system):
   Windows `powershell -NoProfile -ExecutionPolicy Bypass -File tools/build.ps1 <name>`,
   Linux and macOS `tools/build.sh <name>`. Flags: `-Test`/`--test`, `-Export`/`--export`,
   `-Dxf`/`--dxf`, `-Profile`/`--profile`, `-Part x`/`--part x`, `-Source scad`/`--source scad`.
5. **Look at the images** `models/<category>/<name>/preview/{iso,front,side,top}.png` and
   compare with the reference/instructions. After the build the same images are in the root
   `preview/` folder for the user. Fix, run again. Never show a model to the user without
   first looking at the preview yourself – the first version is almost always mirrored or
   at a wrong angle somewhere.
6. **When the images are right**, run `-Test` and check that the output says `Simple: yes`
   (manifold) or `Valid: yes`. If not, fix the geometry (usually a missing `eps` overlap or
   touching faces).
7. **Commit** `git add -A && git commit -m "V<n> <name>: <what was done>"`. Every iteration
   shown to the user is its own commit and its own version number, so versions can be
   returned to. Intermediate commits stay local; milestones are pushed to the remote
   (step 9 and "Version control" below).
8. **Answer the user**: what was done, category, file paths, assumptions and what is worth
   checking. The user finds the previews in `preview/`. Keep it short – the images say
   more. Mention that saying "done" exports the model.
9. **When the user approves** ("done", "good, export", "this is final"): run `-Export`,
   check `Simple: yes` / `Valid: yes`, commit with the message
   `V<n> <name>: final, exported`, tag it (`git tag -a <name>-v<n> -m "..."`), push with the
   tag (`git push origin main <name>-v<n>`) and give the path
   `export/<category>/<name>.step` (multi-part: `export/<category>/<name>/`, pure .scad
   model: `.stl`).

## Version control

- **Every milestone or finished project is pushed as its own commit.** Milestone = final
  export, a version approved by the user, a new model after its first working version, or
  a change to the workspace tools/rules.
- **A model's commit message starts with the version number:** `V<n> <name>: <what was
  done>`, e.g. `V6 enclosure: added carrying handle and edge fillets` or `V7 enclosure:
  final, exported`. `n` is the model's own running version: it grows with every iteration
  shown to the user, and the answer to the user uses the same number. The previous number
  is found with `git log --oneline -- models/<category>/<name>`.
- **Source files are their own commit:** images moved from inbox, drawings and downloaded
  STEP/STL files are committed before the model change with the message
  `Ref <name>: <files and what they are>`, without model changes in the same commit. Then a
  version can be switched or reverted without losing the source files, and the history
  shows which commit brought what. The source of an old version is restored like this:
  `git checkout <commit> -- models/<category>/<name>/<name>.py` (ref/ stays as it is).
- Workspace tool and rule changes without a version number: `workspace: STEP support`
  (CLAUDE.md may define another prefix).
- **Every exported version is tagged** `<name>-v<n>` (annotated tag). `export/` is not in
  git, because its files are regenerated from the source and would bloat the history. The
  tag shows which version the prints are from, and its files can be regenerated:
  `git worktree add ../old <name>-v<n>` and `-Export` there. A file that is not generated
  from the source (the user's own STEP, a hand-painted 3MF) is also saved in the model's
  `ref/` folder.
- **Print notes** `models/<category>/<name>/<name>.md` (in git) only when the information
  is not obvious and is important to keep (e.g. quantity, unusual material or orientation).
  Otherwise nothing.
- Small intermediate fixes may accumulate in local commits; they go out with the next
  milestone push. Do not squash or rebase – the history stays as it is.
- Always push without `--force`. If the push is rejected, `git pull --rebase` first and
  tell the user if there was a conflict.
- **Push only to the user's own repo.** If the workspace was cloned straight from the public
  Vilunki15/Agentic-CAD repo (`origin` points there) or the push is refused for lack of
  access, keep the commits local and do not retry. Tell the user once that their models
  live only on this computer, and that they can create a private GitHub repo for a backup:
  `git remote rename origin upstream`, `git remote add origin <their repo>`,
  `git push -u origin main`.
- If a commit fails because git does not know the user's name, ask the user what name to
  use (a nickname is fine) and set it for this repo only: `git config user.name "<name>"`
  and `git config user.email "<e-mail or name@localhost>"`.
- `export/` and `.venv/` are not in git (.gitignore); final models are regenerated from the
  sources with an `-Export` run.

## Code conventions

- Dimensions in millimetres. All dimensions as variables at the top of the file, each line
  with a short explanation. Groups are separated by a blank line; no
  `# ---------- Heading ----------` banners.
- Comments and variable names in English (ASCII), unless the workspace's `CLAUDE.md` says
  otherwise. Follow the language an existing model already uses.
- A comment at the top of the file: what part, where the dimensions come from, print
  orientation, whether it needs supports.
- `include <../../../lib/common.scad>` – use the library modules (`tube`, `hose_barb`,
  `screw_hole`, `nut_pocket`, `rounded_cube`, `rounded_plate`, `chamfered_cylinder`,
  `on_circle`, `mirror_copy`) instead of writing them again. The library defines the `eps`
  variable; do not define it in the model. When a helper module repeats in another model,
  move it to the library.
- `$fn = 128` for the main geometry, `$fn = 32` for small holes. Render time in 2021.01
  grows fast, do not raise it needlessly.
- Boolean cuts always with an `eps` overlap, so no zero-thickness faces are left.
- The part at the origin so that the print bed is z=0 and the model grows towards +z.
- When a model consists of several printable parts, make each its own module and a
  `part = "all";` variable at the top that selects what is exported. The assembly is shown
  when `part == "all"`; the export runs one part at a time with `--part lid` (build.py
  passes `-Dpart="lid"`), the file name becomes `<name>_lid.*`.

### Reserved model variable names

build.py reads these names from a model, so do not use them for anything else in a model:
`result`, `parts`, `colors`, `assembly`, `series`, `series_folder`, `mesh`, `dxf`, `dxf_z`
(and `part` in a .scad model).

## STEP models (CadQuery)

OpenSCAD cannot write STEP. When the user needs a STEP (machining, Fusion/SolidWorks,
"make a step of this"), the model is written in **CadQuery**:
`models/<category>/<name>/<name>.py`. `tools/build.py` recognises the `.py` file and uses
the venv's CadQuery (`.venv/`, Python 3 + cadquery 2.8). Same commands, same folders;
`-Export` produces `export/<category>/<name>.step` (no STL, see Folder rules). Previews are
rendered with OpenSCAD from an intermediate STL, so looking at the images works the same
way.

**If a model has both .scad and .py, they share the work:** the .scad makes the previews and
the `-Test` STL, the .py is run only in `-Export` (STEP) and `-Dxf` (exact DXF). Reason:
OpenSCAD meshes a procedural surface in seconds, while tessellating the same NURBS body
with OCC takes 20–40 min and produces a 200–300 MB STL. `--source py|scad` forces one
source to do everything.

- The model defines `result = <Workplane>` or, multi-part, `parts = {"lid": ..., "base": ...}`.
  A multi-part model can add `assembly = {"name": (wp, "#rrggbb[aa]"), ...}`: then
  `{iso,front,side,top}.png` show the assembly and the parts get their own `_<part>`
  images in print orientation. Alpha (`aa`) works in OpenSCAD's PNG, so the context of use
  (e.g. a laptop) can be shown as a ghost. The assembly is not exported.
  A part of a multi-part model can itself be multi-colour: `parts = {"lid": {"base": (wp,
  "#hex"), "text": (wp, "#hex")}, ...}` makes the part its own assembly `<name>_lid.step`
  (body per colour, same rules as the `colors` model below).
- **Multi-colour (AMS) part:** `colors = {"body": (wp, "#2e7d32"), "text": (wp, "#f5f5f5")}`.
  Export makes one `export/<category>/<name>.step` assembly (body per colour, named and
  coloured); the slicer opens it as one object with one part per colour. The preview shows
  the colours. The bodies must not overlap (cut one from the other), and each colour must
  be **one solid**, otherwise the slicer shows every letter as its own part. Letters are
  joined with a hidden plate. Fonts: `lib/fonts.py`.
  Exception: when the user wants to choose the colours in the slicer part by part, every
  letter and ornament is its own named body (a `colors` key per part). The flat
  single-colour base is the lowest body. The base colour rises 0.2 mm under every figure
  as a pedestal, and the coloured parts start only on top of it, so the nozzle of the
  coloured layer does not scratch strings into the background.
- **`offset2D` curves break STEP**: the body is `isValid()` in memory, but read back it is
  just open faces. Convert a face made from an offset to NURBS
  (`BRepBuilderAPI_NurbsConvert`) before extruding. build.py reads every exported STEP back
  and stops if solids are missing or shells are left open.
- Same parameter convention as in .scad: dimensions as variables at the top.
- 2D hull: `cq.Sketch().arc(c, r, 0, 360)...hull()`. Rounds with `.edges(sel).fillet(r)`,
  chamfers with `.chamfer(d)` – use these, they are CadQuery's strength over SCAD.
- If a part already exists as .scad and a STEP is needed, port it to .py in the same folder.
  Keep the .scad: it stays the mesh maker (see above) and usable in the OpenSCAD window.
- **The default for new models is .py**, so a STEP is always available without porting.
- Procedural surfaces (pots etc.): `lib/revolve.py` offers three ways – `revolved_solid`
  (rotationally symmetric silhouette -> small, exact STEP), `revolved_surface_nurbs`
  (r(t,z) is fitted into one B-spline surface -> a few MB) and `revolved_surface` (a
  triangle mesh sewn into a solid; only for low-poly shapes, because every triangle of the
  mesh becomes its own face). Do not put a dense mesh into a STEP: 400 000 triangles = about
  a gigabyte.
- Organic perforated plates (Voronoi holes, bone-like rib joints, rounded outline):
  `lib/organic.py` (`Outline`, `perforated_plate`). A node that must stay solid (e.g. around
  a notch) is made with a `solid_cells` centre. A plain keep-out area is not enough, because
  the neighbouring hole wraps around it and leaves thin slivers. A 1 mm fillet on the
  spline edges of the holes grows the STEP from about 0.6 MB to 8 MB. Slicers still open it
  fine.
- Check the `tol` of a `revolved_surface_nurbs` fit from the volume: compare the STEP's
  volume to the same model's STL, under 1 % is good. With sharp V ridges a too tight tol
  makes the fit oscillate and fattens the body (tol=0.2 better), whereas real gaps (a
  braid) need a tight tol=0.02 so the fit does not fill them. The library detects the worst
  oscillation itself and loosens tol, but mild oscillation shows only in the volume.
- CadQuery's `Volume()` is inaccurate on B-spline surfaces (seen -4 %, and
  `BRepGProp.VolumeProperties_s(..., 1e-7)` +3 %, while area × thickness and the STL mesh
  volume agreed within 0.2 %). Compute comparison volumes from the mesh.
- Running directly: `<venv-python> tools/build.py <name> [--test] [--export]`. On Windows
  the interpreter crashes at exit because of OCP; build.py calls `os._exit(0)` once
  everything is written. In your own analysis scripts likewise: `print(..., flush=True)` or
  `python -u` before `os._exit(0)`, otherwise the output is lost.
- STEP import: `cq.importers.importStep(path)`; flat faces are found with
  `faces().vals()` + `geomType() == "PLANE"` + `normalAt()`. The original STEP is saved in
  the `ref/` folder and the model reads it from there.

## DXF drawings

`-Dxf` / `--dxf` makes a DXF of every part (laser cutting, sheet metal, CAD import):
`preview/<name>[_part].dxf` and a check image `models/<category>/<name>/preview/dxf[_part].png`;
with `-Export` also `export/<category>/<name>[_part].dxf`.

- CadQuery model: an exact cross-section (true arcs and splines) at height `dxf_z` (a model
  variable, default mid-height of the part), moved to z=0.
- A model can define its own drawings `dxf = {"plate": shape_or_2d, ...}` (Workplane,
  Sketch, face/wire or a solid that is sectioned). Then the DXFs are written also without
  the `--dxf` flag, because the model says they are an output.
- .scad and mesh model: OpenSCAD's `projection(cut=true)` of the test STL (`--dxf` runs
  `--test`). Arcs are polygons then.
- Always look at `dxf.png` before saying the DXF is ready: a wrong `dxf_z` easily cuts
  through a counterbore or a chamfer.

## Mesh models (editing a ready-made STL)

When the source is a downloaded STL (e.g. a phone case that gets a notch), the model is a
`.py` that uses `lib/meshtools.py` and defines `mesh = to_trimesh(...)` (trimesh.Trimesh).
Booleans are done with manifold3d (`case - notch`, `a + b`), not with OpenSCAD: the CGAL of
2021.01 crashes on downloaded meshes with degenerate triangles
(`CGAL ERROR: assertion violation`), even when trimesh considers them watertight.

- The original STL is saved in the `ref/` folder and the model reads it with a `pathlib`
  path.
- Dimensions are read from the mesh with `trimesh` sections
  (`mesh.section(plane_origin, plane_normal)`), e.g. wall thickness and the y/z range of
  bumps. Say in the answer what was read.
- build.py writes `work/<name>.stl`, prints `Simple: yes/no` (watertight + consistent
  winding) and renders the previews from it. `-Export` produces
  `export/<category>/<name>.stl`, because a mesh cannot become a STEP.
- Helpers: `load_stl`, `box`, `rounded_box(size, r, corner, axis)`, `cylinder`,
  `to_trimesh`. Add missing shapes to the library, not to the model.
- A mesh cannot be filleted; roundings are made in the cutting shape.

## Painted 3MF from a coloured STEP (Bambu Studio)

Bambu Studio does not read the colours of a STEP or STL, but in its 3MF every triangle can
have a `paint_color` attribute (same encoding as PrusaSlicer's mmu_segmentation: state n =
filament n; `"4"`,`"8"`,`"0C"`,`"1C"` = filaments 1–4). `tools/paint_3mf.py <step>
<template.3mf> <target.3mf>` tessellates the STEP face by face, gives the coloured faces
the nearest filament of the template's `filament_colour` list and writes one object with
the painting in place on top of the template project's settings. By default the part is
turned with the painted face against the bed (`--up`, `--in-place` as alternatives);
`--max-area` skips large faces coloured by accident in CAD, `--color ffffff=2` forces a
mapping. The Bambu Studio CLI slices with one filament only, so multi-colour is checked in
the Studio window; the 3MF rewritten by the CLI keeps the attributes, which shows they were
read.

## Print profiles (Bambu Studio)

`-Profile [-Template <t>]` / `--profile [<t>]` makes a MakerWorld-ready print profile
`export/<category>/<name>.3mf` from the model. The user saves a project in Bambu Studio
once (**File → Save Project As**, a plain `.3mf`, not `.gcode.3mf`) with tuned settings.
It is stored as `lib/profiles/<t>_template.3mf`. `tools/profile_3mf.py` replaces the
template's mesh with the model's `work/` STL, centres it on the plate and slices it with
the Bambu Studio CLI. The settings come from the template as they are.

- The template is chosen by the longest prefix of the model name (`pot_*` →
  `pot_template.3mf`), or it can be given: `-Profile -Template pot`.
- The output shows triangles, grams and hours. Compare them for sanity, and if the slicer
  gives a warning, tell the user.
- The template's cover images and G-code are left out, so the CLI renders them again.
  Otherwise every profile would have the template's model as its cover image.
- Bambu Studio is found from the `$BAMBU_STUDIO` variable, PATH or the default path. On
  Windows the CLI sometimes hangs after the results, so profile_3mf.py waits for
  `result.json` and kills the process.
- Only single-part models are supported (no `colors` multi-colour models).
- MakerWorld requires a photo of the print for every profile. Remind the user of it.

## Print defaults (unless the user says otherwise)

- FDM, PLA/PETG, 0.4 mm nozzle. Wall 3 mm in functional parts, 2 mm in enclosures.
- Through holes for bolts from the `bolt_clearance_hole(M)` table, tapped holes
  `tap_drill(M)`.
- Fits: parts going inside each other 0.2–0.3 mm clearance per side. Press fit 0.1 mm.
- Holes print slightly small – add +0.2 mm to diameters when the tolerance matters.
- Chamfers and rounds 45°/1 mm on outer edges if the part is visible.
- Overhangs over 45° are mentioned in the answer (need supports) or designed out.

## Platforms (Windows, Linux, macOS)

All logic is in `tools/build.py` (Python 3, platform independent). `build.ps1` and
`build.sh` are thin wrappers.

| | Windows | Linux | macOS |
|---|---|---|---|
| Setup after cloning | `powershell -ExecutionPolicy Bypass -File tools\setup.ps1` | `tools/setup.sh` | `tools/setup.sh` (needs Homebrew) |
| Build | `powershell -NoProfile -ExecutionPolicy Bypass -File tools/build.ps1 <name>` | `tools/build.sh <name>` | `tools/build.sh <name>` |
| venv python | `.venv\Scripts\python.exe` | `.venv/bin/python` | `.venv/bin/python` |
| OpenSCAD | `C:\Program Files\OpenSCAD\openscad.exe` (winget, 2021.01) | `/usr/bin/openscad` (apt, 2021.01) | `/Applications/OpenSCAD.app` (Homebrew `openscad@snapshot`) |

- build.py finds OpenSCAD from: the `$OPENSCAD` environment variable → PATH → default paths.
- On Linux without a display (ssh) PNG rendering uses `xvfb-run` automatically.
- macOS gets an OpenSCAD development snapshot, because Homebrew no longer installs 2021.01.
  Newer OpenSCAD versions do not print `Simple:` on export; build.py then checks the STL
  with trimesh and prints the same `Simple: yes/no` line.
- Paths in code always with `pathlib` and `/` separators; no hard-coded `C:\` paths in model
  files. Models read ref files relative to `pathlib.Path(__file__).parent`.
- File names in lowercase without accents – Linux is case sensitive.
- Line endings: `.gitattributes` forces LF (except .ps1 CRLF). Do not touch `core.autocrlf`.
- When something works on only one platform, fix build.py – do not add platform-specific
  logic to the wrappers or the models.

## OpenSCAD 2021.01 command line

- Image: `-o x.png --camera=0,0,0,rotx,roty,rotz,dist --viewall --autocenter --imgsize=1000,1000 --colorscheme=Tomorrow`
- Camera angles: iso 55,0,25 · front 90,0,0 · side 90,0,90 · top 0,0,0 · bottom 180,0,0
- An extra view (bottom, section via a `-D` variable etc.) is run directly with openscad
  into `models/<category>/<name>/preview/`, and copied to the root `preview/` as
  `<name>_<image>.png`; build.py makes the standard views. For a CadQuery model the extra
  view is rendered from `work/<name>.stl` (`--test` leaves it in place) with a temporary
  `import("...stl");` scad. A section (`difference()` of an imported STL) needs the
  `--render` flag, otherwise the image stays empty.
- No Manifold engine: a CGAL export can take minutes on complex models. Iterate with images
  only (seconds) and export only at the end.
- Overriding a variable from the command line: `-D 'wall=2'`.

## Updating the workspace

The tools and these rules come from the public repo Vilunki15/Agentic-CAD. Do not update on
your own initiative; when the user asks to update the workspace (or to get the latest tools):

1. Make sure the working tree is clean (`git status`); commit first. Changes under
   `models/examples/` are build by-products, not the user's work: `git restore models/examples`.
2. Find the remote that points to `github.com/Vilunki15/Agentic-CAD` (`git remote -v`; it
   is `origin` in a plain clone, often `upstream` or `public` in a private copy). If none
   does, add it: `git remote add upstream https://github.com/Vilunki15/Agentic-CAD.git`.
3. `git fetch <remote>` and `git merge <remote>/main`. Show the user what came in
   (`git log --oneline HEAD@{1}..HEAD`). If there are conflicts, stop and explain them:
   the user's own models never conflict, only shared files the user has edited.
4. Re-run the setup script only if the update says so (new Python packages).
5. Build one model. If it prints a `NOTE` about old names, follow the next section.

## Migrating from the Finnish interface

Before 2026-12 this workspace used Finnish names: the `mallit/` folder, `lib/yleiset.scad`,
`lib/ruukku.py`, model variables `osat`/`varit`/`kokoonpano`/`sarja`/`verkko`, flags
`--testi`/`--osa`/`--lahde`/`--profiili`, `tools/julkaise.py` etc. The old names still work
through thin compatibility shims, and build.py prints a `NOTE: old Finnish names in use`
line when it sees them. When you see that note (or the workspace still has a `mallit/`
folder), migrate the workspace in one go:

1. Make sure the working tree is clean (`git status`); commit or stash first.
2. `python tools/migrate.py` – dry run: lists the folder moves (`mallit/` → `models/`,
   `mallit/esimerkit/` → `models/examples/`, `lib/profiilit/*_pohja.3mf` →
   `lib/profiles/*_template.3mf`) and a diff of every source file it would rewrite
   (library imports/includes, library function names and keyword arguments, model
   variables, the .scad `osa` variable). Model, category and part names are never changed.
3. `python tools/migrate.py --apply --verify` (use the venv python) – moves and rewrites,
   then builds every model before and after and compares the geometry (volume, bounding
   box, solids). It stops with a non-zero exit code if anything differs, and never commits.
4. Review `git status` / `git diff --stat`, fix the files it lists as still mentioning old
   names (usually your own `CLAUDE.md` and notes; update paths `mallit/` → `models/`), and
   commit: `workspace: migrate to the English interface`.

The shims will be removed in a later version, so migrate rather than keep using the old
names. Git history keeps the old paths; `git log --follow` works across the move.
