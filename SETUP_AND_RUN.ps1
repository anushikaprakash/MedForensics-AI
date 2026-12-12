[CmdletBinding()]
param(
    [switch]$SkipInstall,
    [switch]$NoBrowser
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$venvPython = Join-Path $root '.venv\Scripts\python.exe'
Set-Location -LiteralPath $root

if (-not (Test-Path -LiteralPath $venvPython)) {
    $pyLauncher = Get-Command py.exe -ErrorAction SilentlyContinue
    $systemPython = Get-Command python.exe -ErrorAction SilentlyContinue
    if ($pyLauncher) {
        & $pyLauncher.Source -3 -m venv (Join-Path $root '.venv')
    } elseif ($systemPython) {
        & $systemPython.Source -m venv (Join-Path $root '.venv')
    } else {
        throw 'Python 3 is required. Install Python, enable Add Python to PATH, and run this file again.'
    }
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $venvPython)) {
        throw 'Python could not create the local virtual environment.'
    }
}

if (-not $SkipInstall) {
    Write-Host 'Installing the MedForensics Python dependencies...' -ForegroundColor Cyan
    & $venvPython -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) { throw 'pip upgrade failed.' }
    & $venvPython -m pip install -r (Join-Path $root 'requirements.txt') -c (Join-Path $root 'requirements-runtime-lock.txt')
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
}

$environmentFile = Join-Path $root '.env'
if (-not (Test-Path -LiteralPath $environmentFile)) {
    $environmentTemplate = Get-Content -LiteralPath (Join-Path $root '.env.example') -Raw
    $secretBytes = New-Object byte[] 32
    $random = [Security.Cryptography.RandomNumberGenerator]::Create()
    try { $random.GetBytes($secretBytes) } finally { $random.Dispose() }
    $secret = ([BitConverter]::ToString($secretBytes)).Replace('-', '').ToLowerInvariant()
    $environmentTemplate = $environmentTemplate -replace '(?m)^SECRET_KEY=.*$', "SECRET_KEY=$secret"
    Set-Content -LiteralPath $environmentFile -Value $environmentTemplate -Encoding utf8
    Write-Host 'Created a machine-local .env file with a random session secret.' -ForegroundColor Green
}

Write-Host 'Creating or upgrading the local database...' -ForegroundColor Cyan
& $venvPython -m flask --app run.py db upgrade
if ($LASTEXITCODE -ne 0) { throw 'Database migration failed.' }

$countCode = 'from app import create_app; from app.extensions import db; from app.models import User; app=create_app(); ctx=app.app_context(); ctx.push(); print(db.session.scalar(db.select(db.func.count(User.id))) or 0)'
$countOutput = @(& $venvPython -c $countCode)
$userCount = 0
$lastCountLine = if ($countOutput.Count) { [string]$countOutput[-1] } else { '' }
if (-not [int]::TryParse($lastCountLine.Trim(), [ref]$userCount)) {
    throw 'Unable to determine whether the administrator account has been created.'
}
if ($userCount -eq 0) {
    Write-Host ''
    Write-Host 'Create the first MedForensics administrator account.' -ForegroundColor Yellow
    & $venvPython -m flask --app run.py create-admin
    if ($LASTEXITCODE -ne 0) { throw 'Administrator creation was not completed.' }
}

$launcherArguments = @(
    '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File',
    (Join-Path $root 'scripts\open_medforensics.ps1'), '-SkipDemoSource'
)
if ($NoBrowser) { $launcherArguments += '-NoBrowser' }
& powershell.exe @launcherArguments
if ($LASTEXITCODE -ne 0) { throw 'MedForensics did not start successfully.' }

