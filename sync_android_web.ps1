$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$SrcWeb = Join-Path $RootDir "web"
$DstStatic = Join-Path $RootDir "android\app\src\main\assets\static"

if (-not (Test-Path $SrcWeb)) {
    throw "Source web directory not found: $SrcWeb"
}

if (Test-Path $DstStatic) {
    Remove-Item -Path $DstStatic -Recurse -Force
}

New-Item -ItemType Directory -Path $DstStatic -Force | Out-Null
Copy-Item -Path (Join-Path $SrcWeb "*") -Destination $DstStatic -Recurse -Force

Write-Host "Synced web/ -> $DstStatic successfully."
