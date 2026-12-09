# One-shot setup for Windows: creates a venv, installs vdl and its engine.
$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

if (-not (Test-Path ".venv")) {
    Write-Host "Creating virtual environment..." -ForegroundColor Cyan
    python -m venv .venv
}

Write-Host "Installing dependencies..." -ForegroundColor Cyan
& ".\.venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
& ".\.venv\Scripts\python.exe" -m pip install --quiet -e .

Write-Host ""
Write-Host "Done. Try it:" -ForegroundColor Green
Write-Host "  .\vdl.cmd https://youtu.be/VIDEO"
Write-Host ""
Write-Host "To get a global 'vdl' command, activate the venv first:" -ForegroundColor DarkGray
Write-Host "  .\.venv\Scripts\Activate.ps1"
