"""Väritetty STEP -> Bambu Studio -3MF, jossa tahkovärit ovat valmiina maalauksena (paint_color).

Bambu Studio ei lue STEPin tai STL:n värejä, mutta sen 3MF-projektissa jokaisella kolmiolla
voi olla `paint_color`-attribuutti (sama koodaus kuin PrusaSlicerin mmu_segmentation).
Tämä työkalu tesselloi STEPin tahkoittain, antaa kunkin väritetyn tahkon kolmioille
värin mukaisen filamenttinumeron ja kirjoittaa 3MF:n pohjaprojektin (printteri-, filamentti-
ja prosessiasetukset) päälle. Tulos avautuu Bambu Studiossa yhtenä objektina, jossa maalaus
on valmiina, kuin se olisi maalattu käsin.

    python tools/maalaus3mf.py ref/vasen.step ref/pohja.3mf work/vasen.3mf [--alas|--ylos|--paikallaan]
           [--max-ala 5000] [--vari ffffff=2 ...] [--kuvat work/maalaus]

Värit kuvataan pohjan `filament_colour`-listaan lähimmän värin mukaan (1-pohjainen numero);
kappaleen oma väri (ei tahkoväriä) jää oletusfilamentiksi 1. `--vari` ylikirjoittaa.
`--max-ala` jättää sitä isommat väritetyt tahkot maalaamatta (CAD:ssa vahingossa väritetty
koko kylki). `--alas` (oletus) kääntää kappaleen niin, että maalattujen tahkojen keskinormaali
osoittaa alustaan, jolloin värit tulevat ensimmäisiin kerroksiin kuten toimitetussa pohjassa.

Koodaus (TriangleSelector::serialize): kolmion merkkijono luetaan viimeisestä merkistä
alkaen heksanibbleinä, bitit LSB ensin: 2 bittiä jako (0 = ei jaettu), 2 bittiä tila;
tila 3 tarkoittaa "3 + seuraavat 4 bittiä". Tila n = filamentti n. Siis 1->"4", 2->"8",
3->"0C", 4->"1C", 5->"2C".
"""
import argparse
import json
import os
import pathlib
import re
import sys
import zipfile

import numpy as np


def koodaa_tila(tila):
    """Filamenttinumero -> paint_color-merkkijono (jakamaton kolmio)."""
    if tila <= 0:
        return ""
    if tila < 3:
        return f"{tila << 2:X}"
    return f"{tila - 3:X}C"


