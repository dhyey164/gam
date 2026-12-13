# Igloo short #16: final 1080x1920 render on the owner's Windows machine (Blender 5.2).
# Run from the repo root:   powershell -ExecutionPolicy Bypass -File render\igloo_final.ps1
# Resumable: run it again after a stop and it carries on from the first missing frame.
param(
    [string]$Blender = "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe",
    [int]$Samples = 16
)
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$Frames = 878
$Out = "out\igloo\final"
$Mp4 = "out\igloo\igloo_final_1080.mp4"
New-Item -ItemType Directory -Force -Path $Out | Out-Null

# 1. frames (EEVEE, 100% = 1080x1920), resuming from the first missing one
$s = 1
while ($s -le $Frames -and (Test-Path (Join-Path $Out ("{0:D4}.png" -f $s)))) { $s++ }
if ($s -le $Frames) {
    Write-Host "Rendering frames $s..$Frames"
    & $Blender -b -P scenes\igloo_style.py -- --scale 100 --samples $Samples --start $s --end $Frames --out $Out
    if ($LASTEXITCODE -ne 0) { throw "Blender stopped (exit $LASTEXITCODE): run this script again to resume" }
}

# 2. compose: captions, labels, grade, voice + music -> mp4 (Blender's own Python + Pillow, and ffmpeg)
$Py = Get-ChildItem (Split-Path $Blender) -Recurse -Filter python.exe | Where-Object { $_.FullName -match "\\python\\bin\\" } | Select-Object -First 1 -ExpandProperty FullName
& $Py -c "import PIL, numpy" 2>$null
if ($LASTEXITCODE -ne 0) { & $Py -m pip install --user pillow numpy }
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
    throw "ffmpeg not found: install it with  winget install Gyan.FFmpeg  then open a new PowerShell and run this script again"
}
& $Py -m toonreel.compose_koi --frames $Out --meta assets\igloo\meta_style.json --words assets\igloo\words.json --audio assets\igloo\mix.wav --out $Mp4
if ($LASTEXITCODE -ne 0) { throw "compose failed" }

# 3. frame QA: lists any frame-to-frame pop for a look
& $Py -m toonreel.qa --frames $Out
Write-Host "DONE -> $Mp4"
