# Igloo short #16: final 1080x1920 render on the owner's Windows machine (Blender 5.2).
# Split render: this PC does frames 1..439 (part A), the cloud session does 440..878 (part B, pushed as
# render/igloo_final_b.mp4). Run from the repo root:
#     powershell -ExecutionPolicy Bypass -File render\igloo_final.ps1
# Resumable: run it again after a stop and it carries on from the first missing frame.
# Once part B is in the repo (git pull), running it again joins A + B and adds the soundtrack.
# Whole video on this PC instead:  ... -File render\igloo_final.ps1 -End 878
param(
    [string]$Blender = "C:\Program Files\Blender Foundation\Blender 5.2\blender.exe",
    [int]$Samples = 16,
    [int]$Start = 1,
    [int]$End = 439
)
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
$Frames = 878
$Out = "out\igloo\final"
$PartA = "out\igloo\igloo_final_a.mp4"
$PartB = "render\igloo_final_b.mp4"
$Mp4 = "out\igloo\igloo_final_1080.mp4"
New-Item -ItemType Directory -Force -Path $Out | Out-Null

# 1. frames (EEVEE, 100% = 1080x1920), resuming from the first missing one
$s = $Start
while ($s -le $End -and (Test-Path (Join-Path $Out ("{0:D4}.png" -f $s)))) { $s++ }
if ($s -le $End) {
    Write-Host "Rendering frames $s..$End"
    & $Blender -b -P scenes\igloo_style.py -- --scale 100 --samples $Samples --start $s --end $End --out $Out
    if ($LASTEXITCODE -ne 0) { throw "Blender stopped (exit $LASTEXITCODE): run this script again to resume" }
}

# 2. compose: captions, labels, grade (Blender's own Python + Pillow, and ffmpeg)
# From here on, native tools may write warnings to stderr; Windows PowerShell 5.1 turns those into
# terminating errors under "Stop", so check exit codes instead.
$ErrorActionPreference = "Continue"
$Py = Get-ChildItem (Split-Path $Blender) -Recurse -Filter python.exe | Where-Object { $_.FullName -match "\\python\\bin\\" } | Select-Object -First 1 -ExpandProperty FullName
& $Py -c "import PIL, numpy" 2>&1 | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Installing Pillow + numpy into Blender's Python"
    & $Py -m pip install --user pillow numpy
    if ($LASTEXITCODE -ne 0) { throw "pip install failed" }
}
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
    throw "ffmpeg not found: install it with  winget install Gyan.FFmpeg  then open a new PowerShell and run this script again"
}
& $Py -m toonreel.qa --frames $Out
if ($End -ge $Frames) {
    & $Py -m toonreel.compose_koi --frames $Out --meta assets\igloo\meta_style.json --words assets\igloo\words.json --audio assets\igloo\mix.wav --out $Mp4
    if ($LASTEXITCODE -ne 0) { throw "compose failed" }
    Write-Host "DONE -> $Mp4"
    exit 0
}
if (-not (Test-Path $PartA)) {
    & $Py -m toonreel.compose_koi --frames $Out --meta assets\igloo\meta_style.json --words assets\igloo\words.json --out $PartA
    if ($LASTEXITCODE -ne 0) { throw "compose failed" }
}

# 3. join with the cloud half and lay the full soundtrack under it (one continuous audio track: no seam)
if (-not (Test-Path $PartB)) {
    Write-Host "Part A ready ($PartA). Waiting for the cloud half: git pull, then run this script again."
    exit 0
}
ffmpeg -y -v error -i $PartA -i $PartB -i assets\igloo\mix.wav -filter_complex "[0:v][1:v]concat=n=2:v=1:a=0[v]" `
    -map "[v]" -map 2:a -c:v libx264 -preset slow -crf 17 -pix_fmt yuv420p -c:a aac -b:a 192k -shortest -movflags +faststart $Mp4
if ($LASTEXITCODE -ne 0) { throw "join failed" }
Write-Host "DONE -> $Mp4"
