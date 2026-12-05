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

## What you need

- A computer with Windows 10/11, macOS 12 or newer, or Ubuntu 24.04 / Debian 12 or newer,
  and about 3 GB of free disk space.
- A coding agent. The instructions are written for [Claude Code](https://claude.com/claude-code),
  which needs a paid Claude plan (Pro or higher; the free plan does not include Claude Code).
  Other agents that read `AGENTS.md` work too.
- No programming knowledge. You talk to the agent; it writes the models and runs the tools.

## Installation, step by step

The setup script installs everything else (Python, OpenSCAD, CadQuery) into the workspace.
It downloads about 2 GB, so the first run takes 10–20 minutes.

### Windows

1. Open **PowerShell** (Start menu → type `PowerShell`).
2. Install Git and Claude Code, then close PowerShell and open it again:
   ```
   winget install Git.Git
   winget install Anthropic.ClaudeCode
   ```
3. Download the workspace into your home folder. Do not put it in OneDrive (Desktop and
   Documents are often in OneDrive): syncing breaks the builds.
   ```
   cd $HOME
   git clone https://github.com/Vilunki15/Agentic-CAD.git
   cd Agentic-CAD
   ```
4. Run the setup. Windows may ask for permission for the installers; allow them.
   ```
   powershell -ExecutionPolicy Bypass -File tools\setup.ps1
   ```
5. Start the agent with `claude`, log in, and when it asks whether you trust the folder,
   say yes.

### macOS

1. Open **Terminal** (Cmd+Space → type `Terminal`).
2. Install [Homebrew](https://brew.sh) if you do not have it. Paste this line and follow the
   instructions it prints at the end:
   ```
   /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
   ```
3. Install Git and Claude Code:
   ```
   brew install git
   brew install --cask claude-code
   ```
4. Download the workspace and run the setup:
   ```
   cd ~
   git clone https://github.com/Vilunki15/Agentic-CAD.git
   cd Agentic-CAD
   tools/setup.sh
   ```
5. Start the agent with `claude`, log in, and trust the folder.

macOS support is new. If something does not work, please open an issue.

### Linux (Ubuntu / Debian)

```
sudo apt install git curl
curl -fsSL https://claude.ai/install.sh | bash
git clone https://github.com/Vilunki15/Agentic-CAD.git
cd Agentic-CAD
tools/setup.sh
claude
```

### Check that everything works

Ask the agent to "build the mounting_plate example", or run it yourself:

```
tools/build.sh mounting_plate --dxf                                             # Linux / macOS
powershell -ExecutionPolicy Bypass -File tools\build.ps1 mounting_plate -Dxf   # Windows
```

The preview images, STEP and DXF appear in `preview/`.

The workspace comes with a `.claude/settings.json` that lets Claude Code run the build
tools and make git commits without asking every time. Anything else (installing, pushing,
deleting) still asks.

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

## Keeping your models safe

Every version of every model is a git commit in this folder, so you can always go back
("show me version 3 of the bracket"). The commits stay on your computer. For a backup,
create a **private** repository on GitHub and ask the agent to "use <url> as the backup of
my models"; it sets it up and pushes there from then on.

## Updating

Ask the agent to "update the workspace". It fetches the latest tools and rules from this
repository and merges them; your own models are not touched.

Earlier versions used Finnish names (`mallit/`, `--testi`, `lib/yleiset.scad`,
`osat = {...}` …). They keep working, and the build prints a note about them. Ask the agent
to "migrate the workspace" to switch to the new names, or run `python tools/migrate.py`
(dry run) and then `python tools/migrate.py --apply --verify` – the steps are in
[`AGENTS.md`](AGENTS.md#migrating-from-the-finnish-interface). Your model names are not
changed.

## Troubleshooting

| Problem | Fix |
|---|---|
| Setup says the folder is inside OneDrive | Move the folder to your home folder (`cd $HOME`, then clone again) and run the setup again. |
| `winget` is not found | Install **App Installer** from the Microsoft Store. |
| Setup says Python 3.12 was not found | Close the terminal, open a new one and run the setup again. |
| `OpenSCAD not found` | Run the setup again, or set the `OPENSCAD` environment variable to the OpenSCAD program. |
| The agent asks permission for every command | Start `claude` inside the `Agentic-CAD` folder and answer yes to "trust this folder". |

## License

MIT, © Vilunki15. You may use, modify and share freely as long as the copyright notice is
kept. See [LICENSE](LICENSE).
