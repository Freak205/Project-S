$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

$python312 = $null
if (Get-Command py -ErrorAction SilentlyContinue) {
    $candidate = & py -3.12 -c "import sys; print(sys.executable)" 2>$null
    if ($LASTEXITCODE -eq 0 -and $candidate) {
        $python312 = $candidate.Trim()
    }
}

if (-not $python312) {
    $localPython = Join-Path $env:LocalAppData "Programs\Python\Python312\python.exe"
    if (Test-Path -LiteralPath $localPython) {
        $python312 = $localPython
    }
}

if (-not $python312) {
    throw "64-bit Python 3.12 was not found. Install Python 3.12 and run setup.ps1 again."
}

if (-not (Test-Path -LiteralPath ".venv")) {
    & $python312 -m venv .venv
}

& .\.venv\Scripts\python.exe -m pip install --upgrade pip
& .\.venv\Scripts\python.exe -m pip install -e ".[dev]"

New-Item -ItemType Directory -Force -Path "models" | Out-Null
$modelPath = Join-Path $PSScriptRoot "models\hand_landmarker.task"
if (-not (Test-Path -LiteralPath $modelPath)) {
    $modelUrl = "https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task"
    Invoke-WebRequest -Uri $modelUrl -OutFile $modelPath
}

Write-Host "Project Steer setup completed."
Write-Host "First run the safe preview: .\run-preview.ps1"
