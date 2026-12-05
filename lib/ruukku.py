"""DEPRECATED: old Finnish names of lib/revolve.py. Kept so existing models keep working;
`python tools/migrate.py` rewrites them to the new names."""
from _deprecated import note_module, renamed
import revolve as _r

note_module("ruukku.py", "revolve.py")

pyoristys = _r.scad_round
sekoita = _r.mix
pyorahdyspinta = renamed(_r.revolved_surface, {"kierto": "twist", "siisti": "clean"})
cosd = _r.cosd
sind = _r.sind
haivytys = renamed(_r.fade, {"ala": "bottom", "yla": "top"})
pehmea = _r.smoothstep
murto = _r.fract
kolmioaalto = _r.triangle_wave
v_harja = renamed(_r.v_ridge, {"leveys": "width"})
ristikko = renamed(_r.lattice, {"jako_z": "pitch_z", "leveys": "width", "ura": "groove"})
pyorahdyspinta_nurbs = _r.revolved_surface_nurbs
pyorahdyskappale = renamed(_r.revolved_solid, {"profiili": "profile"})
