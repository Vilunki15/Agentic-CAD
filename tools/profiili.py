"""Bambu Studio print profile (.3mf with settings + G-code) from a template project.

The template is a project the user saved once in Bambu Studio (lib/profiilit/<x>_pohja.3mf)
with printer, filament and process tuned. For each model we swap the template's mesh for
the model's STL, keep every setting as is, and let the Bambu Studio CLI slice it:

    template.3mf + model.stl -> work/profiili/in.3mf -> bambu-studio --slice -> export/<nimi>.3mf

Only single-object templates are supported (one object, one part).
"""
import json
import os
import pathlib
import re
import shutil
import struct
import subprocess
import time
import zipfile

MESH = "3D/Objects/object_3.model"


def find_bambu():
    cands = [os.environ.get("BAMBU_STUDIO"), shutil.which("bambu-studio")]
    if os.name == "nt":
        cands += [r"C:\Program Files\Bambu Studio\bambu-studio.exe"]
    else:
        cands += ["/usr/bin/bambu-studio", "/opt/bambu-studio/bambu-studio",
                  str(pathlib.Path.home() / "Applications/BambuStudio.AppImage")]
    for c in cands:
        if c and pathlib.Path(c).exists():
            return c
    raise FileNotFoundError("Bambu Studio not found; set BAMBU_STUDIO=<path to executable>")


def lue_stl(path):
    """STL (binary or ASCII) -> (unique vertices Nx3, triangles Mx3) as numpy arrays."""
    import numpy as np
    data = pathlib.Path(path).read_bytes()
    n = struct.unpack_from("<I", data, 80)[0] if len(data) >= 84 else 0
    if len(data) == 84 + 50 * n:
        rec = np.frombuffer(data, dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)),
                                                   ("a", "<u2")]), count=n, offset=84)
        tri = rec["v"].astype(np.float64)
    else:
        nums = re.findall(rb"vertex\s+(\S+)\s+(\S+)\s+(\S+)", data)
        tri = np.array(nums, dtype=np.float64).reshape(-1, 3, 3)
    v, idx = np.unique(tri.reshape(-1, 3).round(5), axis=0, return_inverse=True)
    return v, idx.reshape(-1, 3)


def mesh_xml(template_xml, v, t):
    """Replace the <mesh> of the template object file with the given mesh."""
    verts = "".join(f'     <vertex x="{x:.6g}" y="{y:.6g}" z="{z:.6g}"/>\n' for x, y, z in v)
    tris = "".join(f'     <triangle v1="{a}" v2="{b}" v3="{c}"/>\n' for a, b, c in t)
    mesh = f"<mesh>\n    <vertices>\n{verts}    </vertices>\n    <triangles>\n{tris}    </triangles>\n   </mesh>"
    uusi, n = re.subn(r"<mesh>.*</mesh>", lambda _: mesh, template_xml, flags=re.S)
    if n != 1:
        raise ValueError("template must contain exactly one mesh")
    return uusi


