# One-click build script for Windows: creates dist/vdl.exe single-file executable
$ErrorActionPreference = "Stop"
Set-Location -LiteralPath $PSScriptRoot

if (-not (Test-Path ".venv")) {
    Write-Host "Creating virtual environment..." -ForegroundColor Cyan
    python -m venv .venv
    & ".\.venv\Scripts\python.exe" -m pip install --upgrade pip
    & ".\.venv\Scripts\python.exe" -m pip install -e .
}

Write-Host "Ensuring PyInstaller is installed..." -ForegroundColor Cyan
& ".\.venv\Scripts\python.exe" -m pip install pyinstaller --quiet

Write-Host "Building dist/vdl.exe..." -ForegroundColor Cyan
& ".\.venv\Scripts\pyinstaller.exe" --onefile --name vdl --clean --collect-all yt_dlp --collect-all imageio_ffmpeg vdl\__main__.py

Write-Host ""
Write-Host "Done! The single executable is ready at:" -ForegroundColor Green
Write-Host "  .\dist\vdl.exe" -ForegroundColor Yellow
