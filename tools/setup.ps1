# Windows: install Git, OpenSCAD and Python 3.12 (winget), create the venv and install CadQuery.
# Run once after cloning:   powershell -ExecutionPolicy Bypass -File tools\setup.ps1
param([switch]$AllowOneDrive)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent

if (($root -like '*\OneDrive*') -and -not $AllowOneDrive) {
    Write-Host "This folder is inside OneDrive: $root" -ForegroundColor Yellow
    Write-Host "OneDrive would sync the 1.8 GB Python environment and every build, and its file locks"
    Write-Host "break builds. Move the folder out of OneDrive (e.g. $(Join-Path $HOME Agentic-CAD))"
    Write-Host "and run this again, or add -AllowOneDrive to continue anyway."
    exit 1
}
if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
    throw "winget is missing. Install 'App Installer' from the Microsoft Store and run this again."
}

Write-Host "== winget: Git, OpenSCAD, Python 3.12"
foreach ($id in 'Git.Git', 'OpenSCAD.OpenSCAD', 'Python.Python.3.12') {
    winget install --id $id -e --accept-source-agreements --accept-package-agreements
}

# Python 3.12 may be installed per user (winget default), for all users or from the Store.
$cands = @(
    (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'),
    (Join-Path $env:ProgramFiles 'Python312\python.exe')
)
foreach ($launcher in @((Join-Path $env:LOCALAPPDATA 'Programs\Python\Launcher\py.exe'),
                        (Join-Path $env:windir 'py.exe'))) {
    if (Test-Path $launcher) {
        $found = & $launcher -3.12 -c "import sys; print(sys.executable)" 2>$null
        if ($LASTEXITCODE -eq 0 -and $found) { $cands += $found.Trim() }
    }
}
$py = $cands | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
if (-not $py) { throw "Python 3.12 was not found after installing it. Open a new terminal and run this again." }
Write-Host "Python: $py"

Write-Host "== venv + CadQuery (about 1.8 GB)"
& $py -m venv (Join-Path $root '.venv')
$venvPy = Join-Path $root '.venv\Scripts\python.exe'
& $venvPy -m pip install --upgrade pip
& $venvPy -m pip install cadquery trimesh manifold3d
if ($LASTEXITCODE -ne 0) { throw "pip install failed (see above)" }

Write-Host "== PATH: add OpenSCAD for new terminals"
$p = [Environment]::GetEnvironmentVariable('Path', 'User')
if ($p -notlike '*OpenSCAD*') {
    [Environment]::SetEnvironmentVariable('Path', ($p.TrimEnd(';') + ';C:\Program Files\OpenSCAD'), 'User')
}

$git = Get-Command git -ErrorAction SilentlyContinue
if (-not $git) { $git = Get-Item (Join-Path $env:ProgramFiles 'Git\cmd\git.exe') -ErrorAction SilentlyContinue }
if ($git) {
    $gitExe = if ($git.Source) { $git.Source } else { $git.FullName }
    $name = & $gitExe -C $root config user.name
    if (-not $name) {
        Write-Host "== git: the agent commits every version of your models. Which name should the commits have?"
        try { $name = Read-Host "Name (a nickname is fine)" } catch { $name = $null }
        if ($name) {
            & $gitExe -C $root config user.name $name
            if (-not (& $gitExe -C $root config user.email)) { & $gitExe -C $root config user.email 'cad@localhost' }
        } else {
            Write-Host "Skipped. The agent asks for a name before the first commit."
        }
    }
}

Write-Host "== check"
& 'C:\Program Files\OpenSCAD\openscad.exe' --version
& $venvPy -c "import cadquery as cq, os; print('cadquery', cq.__version__, flush=True); os._exit(0)"
Write-Host "ok - try:  powershell -ExecutionPolicy Bypass -File tools\build.ps1 mounting_plate -Dxf"