def lue_step(polku, poikkeama=0.05, kulma=0.3):
    """STEP -> (V, T, tahko_id per kolmio, tahkot: [(rgb|None, ala)], kappaleen väri)."""
    from OCP.BRep import BRep_Tool
    from OCP.BRepGProp import BRepGProp
    from OCP.BRepMesh import BRepMesh_IncrementalMesh
    from OCP.GProp import GProp_GProps
    from OCP.Quantity import Quantity_Color
    from OCP.STEPCAFControl import STEPCAFControl_Reader
    from OCP.TCollection import TCollection_ExtendedString
    from OCP.TDF import TDF_LabelSequence
    from OCP.TDocStd import TDocStd_Document
    from OCP.TopAbs import TopAbs_FACE
    from OCP.TopExp import TopExp_Explorer
    from OCP.TopLoc import TopLoc_Location
    from OCP.TopoDS import TopoDS
    from OCP.XCAFDoc import XCAFDoc_ColorType, XCAFDoc_DocumentTool

    doc = TDocStd_Document(TCollection_ExtendedString("doc"))
    r = STEPCAFControl_Reader()
    r.SetColorMode(True)
    if r.ReadFile(str(polku)) != 1:
        raise RuntimeError(f"STEPin luku epäonnistui: {polku}")
    r.Transfer(doc)
    st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
    ct = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
    labels = TDF_LabelSequence()
    st.GetFreeShapes(labels)
    if labels.Length() != 1:
        raise RuntimeError(f"odotettiin yhtä kappaletta, STEPissä on {labels.Length()}")
    shape = st.GetShape_s(labels.Value(1))
    BRepMesh_IncrementalMesh(shape, poikkeama, False, kulma, True)

    c = Quantity_Color()

    def vari(s):
        for t in (XCAFDoc_ColorType.XCAFDoc_ColorSurf, XCAFDoc_ColorType.XCAFDoc_ColorGen):
            if ct.GetColor(s, t, c):
                return (round(c.Red(), 3), round(c.Green(), 3), round(c.Blue(), 3))
        return None

    V, T, tahko_id, tahkot = [], [], [], []
    ex = TopExp_Explorer(shape, TopAbs_FACE)
    while ex.More():
        f = TopoDS.Face_s(ex.Current())
        ex.Next()
        gp = GProp_GProps()
        BRepGProp.SurfaceProperties_s(f, gp)
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(f, loc)
        if tri is None:
            continue
        trsf = loc.Transformation()
        off = len(V)
        for i in range(1, tri.NbNodes() + 1):
            p = tri.Node(i).Transformed(trsf)
            V.append((p.X(), p.Y(), p.Z()))
        kaanteinen = f.Orientation().name == "TopAbs_REVERSED"
        for i in range(1, tri.NbTriangles() + 1):
            a, b, d = tri.Triangle(i).Get()
            if kaanteinen:
                T.append((a - 1 + off, d - 1 + off, b - 1 + off))
            else:
                T.append((a - 1 + off, b - 1 + off, d - 1 + off))
            tahko_id.append(len(tahkot))
        tahkot.append((vari(f), gp.Mass()))
    return np.array(V), np.array(T), np.array(tahko_id), tahkot, vari(shape)


def siisti_verkko(V, T, tilat):
    """Yhdistä tahkojen rajoilla toistuvat pisteet, pudota degeneroituneet kolmiot,
    käännä normaalit ulospäin. Palauttaa (V, T, tilat) ja tarkistaa vesitiiviyden."""
    import trimesh
    m = trimesh.Trimesh(V, T, process=False)
    m.merge_vertices(merge_tex=True, merge_norm=True)
    ok = m.nondegenerate_faces()
    tilat = tilat[ok]
    m.update_faces(ok)
    m.remove_unreferenced_vertices()
    if not m.is_watertight:
        raise RuntimeError("tesselloitu verkko ei ole vesitiivis: nosta --poikkeama tai korjaa STEP")
    if m.volume < 0:
        m.invert()
    return np.asarray(m.vertices), np.asarray(m.faces), tilat


def kierto_normaalista(n, kohde):
    """Rotaatiomatriisi, joka vie yksikkövektorin n yksikkövektoriksi kohde (Rodrigues)."""
    n, kohde = n / np.linalg.norm(n), kohde / np.linalg.norm(kohde)
    v = np.cross(n, kohde)
    s, cth = np.linalg.norm(v), float(np.dot(n, kohde))
    if s < 1e-9:
        if cth > 0:
            return np.eye(3)
        # vastakkaiset: 180 astetta jonkin kohtisuoran akselin ympäri
        a = np.cross(n, [1, 0, 0]) if abs(n[0]) < 0.9 else np.cross(n, [0, 1, 0])
        a /= np.linalg.norm(a)
        return 2 * np.outer(a, a) - np.eye(3)
    K = np.array([[0, -v[2], v[1]], [v[2], 0, -v[0]], [-v[1], v[0], 0]])
    return np.eye(3) + K + K @ K * ((1 - cth) / s ** 2)


def lahin_filamentti(rgb, filamentit):
    """rgb (0..1) -> 1-pohjainen indeksi pohjan filament_colour-listaan."""
    f = np.array([[int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)] for h in filamentit])
    return int(np.argmin(((f - np.array(rgb)) ** 2).sum(axis=1))) + 1


