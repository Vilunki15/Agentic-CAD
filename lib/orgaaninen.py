"""DEPRECATED: old Finnish names of lib/organic.py. Kept so existing models keep working;
`python tools/migrate.py` rewrites them to the new names."""
from _deprecated import note_module, renamed
import organic as _o

note_module("orgaaninen.py", "organic.py")


class Aariviiva(_o.Outline):
    def __init__(self, karjet):
        super().__init__(karjet)

    lanka = _o.Outline.wire
    pisteet = renamed(_o.Outline.points, {"askel": "step"})
    etaisyys = _o.Outline.distance
    sisalla = _o.Outline.inside

    @property
    def osat(self):
        return [(("kaari" if s[0] == "arc" else "viiva"), *s[1:]) for s in self.segments]


etaisyys_janaan = _o.dist_to_segment
etaisyys_suorakaiteeseen = _o.dist_to_rect
smin = _o.smin
lloyd = renamed(_o.lloyd, {"tiheys": "density", "siemen": "seed", "kierrokset": "rounds",
                           "kiinteat": "fixed"})
aukkokentta = renamed(_o.hole_field, {"keskukset": "centers", "ripa": "rib", "raja": "limit",
                                      "pyoristys": "rounding", "umpi": "solid"})
isokayrat = _o.contours
pinta_ala = _o.polygon_area
splinilanka = renamed(_o.spline_wire, {"askel": "step"})
aukotettu_levy = renamed(_o.perforated_plate, {
    "aariviiva": "outline", "paksuus": "thickness", "raja": "limit", "ripa": "rib", "solut": "cells",
    "pyoristys": "rounding", "tiheys": "density", "siemen": "seed", "umpisolut": "solid_cells",
    "ruutu": "grid", "pienin_aukko": "min_hole", "venytys": "stretch", "keskukset": "centers"})