def rakenna(pohja, stl, nimi, kohde):
    """Write an unsliced project: template settings + this model's mesh, centred on the bed."""
    import numpy as np
    v, t = lue_stl(stl)
    lo, hi = v.min(axis=0), v.max(axis=0)
    v = v - (lo + hi) / 2                 # mesh centred on its own origin, like Studio does
    puoli_z = (hi[2] - lo[2]) / 2

    with zipfile.ZipFile(pohja) as z:
        osat = {i.filename: z.read(i.filename) for i in z.infolist()}
    conf = json.loads(osat["Metadata/project_settings.config"])
    alue = np.array([[float(c) for c in p.split("x")] for p in conf["printable_area"]])
    keski = (alue.min(axis=0) + alue.max(axis=0)) / 2
    koko = hi - lo
    if koko[0] > np.ptp(alue[:, 0]) or koko[1] > np.ptp(alue[:, 1]):
        raise ValueError(f"{nimi}: {koko[0]:.0f} x {koko[1]:.0f} mm does not fit the bed")
    if koko[2] > float(conf.get("printable_height", 1e9)):
        raise ValueError(f"{nimi}: height {koko[2]:.0f} mm exceeds printable height")

    osat[MESH] = mesh_xml(osat[MESH].decode(), v, t).encode()

    malli = osat["3D/3dmodel.model"].decode()
    malli = re.sub(r'(<item [^>]*transform=")([^"]*)(")',
                   lambda m: f'{m[1]}1 0 0 0 1 0 0 0 1 {keski[0]:g} {keski[1]:g} {puoli_z:g}{m[3]}', malli)
    malli = re.sub(r'(<metadata name="Title">)[^<]*(</metadata>)', rf"\g<1>{nimi}\g<2>", malli)
    osat["3D/3dmodel.model"] = malli.encode()

    ms = osat["Metadata/model_settings.config"].decode()
    ms = re.sub(r'(key="name" value=")[^"]*', rf"\g<1>{nimi}", ms)
    ms = re.sub(r'(key="source_file" value=")[^"]*', rf"\g<1>{pathlib.Path(stl).name}", ms)
    ms = re.sub(r'(key="source_offset_z" value=")[^"]*', rf"\g<1>{puoli_z:g}", ms)
    ms = re.sub(r'face_count="\d+"', f'face_count="{len(t)}"', ms)
    ms = re.sub(r'(<assemble_item object_id="\d+" instance_id="\d+" transform="1 0 0 0 1 0 0 0 1 0 0 )[^"]*',
                rf"\g<1>{puoli_z:g}", ms)
    osat["Metadata/model_settings.config"] = ms.encode()

    if "Metadata/assembly_model.json" in osat:
        am = json.loads(osat["Metadata/assembly_model.json"])
        for node in am.get("nodes", []):
            node["name"] = nimi
            node["assemble_transform"][11] = float(puoli_z)
            for leaf in node.get("nodes", []):
                leaf["name"] = nimi
        osat["Metadata/assembly_model.json"] = json.dumps(am, indent=2).encode()

    kohde.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(kohde, "w", zipfile.ZIP_DEFLATED) as z:
        for nimi_z, data in osat.items():
            if nimi_z.endswith((".gcode", ".gcode.md5", ".png")):
                continue                  # G-code and thumbnails of the template model
            z.writestr(nimi_z, data)
    return len(t)


def slice_(src, out, workdir, aikaraja=900):
    """Slice with the Bambu Studio CLI. The process may linger after writing its output
    (seen on Windows), so wait for result.json and then make sure it is gone."""
    tulos = workdir / "result.json"
    tulos.unlink(missing_ok=True)
    cmd = [find_bambu(), "--slice", "0", "--export-3mf", str(out), str(src)]
    p = subprocess.Popen(cmd, cwd=workdir, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    alku = time.time()
    while p.poll() is None and not tulos.exists():
        if time.time() - alku > aikaraja:
            p.kill()
            raise TimeoutError(f"Bambu Studio did not finish in {aikaraja} s")
        time.sleep(1)
    try:
        p.wait(timeout=20)
    except subprocess.TimeoutExpired:
        p.kill()
    if not tulos.exists():
        raise RuntimeError(f"Bambu Studio exited ({p.returncode}) without result.json")
    r = json.loads(tulos.read_text(encoding="utf-8"))
    if r.get("return_code") != 0 or not out.exists():
        raise RuntimeError(f"slice failed: {r.get('error_string')}")
    return r


def tee_profiili(pohja, stl, nimi, kohde, workdir):
    """template + STL -> sliced print profile at `kohde`. Returns a short summary line."""
    workdir.mkdir(parents=True, exist_ok=True)
    src, out = workdir / "in.3mf", workdir / "out.3mf"
    try:
        kolmiot = rakenna(pohja, stl, nimi, src)
        r = slice_(src, out, workdir)
        kohde.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(out), kohde)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    levy = r["sliced_plates"][0]
    grammat = sum(f.get("total_used_g", 0) for f in levy.get("filaments", []))
    aika = levy.get("total_predication", 0) / 3600
    varoitus = levy.get("warning_message") or ""
    return f"{kolmiot} tris, {grammat:.0f} g, {aika:.1f} h" + (f", WARNING: {varoitus}" if varoitus else "")
