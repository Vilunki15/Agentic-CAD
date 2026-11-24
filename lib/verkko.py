"""Verkkomallit: valmiin STL:n muokkaus (lovet, reiät, lisäosat) manifold3d:llä.

OpenSCAD 2021.01:n CGAL kaatuu usein ladattuihin verkkoihin (degeneroituneet kolmiot),
ja CadQuery ei tee boolean-operaatioita verkoille. manifold3d tekee leikkaukset
sekunneissa ja tulos on aina vesitiivis, jos lähde on. Malli määrittelee
`verkko = verkoksi(...)` (trimesh.Trimesh), build.py kirjoittaa siitä STL:n.

Työtyyppi on manifold3d.Manifold; apurit palauttavat sen, ja `verkoksi` muuntaa
lopuksi trimeshiksi. Operaattorit: a - b leikkaa, a + b yhdistää, a ^ b leikkaus.
"""
import numpy as np
import trimesh
import manifold3d as mf


def manifoldiksi(t):
    """trimesh -> Manifold. Pysäyttää, jos verkko ei kelpaa (reikä, kääntynyt kolmio)."""
    m = mf.Manifold(mf.Mesh(vert_properties=np.asarray(t.vertices, dtype=np.float32),
                            tri_verts=np.asarray(t.faces, dtype=np.uint32)))
    if m.status() != mf.Error.NoError:
        raise ValueError(f"verkko ei kelpaa manifold3d:lle: {m.status()}")
    return m


def lue_stl(polku):
    """Lataa STL:n Manifoldiksi. Polku annetaan mallitiedostoon suhteutettuna (pathlib)."""
    return manifoldiksi(trimesh.load(str(polku), force="mesh"))


def verkoksi(m):
    """Manifold -> trimesh.Trimesh (build.py:n odottama tyyppi)."""
    mesh = m.to_mesh()
    return trimesh.Trimesh(np.asarray(mesh.vert_properties)[:, :3], np.asarray(mesh.tri_verts))


def laatikko(koko, nurkka=(0, 0, 0)):
    """Laatikko, jonka minimikulma on `nurkka` ja koko [x, y, z]."""
    return mf.Manifold.cube(koko).translate(list(nurkka))


def pyoristetty_laatikko(koko, r, nurkka=(0, 0, 0), akseli="z", n=48):
    """Laatikko, jonka `akseli`-suuntaiset särmät on pyöristetty säteellä r.

    koko = [x, y, z], nurkka = minimikulma. akseli "z": pyöristys xy-tasossa (kuten
    pyoristetty_levy), "x": pyöristys yz-tasossa (esim. seinämän lovi sivulta katsottuna).
    """
    koko = list(koko)
    j = {"x": [1, 2, 0], "y": [2, 0, 1], "z": [0, 1, 2]}[akseli]   # (leveys, korkeus, syvyys)
    w, h, d = koko[j[0]], koko[j[1]], koko[j[2]]
    prof = mf.CrossSection.square([w - 2 * r, h - 2 * r], center=True)
    prof = prof.offset(r, mf.JoinType.Round, circular_segments=n)
    laat = mf.Manifold.extrude(prof, d).translate([0, 0, -d / 2])  # keskitetty
    if akseli == "x":
        laat = laat.rotate([90, 0, 90])     # xy-profiili -> yz-taso, extrude x-suuntaan
    elif akseli == "y":
        laat = laat.rotate([90, 0, 0])      # xy-profiili -> xz-taso, extrude y-suuntaan
    keski = [nurkka[i] + koko[i] / 2 for i in range(3)]
    return laat.translate(keski)


def sylinteri(d, h, keski=(0, 0, 0), akseli="z", n=64):
    """Sylinteri, pohjan keskipiste `keski`, kasvaa +akseli-suuntaan."""
    s = mf.Manifold.cylinder(h, d / 2, d / 2, n)
    if akseli == "x":
        s = s.rotate([0, 90, 0])
    elif akseli == "y":
        s = s.rotate([-90, 0, 0])
    return s.translate(list(keski))


def nurkkaan(m, nurkka=(0, 0, 0)):
    """Siirtää kappaleen niin, että sen rajalaatikon minimikulma on `nurkka`.

    Ladatut STL:t ovat usein mielivaltaisessa origossa; tällä saman kappaleen eri
    versiot saa samaan kehykseen, jolloin leikkausten mitat ovat yhteisiä.
    """
    mini = np.array(m.bounding_box()[:3], dtype=float)   # (xmin, ymin, zmin, xmax, ymax, zmax)
    return m.translate(list(np.array(nurkka, dtype=float) - mini))
