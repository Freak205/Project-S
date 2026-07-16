$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
& .\.venv\Scripts\python.exe -m project_steer.app --preview-only --profile ".\profiles\asphalt_legends.json" @args
