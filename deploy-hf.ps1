# Helper script to deploy backend/ to a Hugging Face Docker Space
param(
    [Parameter(Mandatory = $true)]
    [string]$SpaceUrl
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $Root "backend"
$TempDir = Join-Path $env:TEMP "hf-space-deploy"
$GitExe = "C:\Users\Dzaki Riva Susilo\AppData\Local\Programs\MinGit\cmd\git.exe"
if (-not (Test-Path $GitExe)) { $GitExe = "git" }

if (Test-Path $TempDir) {
    Remove-Item -Recurse -Force $TempDir
}

Write-Host "Cloning Hugging Face Space: $SpaceUrl ..." -ForegroundColor Cyan
& $GitExe clone $SpaceUrl $TempDir

# Copy backend files while preserving Space's README.md YAML header
Copy-Item (Join-Path $BackendDir "Dockerfile") $TempDir -Force
Copy-Item (Join-Path $BackendDir "requirements.txt") $TempDir -Force
Copy-Item (Join-Path $BackendDir "pyproject.toml") $TempDir -Force
Copy-Item (Join-Path $BackendDir ".dockerignore") $TempDir -Force
$DestApp = Join-Path $TempDir "app"
if (Test-Path $DestApp) { Remove-Item -Recurse -Force $DestApp }
Copy-Item (Join-Path $BackendDir "app") $DestApp -Recurse -Force

Set-Location $TempDir
& $GitExe add .
& $GitExe -c user.name="Dzaki Riva Susilo" -c user.email="dzaki@users.noreply.github.com" commit -m "Deploy AI Quant Crypto Office 3D backend"
& $GitExe push

Write-Host "Successfully pushed backend to Hugging Face Space!" -ForegroundColor Green