def heksa(rgb):
    return "".join(f"{int(round(x * 255)):02x}" for x in rgb)


def mesh_xml(V, T, tilat):
    verts = "".join(f'     <vertex x="{x:.6g}" y="{y:.6g}" z="{z:.6g}"/>\n' for x, y, z in V)
    rivit = []
    for (a, b, c), t in zip(T, tilat):
        maali = f' paint_color="{koodaa_tila(t)}"' if t else ""
        rivit.append(f'     <triangle v1="{a}" v2="{b}" v3="{c}"{maali}/>\n')
    tris = "".join(rivit)
    return f"<mesh>\n    <vertices>\n{verts}    </vertices>\n    <triangles>\n{tris}    </triangles>\n   </mesh>"


def kirjoita_3mf(pohja, kohde, nimi, V, T, tilat):
    """Pohjaprojektin asetukset + tämä verkko (origokeskinen) -> kohde.3mf."""
    with zipfile.ZipFile(pohja) as z:
        osat = {i.filename: z.read(i.filename) for i in z.infolist()}
    malli = osat["3D/3dmodel.model"].decode()
    polut = re.findall(r'<component p:path="([^"]+)"', malli)
    if len(polut) != 1:
        raise ValueError(f"pohjassa pitää olla täsmälleen yksi objekti, löytyi {len(polut)}")
    mesh_polku = polut[0].lstrip("/")
    conf = json.loads(osat["Metadata/project_settings.config"])
    alue = np.array([[float(c) for c in p.split("x")] for p in conf["printable_area"]])
    keski = (alue.min(axis=0) + alue.max(axis=0)) / 2
    koko = V.max(axis=0) - V.min(axis=0)
    if koko[0] > np.ptp(alue[:, 0]) or koko[1] > np.ptp(alue[:, 1]):
        raise ValueError(f"{koko[0]:.0f} x {koko[1]:.0f} mm ei mahdu alustalle")
    puoli_z = koko[2] / 2

    osat[mesh_polku] = re.sub(r"<mesh>.*</mesh>", lambda _: mesh_xml(V, T, tilat),
                              osat[mesh_polku].decode(), flags=re.S).encode()
    malli = re.sub(r'(<item [^>]*transform=")([^"]*)(")',
                   lambda m: f'{m[1]}1 0 0 0 1 0 0 0 1 {keski[0]:g} {keski[1]:g} {puoli_z:g}{m[3]}', malli)
    malli = re.sub(r'(<metadata name="Title">)[^<]*(</metadata>)', rf"\g<1>{nimi}\g<2>", malli)
    osat["3D/3dmodel.model"] = malli.encode()

    ms = osat["Metadata/model_settings.config"].decode()
    ms = re.sub(r'(key="name" value=")[^"]*', rf"\g<1>{nimi}", ms)
    ms = re.sub(r'(key="source_file" value=")[^"]*', rf"\g<1>{nimi}.step", ms)
    for akseli, arvo in zip("xyz", (koko[0] / 2, koko[1] / 2, puoli_z)):
        ms = re.sub(rf'(key="source_offset_{akseli}" value=")[^"]*', rf"\g<1>{arvo:g}", ms)
    ms = re.sub(r'(<assemble_item [^>]*transform=")[^"]*', rf"\g<1>1 0 0 0 1 0 0 0 1 0 0 {puoli_z:g}", ms)
    osat["Metadata/model_settings.config"] = ms.encode()

    kohde.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(kohde, "w", zipfile.ZIP_DEFLATED) as z:
        for nimi_z, data in osat.items():
            if nimi_z.endswith((".gcode", ".gcode.md5", ".png")):
                continue  # pohjan G-code ja kansikuvat; Studio tekee uudet
            z.writestr(nimi_z, data)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", type=pathlib.Path)
    ap.add_argument("pohja", type=pathlib.Path, help="Bambu Studio -projekti (.3mf), jonka asetukset peritään")
    ap.add_argument("kohde", type=pathlib.Path)
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--alas", action="store_true", help="maalattu pinta alustaa vasten (oletus)")
    g.add_argument("--ylos", action="store_true", help="maalattu pinta ylöspäin")
    g.add_argument("--paikallaan", action="store_true", help="älä käännä, vain keskitä")
    ap.add_argument("--max-ala", type=float, default=None,
                    help="tätä isommat väritetyt tahkot jätetään maalaamatta (mm2)")
    ap.add_argument("--vari", action="append", default=[], metavar="RRGGBB=N", help="pakota väri filamenttiin N")
    ap.add_argument("--poikkeama", type=float, default=0.05, help="tessellointitarkkuus mm")
    ap.add_argument("--kuvat", type=pathlib.Path, help="kirjoita tilakohtaiset STL:t tähän kansioon esikatselua varten")
    a = ap.parse_args()

    V, T, tahko_id, tahkot, runko = lue_step(a.step, a.poikkeama)
    with zipfile.ZipFile(a.pohja) as z:
        filamentit = json.loads(z.read("Metadata/project_settings.config"))["filament_colour"]
    pakotus = {k.lower().lstrip("#"): int(v) for k, v in (s.split("=") for s in a.vari)}

    kartta = {}
    for rgb, _ in tahkot:
        if rgb is None or rgb in kartta:
            continue
        kartta[rgb] = pakotus.get(heksa(rgb), lahin_filamentti(rgb, filamentit))
    print(f"kappaleen väri {runko} -> filamentti 1 ({filamentit[0]})")
    for rgb, n in kartta.items():
        print(f"tahkoväri #{heksa(rgb)} -> filamentti {n} ({filamentit[n - 1]})")

    tila_tahko = np.zeros(len(tahkot), dtype=int)
    for i, (rgb, ala) in enumerate(tahkot):
        if rgb is None:
            continue
        if a.max_ala is not None and ala > a.max_ala:
            print(f"ohitetaan väritetty tahko #{heksa(rgb)} {ala:.0f} mm2 (> --max-ala {a.max_ala:g})")
            continue
        tila_tahko[i] = kartta[rgb]
    tilat = tila_tahko[tahko_id]
    V, T, tilat = siisti_verkko(V, T, tilat)

    if not a.paikallaan:
        maalatut = tilat > 0
        if not maalatut.any():
            raise RuntimeError("ei maalattuja tahkoja")
        e1 = V[T[maalatut, 1]] - V[T[maalatut, 0]]
        e2 = V[T[maalatut, 2]] - V[T[maalatut, 0]]
        n = np.cross(e1, e2).sum(axis=0)  # pinta-alapainotettu keskinormaali
        R = kierto_normaalista(n, np.array([0, 0, 1.0 if a.ylos else -1.0]))
        V = V @ R.T
    V = V - (V.min(axis=0) + V.max(axis=0)) / 2

    nimi = a.kohde.stem
    kirjoita_3mf(a.pohja, a.kohde, nimi, V, T, tilat)
    koko = V.max(axis=0) - V.min(axis=0)
    print(f"{a.kohde}: {len(T)} kolmiota, {int((tilat > 0).sum())} maalattua, "
          f"koko {koko[0]:.1f} x {koko[1]:.1f} x {koko[2]:.1f} mm")
    for t in sorted(set(tilat.tolist())):
        if t:
            print(f"   filamentti {t}: {int((tilat == t).sum())} kolmiota, paint_color=\"{koodaa_tila(t)}\"")

    if a.kuvat:
        import trimesh
        a.kuvat.mkdir(parents=True, exist_ok=True)
        for t in sorted(set(tilat.tolist())):
            trimesh.Trimesh(V, T[tilat == t], process=False).export(a.kuvat / f"{nimi}_tila{t}.stl")
    sys.stdout.flush()
    os._exit(0)  # OCP kaataa tulkin lopussa Windowsissa


if __name__ == "__main__":
    main()
