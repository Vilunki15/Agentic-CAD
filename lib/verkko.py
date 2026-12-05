"""DEPRECATED: old Finnish names of lib/meshtools.py. Kept so existing models keep working;
`python tools/migrate.py` rewrites them to the new names."""
from _deprecated import note_module, renamed
import meshtools as _m

note_module("verkko.py", "meshtools.py")

manifoldiksi = _m.to_manifold
lue_stl = renamed(_m.load_stl, {"polku": "path"})
verkoksi = _m.to_trimesh
laatikko = renamed(_m.box, {"koko": "size", "nurkka": "corner"})
pyoristetty_laatikko = renamed(_m.rounded_box, {"koko": "size", "nurkka": "corner", "akseli": "axis"})
sylinteri = renamed(_m.cylinder, {"keski": "base", "akseli": "axis"})
nurkkaan = renamed(_m.to_corner, {"nurkka": "corner"})
