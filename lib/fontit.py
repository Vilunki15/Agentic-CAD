"""Fonttihaku CadQuery-teksteille, sama malli toimii Windowsilla ja Linuxilla.

lib/fonts/-kansioon pudotettu .ttf voittaa järjestelmäfontit, jolloin geometria on
molemmilla koneilla sama.
"""
import pathlib

_FONTS = pathlib.Path(__file__).resolve().parent / "fonts"

_LIHAVAT = [
    "C:/Windows/Fonts/arialbd.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",   # Arialin metriikat
    "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]


_BOOKMAN = {   # Bookman Old Style Bold (Windows/Office) tai sen vapaa klooni URW Bookman (Linux)
    False: ["C:/Windows/Fonts/BOOKOSB.TTF",
            "/usr/share/fonts/opentype/urw-base35/URWBookman-Demi.otf",
            "/usr/share/fonts/type1/urw-base35/URWBookman-Demi.t1"],
    True: ["C:/Windows/Fonts/BOOKOSBI.TTF",
           "/usr/share/fonts/opentype/urw-base35/URWBookman-DemiItalic.otf",
           "/usr/share/fonts/type1/urw-base35/URWBookman-DemiItalic.t1"],
}


def bookman(kursiivi=False):
    """Lihava Bookman-serif (str, CadQueryn fontPath). lib/fonts/bookman[_kursiivi].ttf voittaa.

    Linuxilla URW Bookman tulee paketista fonts-urw-base35.
    """
    oma = _FONTS / ("bookman_kursiivi.ttf" if kursiivi else "bookman.ttf")
    for p in [oma, *map(pathlib.Path, _BOOKMAN[kursiivi])]:
        if p.exists():
            return str(p)
    raise FileNotFoundError("Bookman-fonttia ei löytynyt: apt install fonts-urw-base35 "
                            "tai pudota .ttf kansioon lib/fonts/")


def lihava_fontti():
    """Polku lihavaan sans-fonttiin (str, CadQueryn fontPath)."""
    omat = sorted(_FONTS.glob("*.ttf")) if _FONTS.exists() else []
    for p in [*omat, *map(pathlib.Path, _LIHAVAT)]:
        if p.exists():
            return str(p)
    raise FileNotFoundError("Lihavaa fonttia ei löytynyt; pudota .ttf kansioon lib/fonts/")
