"""DEPRECATED: old Finnish names of lib/fonts.py. Kept so existing models keep working;
`python tools/migrate.py` rewrites them to the new names."""
from _deprecated import note_module, renamed
import fonts as _f

note_module("fontit.py", "fonts.py")

lihava_fontti = _f.bold_font
bookman = renamed(_f.bookman, {"kursiivi": "italic"})
