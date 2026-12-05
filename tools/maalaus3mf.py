"""DEPRECATED: renamed to tools/paint_3mf.py (same arguments, the old Finnish flags still work)."""
import pathlib
import runpy
import sys

print("NOTE: tools/maalaus3mf.py is now tools/paint_3mf.py", file=sys.stderr, flush=True)
runpy.run_path(str(pathlib.Path(__file__).with_name("paint_3mf.py")), run_name="__main__")
