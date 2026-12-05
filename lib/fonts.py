"""Font lookup for CadQuery text, so the same model works on Windows, Linux and macOS.

A .ttf dropped into lib/fonts/ wins over the system fonts, so the geometry is the same on
every machine.

    from fonts import bold_font, bookman
    cq.Workplane("XY").text("42", 10, 1, fontPath=bold_font())
"""
import pathlib

_FONTS = pathlib.Path(__file__).resolve().parent / "fonts"

_BOLD = [
    "C:/Windows/Fonts/arialbd.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",   # Arial metrics
    "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",            # macOS
    "/Library/Fonts/Arial Bold.ttf",
]

_BOOKMAN = {   # Bookman Old Style Bold (Windows/Office) or its free clone URW Bookman (Linux)
    False: ["C:/Windows/Fonts/BOOKOSB.TTF",
            "/usr/share/fonts/opentype/urw-base35/URWBookman-Demi.otf",
            "/usr/share/fonts/type1/urw-base35/URWBookman-Demi.t1"],
    True: ["C:/Windows/Fonts/BOOKOSBI.TTF",
           "/usr/share/fonts/opentype/urw-base35/URWBookman-DemiItalic.otf",
           "/usr/share/fonts/type1/urw-base35/URWBookman-DemiItalic.t1"],
}


def bookman(italic=False):
    """Bold Bookman serif (str, CadQuery fontPath). lib/fonts/bookman[_italic].ttf wins.

    On Linux URW Bookman comes from the package fonts-urw-base35.
    """
    own = ["bookman_italic.ttf", "bookman_kursiivi.ttf"] if italic else ["bookman.ttf"]
    for p in [*(_FONTS / n for n in own), *map(pathlib.Path, _BOOKMAN[italic])]:
        if p.exists():
            return str(p)
    raise FileNotFoundError("Bookman font not found: apt install fonts-urw-base35 "
                            "or drop a .ttf into lib/fonts/")


def bold_font():
    """Path to a bold sans font (str, CadQuery fontPath)."""
    own = sorted(_FONTS.glob("*.ttf")) if _FONTS.exists() else []
    for p in [*own, *map(pathlib.Path, _BOLD)]:
        if p.exists():
            return str(p)
    raise FileNotFoundError("No bold font found; drop a .ttf into lib/fonts/")
