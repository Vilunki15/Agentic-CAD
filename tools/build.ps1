# Windows wrapper for tools/build.py (see that file for the full description).
#   tools\build.ps1 <name> [-Test] [-Export] [-Dxf] [-Profile [-Template <t>]] [-Part <part>] [-Source py|scad]
# The old Finnish parameter names (-Testi, -Osa, -Lahde, -Profiili, -Pohja) still work.
param(
    [Parameter(Mandatory = $true, Position = 0)][Alias('Nimi')][string]$Name,
    [switch]$Export,
    [Alias('Testi')][switch]$Test,
    [switch]$Dxf,
    [Alias('Profiili')][switch]$Profile,
    [Alias('Pohja')][string]$Template,
    [Alias('Osa')][string]$Part,
    [Alias('Lahde')][ValidateSet('py', 'scad')][string]$Source
)
$root = Split-Path $PSScriptRoot -Parent
$py = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $py)) { $py = 'python' }   # .scad models work without the venv

$flags = @()
if ($Test)    { $flags += '--test' }
if ($Export)  { $flags += '--export' }
if ($Dxf)     { $flags += '--dxf' }
if ($Profile) { $flags += '--profile'; if ($Template) { $flags += $Template } }
if ($Part)    { $flags += @('--part', $Part) }
if ($Source)  { $flags += @('--source', $Source) }

# Native stderr becomes ErrorRecords in PS 5.1; print everything as text and trust the exit code.
$ErrorActionPreference = 'Continue'
& $py (Join-Path $PSScriptRoot 'build.py') $Name @flags 2>&1 | ForEach-Object { [string]$_ }
exit $LASTEXITCODE
