"""Helpers for the old Finnish names of the library (kept so existing models keep working).

The workspace interface was translated to English. The old modules (fontit, orgaaninen,
ruukku, verkko) are thin wrappers that map the old function and keyword names to the new
ones and print one notice per module. `python tools/migrate.py` rewrites a model to the
new names; see AGENTS.md, "Migrating from the Finnish interface".
"""
import functools
import sys

_noted = set()


def note_module(old, new):
    """Print a one-line notice (stderr, once per process) that lib/<old> is deprecated."""
    if old in _noted:
        return
    _noted.add(old)
    print(f"NOTE: lib/{old} is deprecated, use lib/{new} (old names still work). "
          f"Migrate with: python tools/migrate.py --apply --verify", file=sys.stderr, flush=True)


def renamed(func, kwargs=None):
    """Wrap `func` so that the old keyword argument names in `kwargs` ({old: new}) work."""
    kwargs = kwargs or {}

    @functools.wraps(func)
    def wrapper(*args, **kw):
        return func(*args, **{kwargs.get(k, k): v for k, v in kw.items()})
    return wrapper
