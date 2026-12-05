# Windows: install OpenSCAD and Python 3.12 (winget), create the venv and install CadQuery.
# Run once after cloning:   powershell -ExecutionPolicy Bypass -File tools\setup.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent

Write-Host "== winget: OpenSCAD + Python 3.12"
winget install --id OpenSCAD.OpenSCAD -e --accept-source-agreements --accept-package-agreements
winget install --id Python.Python.3.12 -e --accept-source-agreements --accept-package-agreements

$py = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'
if (-not (Test-Path $py)) { throw "Python 3.12 not found at $py" }

Write-Host "== venv + CadQuery"
& $py -m venv (Join-Path $root '.venv')
$venvPy = Join-Path $root '.venv\Scripts\python.exe'
& $venvPy -m pip install --upgrade pip
& $venvPy -m pip install cadquery trimesh manifold3d

Write-Host "== PATH: add OpenSCAD for new terminals"
$p = [Environment]::GetEnvironmentVariable('Path', 'User')
if ($p -notlike '*OpenSCAD*') {
    [Environment]::SetEnvironmentVariable('Path', ($p.TrimEnd(';') + ';C:\Program Files\OpenSCAD'), 'User')
}

Write-Host "== check"
& 'C:\Program Files\OpenSCAD\openscad.exe' --version
& $venvPy -c "import cadquery as cq, os; print('cadquery', cq.__version__, flush=True); os._exit(0)"
Write-Host "ok - try:  tools\build.ps1 mounting_plate -Dxf"
