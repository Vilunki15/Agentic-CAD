# Print profile templates

Bambu Studio projects from which `--profile` makes print profiles are saved here:
**File → Save Project As** (a plain `.3mf`, not `.gcode.3mf`) named `<template>_template.3mf`.
The template is chosen by the longest prefix of the model name (`pot_*` → `pot_template.3mf`).
See AGENTS.md, "Print profiles". The old folder `lib/profiilit/` and the old suffix
`_pohja.3mf` still work; `tools/migrate.py` moves them here.
