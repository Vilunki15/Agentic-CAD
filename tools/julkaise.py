"""DEPRECATED: renamed to tools/publish.py (same arguments, the old Finnish flags still work)."""
import pathlib
import runpy
import sys

print("NOTE: tools/julkaise.py is now tools/publish.py", file=sys.stderr, flush=True)
runpy.run_path(str(pathlib.Path(__file__).with_name("publish.py")), run_name="__main__")
