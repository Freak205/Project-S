$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot
& .\.venv\Scripts\python.exe -m project_steer.app --profile ".\profiles\asphalt_legends.json" @args
