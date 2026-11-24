# Windows wrapper for tools/build.py (see that file for the full description).
#   tools\build.ps1 <nimi> [-Testi] [-Export] [-Dxf] [-Profiili [<pohja>]] [-Osa <osa>]
param(
    [Parameter(Mandatory = $true, Position = 0)][string]$Nimi,
    [switch]$Export,
    [switch]$Testi,
    [switch]$Dxf,
    [switch]$Profiili,
    [string]$Pohja,
    [string]$Osa,
    [ValidateSet('py', 'scad')][string]$Lahde
)
$root = Split-Path $PSScriptRoot -Parent
$py = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $py)) { $py = 'python' }   # .scad models work without the venv

$flags = @()
if ($Testi)  { $flags += '--testi' }
if ($Export) { $flags += '--export' }
if ($Dxf)    { $flags += '--dxf' }
if ($Profiili) { $flags += '--profiili'; if ($Pohja) { $flags += $Pohja } }
if ($Osa)    { $flags += @('--osa', $Osa) }
if ($Lahde)  { $flags += @('--lahde', $Lahde) }

# Native stderr becomes ErrorRecords in PS 5.1; print everything as text and trust the exit code.
$ErrorActionPreference = 'Continue'
& $py (Join-Path $PSScriptRoot 'build.py') $Nimi @flags 2>&1 | ForEach-Object { [string]$_ }
exit $LASTEXITCODE
