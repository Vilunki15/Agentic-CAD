"""Bambu Studio print profile (.3mf with settings + G-code) from a template project.

The template is a project the user saved once in Bambu Studio (lib/profiles/<x>_template.3mf)
with printer, filament and process tuned. For each model we swap the template's mesh for
the model's STL, keep every setting as is, and let the Bambu Studio CLI slice it:

    template.3mf + model.stl -> work/profile/in.3mf -> bambu-studio --slice -> export/<name>.3mf

Only single-object templates are supported (one object, one part).
"""
import json
import os
import pathlib
import re
import shutil
import struct
import subprocess
import sys
import time
import zipfile

MESH = "3D/Objects/object_3.model"


def find_bambu():
    cands = [os.environ.get("BAMBU_STUDIO"), shutil.which("bambu-studio")]
    if os.name == "nt":
        cands += [r"C:\Program Files\Bambu Studio\bambu-studio.exe"]
    elif sys.platform == "darwin":
        cands += ["/Applications/BambuStudio.app/Contents/MacOS/BambuStudio",
                  str(pathlib.Path.home() / "Applications/BambuStudio.app/Contents/MacOS/BambuStudio")]
    else:
        cands += ["/usr/bin/bambu-studio", "/opt/bambu-studio/bambu-studio",
                  str(pathlib.Path.home() / "Applications/BambuStudio.AppImage")]
    for c in cands:
        if c and pathlib.Path(c).exists():
            return c
    raise FileNotFoundError("Bambu Studio not found; set BAMBU_STUDIO=<path to executable>")


def read_stl(path):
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
    new, n = re.subn(r"<mesh>.*</mesh>", lambda _: mesh, template_xml, flags=re.S)
    if n != 1:
        raise ValueError("template must contain exactly one mesh")
    return new


def build_project(template, stl, name, target):
    """Write an unsliced project: template settings + this model's mesh, centred on the bed."""
    import numpy as np
    v, t = read_stl(stl)
    lo, hi = v.min(axis=0), v.max(axis=0)
    v = v - (lo + hi) / 2                 # mesh centred on its own origin, like Studio does
    half_z = (hi[2] - lo[2]) / 2

    with zipfile.ZipFile(template) as z:
        files = {i.filename: z.read(i.filename) for i in z.infolist()}
    conf = json.loads(files["Metadata/project_settings.config"])
    area = np.array([[float(c) for c in p.split("x")] for p in conf["printable_area"]])
    centre = (area.min(axis=0) + area.max(axis=0)) / 2
    size = hi - lo
    if size[0] > np.ptp(area[:, 0]) or size[1] > np.ptp(area[:, 1]):
        raise ValueError(f"{name}: {size[0]:.0f} x {size[1]:.0f} mm does not fit the bed")
    if size[2] > float(conf.get("printable_height", 1e9)):
        raise ValueError(f"{name}: height {size[2]:.0f} mm exceeds printable height")

    files[MESH] = mesh_xml(files[MESH].decode(), v, t).encode()

    model = files["3D/3dmodel.model"].decode()
    model = re.sub(r'(<item [^>]*transform=")([^"]*)(")',
                   lambda m: f'{m[1]}1 0 0 0 1 0 0 0 1 {centre[0]:g} {centre[1]:g} {half_z:g}{m[3]}', model)
    model = re.sub(r'(<metadata name="Title">)[^<]*(</metadata>)', rf"\g<1>{name}\g<2>", model)
    files["3D/3dmodel.model"] = model.encode()

    ms = files["Metadata/model_settings.config"].decode()
    ms = re.sub(r'(key="name" value=")[^"]*', rf"\g<1>{name}", ms)
    ms = re.sub(r'(key="source_file" value=")[^"]*', rf"\g<1>{pathlib.Path(stl).name}", ms)
    ms = re.sub(r'(key="source_offset_z" value=")[^"]*', rf"\g<1>{half_z:g}", ms)
    ms = re.sub(r'face_count="\d+"', f'face_count="{len(t)}"', ms)
    ms = re.sub(r'(<assemble_item object_id="\d+" instance_id="\d+" transform="1 0 0 0 1 0 0 0 1 0 0 )[^"]*',
                rf"\g<1>{half_z:g}", ms)
    files["Metadata/model_settings.config"] = ms.encode()

    if "Metadata/assembly_model.json" in files:
        am = json.loads(files["Metadata/assembly_model.json"])
        for node in am.get("nodes", []):
            node["name"] = name
            node["assemble_transform"][11] = float(half_z)
            for leaf in node.get("nodes", []):
                leaf["name"] = name
        files["Metadata/assembly_model.json"] = json.dumps(am, indent=2).encode()

    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for fname, data in files.items():
            if fname.endswith((".gcode", ".gcode.md5", ".png")):
                continue                  # G-code and thumbnails of the template model
            z.writestr(fname, data)
    return len(t)


def slice_(src, out, workdir, timeout=900):
    """Slice with the Bambu Studio CLI. The process may linger after writing its output
    (seen on Windows), so wait for result.json and then make sure it is gone."""
    result = workdir / "result.json"
    result.unlink(missing_ok=True)
    cmd = [find_bambu(), "--slice", "0", "--export-3mf", str(out), str(src)]
    p = subprocess.Popen(cmd, cwd=workdir, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    start = time.time()
    while p.poll() is None and not result.exists():
        if time.time() - start > timeout:
            p.kill()
            raise TimeoutError(f"Bambu Studio did not finish in {timeout} s")
        time.sleep(1)
    try:
        p.wait(timeout=20)
    except subprocess.TimeoutExpired:
        p.kill()
    if not result.exists():
        raise RuntimeError(f"Bambu Studio exited ({p.returncode}) without result.json")
    r = json.loads(result.read_text(encoding="utf-8"))
    if r.get("return_code") != 0 or not out.exists():
        raise RuntimeError(f"slice failed: {r.get('error_string')}")
    return r


def make_profile(template, stl, name, target, workdir):
    """template + STL -> sliced print profile at `target`. Returns a short summary line."""
    workdir.mkdir(parents=True, exist_ok=True)
    src, out = workdir / "in.3mf", workdir / "out.3mf"
    try:
        triangles = build_project(template, stl, name, src)
        r = slice_(src, out, workdir)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(out), target)
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
    plate = r["sliced_plates"][0]
    grams = sum(f.get("total_used_g", 0) for f in plate.get("filaments", []))
    hours = plate.get("total_predication", 0) / 3600
    warning = plate.get("warning_message") or ""
    return f"{triangles} tris, {grams:.0f} g, {hours:.1f} h" + (f", WARNING: {warning}" if warning else "")
