# Agentic CAD – describe a part, get a STEP model

A workspace for designing 3D-printable parts together with a coding AI agent (e.g.
[Claude Code](https://claude.com/claude-code)). You say in words what you need, and if you
like, drop a photo or a dimensioned drawing into `inbox/`. The agent writes a parametric
model (CadQuery or OpenSCAD), renders preview images of it, checks them itself and fixes
the model until it looks right. Finally you get a file ready for your slicer.

- **STEP** is the default format: exact geometry that Bambu Studio, OrcaSlicer, PrusaSlicer
  and CAD programs (Fusion, FreeCAD, SolidWorks) open directly.
- **DXF** for laser cutting and sheet metal.
- **STL** from models that cannot produce a STEP (OpenSCAD, edited meshes).
- Multi-colour (AMS) models, multi-part assemblies and Bambu Studio print profiles.

## Installation

You need git, Python 3 and OpenSCAD (2021.01 or newer). The setup script installs them and
creates a Python environment with CadQuery for the workspace (`.venv/`, about 1.8 GB).

```
git clone https://github.com/Vilunki15/Agentic-CAD.git
cd Agentic-CAD
tools/setup.sh                                             # Ubuntu / Debian
powershell -ExecutionPolicy Bypass -File tools\setup.ps1   # Windows
```

Check that everything works:

```
tools/build.sh mounting_plate --dxf                                             # Linux
powershell -ExecutionPolicy Bypass -File tools\build.ps1 mounting_plate -Dxf   # Windows
```

The preview images, STEP and DXF appear in `preview/`.

## Using it with an agent

Open the agent in the workspace folder (Claude Code: `claude`). The agent's instructions are
in [`AGENTS.md`](AGENTS.md), which Claude Code reads automatically through `CLAUDE.md`.
Write for example:

> Make a wall bracket for a 25 mm pipe, two M4 screws, 3 mm wall

> there's a photo of a broken knob in the inbox, make a new one. The diameter is 32 mm

The agent shows the images and lists its assumptions. Iterate freely: "thicker wall", "add a
chamfer to the bottom edge", "turn the bracket 90°". When you say **"done"**, the final file
is written to `export/`.

Talk to the agent in any language; it answers in yours. Your model and category names can
be in any language too.

## Folders

| Folder | Contents |
|---|---|
| `inbox/` | Drop images and drawings here. The agent moves them to the model's `ref/` folder. |
| `preview/` | Preview images of the latest run and the 3D model to look at in a slicer. Emptied on every run. |
| `models/<category>/<name>/` | One folder per model: source code, `ref/`, `preview/`, `work/` |
| `export/<category>/` | Finished files (STEP / STL / DXF / 3MF). Not in git, regenerated from the source. |
| `lib/` | Shared helpers: screw holes, roundings, revolved surfaces, fonts, meshes |
| `tools/` | `build.py` and its wrappers, setup scripts, Bambu Studio helpers, `migrate.py` |

## Commands by hand

The agent runs these itself, but they also work directly.

```
tools/build.sh <name>               # preview images
tools/build.sh <name> --test        # + test STL and manifold check
tools/build.sh <name> --dxf         # + DXF cross-section and its image
tools/build.sh <name> --export      # + final STEP/STL (and DXF) into export/
tools/build.sh <name> --part lid    # one part of a multi-part model
tools/build.sh <name> --profile     # Bambu Studio print profile (needs a template, see lib/profiles)
```

On Windows the same flags are `-Test`, `-Dxf`, `-Export`, `-Part lid`, `-Profile`.

## A model without an agent

A model is a plain Python file `models/<category>/<name>/<name>.py` that defines a `result`
variable (a CadQuery Workplane). The dimensions are variables at the top of the file. See
the example: [`models/examples/mounting_plate`](models/examples/mounting_plate/mounting_plate.py).

## Upgrading from the Finnish version

Earlier versions used Finnish names (`mallit/`, `--testi`, `lib/yleiset.scad`, `osat = {...}`
…). They keep working, and the build prints a note about them. To switch an existing
workspace to the new names, run `python tools/migrate.py` (dry run) and then
`python tools/migrate.py --apply --verify`, or just ask your agent to migrate – the steps
are in [`AGENTS.md`](AGENTS.md#migrating-from-the-finnish-interface). Your model names are
not changed.

## License

MIT, © Vilunki15. You may use, modify and share freely as long as the copyright notice is
kept. See [LICENSE](LICENSE).
