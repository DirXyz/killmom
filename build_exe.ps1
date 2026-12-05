$ErrorActionPreference = "Stop"
Write-Host "Building standalone Windows executable KillMom.exe..." -ForegroundColor Cyan

python -m PyInstaller `
  --noconfirm `
  --clean `
  --onefile `
  --noconsole `
  --name KillMom `
  --icon "web/assets/icon.ico" `
  --add-data "web;web" `
  main.py

if (Test-Path ".\dist\KillMom.exe") {
  $sizeMb = [math]::Round((Get-Item ".\dist\KillMom.exe").Length / 1MB, 2)
  Write-Host "Build succeeded: dist\KillMom.exe ($sizeMb MB)" -ForegroundColor Green
} else {
  Write-Error "Build failed: dist\KillMom.exe not found."
}
