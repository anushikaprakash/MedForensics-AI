[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$python = Join-Path $root '.venv\Scripts\python.exe'
$dockerDesktop = Join-Path $env:LOCALAPPDATA 'Programs\DockerDesktop\Docker Desktop.exe'
$image = 'bkimminich/juice-shop:v20.3.0'
$container = 'medforensics-juice-shop'
$pidFile = Join-Path $root 'instance\final-demo-medforensics.pid'
$stdoutLog = Join-Path $root 'logs\final-demo-medforensics.stdout.log'
$stderrLog = Join-Path $root 'logs\final-demo-medforensics.stderr.log'

if (-not (Test-Path -LiteralPath $python)) { throw "Python runtime missing: $python" }
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw 'Docker CLI is not installed or not on PATH.' }
docker info *> $null
if ($LASTEXITCODE -ne 0) {
    if (-not (Test-Path -LiteralPath $dockerDesktop)) { throw 'Docker Desktop is not installed.' }
    Start-Process -FilePath $dockerDesktop -WindowStyle Hidden
    $dockerReady = $false
    for ($i = 0; $i -lt 90; $i++) {
        Start-Sleep -Seconds 1
        docker info *> $null
        if ($LASTEXITCODE -eq 0) { $dockerReady = $true; break }
    }
    if (-not $dockerReady) { throw 'Docker Desktop did not become ready within 90 seconds.' }
}

docker image inspect $image *> $null
if ($LASTEXITCODE -ne 0) { throw "Pinned image $image is not cached. Run: docker pull $image" }
$existing = docker ps -a --filter "name=^/$container$" --format '{{.Names}}'
if ($existing) {
    $configuredImage = docker inspect $container --format '{{.Config.Image}}'
    if ($configuredImage -ne $image) { throw "Container $container uses $configuredImage; expected $image." }
    docker start $container *> $null
} else {
    docker run -d --name $container --restart unless-stopped -p 127.0.0.1:3000:3000 $image *> $null
}
$juiceReady = $false
for ($i = 0; $i -lt 90; $i++) {
    try { $response = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:3000/' -TimeoutSec 2; if ($response.StatusCode -ge 200) { $juiceReady = $true; break } } catch {}
    Start-Sleep -Seconds 1
}
if (-not $juiceReady) { throw 'OWASP Juice Shop did not become ready on 127.0.0.1:3000.' }

$env:JUICE_SHOP_BASE_URL = 'http://127.0.0.1:3000'
$env:MEDFORENSICS_HOST = '127.0.0.1'
$env:MEDFORENSICS_PORT = '5077'
$env:MFAI_ENABLED = 'true'
$env:MFAI_MODEL_VERSION = 'v3'
& $python (Join-Path $root 'scripts\verify_release_integrity.py') --without-services
if ($LASTEXITCODE -ne 0) { throw 'Frozen model, correlation, database, tool, or storage verification failed.' }

$medReady = $false
try { $probe = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:5077/health' -TimeoutSec 2; $medReady = $probe.StatusCode -eq 200 } catch {}
if (-not $medReady) {
    New-Item -ItemType Directory -Path (Split-Path $stdoutLog) -Force | Out-Null
    $process = Start-Process -FilePath $python -ArgumentList @('serve.py') -WorkingDirectory $root -WindowStyle Hidden -RedirectStandardOutput $stdoutLog -RedirectStandardError $stderrLog -PassThru
    Set-Content -LiteralPath $pidFile -Value $process.Id -Encoding ascii
    for ($i = 0; $i -lt 90; $i++) {
        if ($process.HasExited) { throw "MedForensics exited during startup. See $stderrLog" }
        try { $probe = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:5077/health' -TimeoutSec 2; if ($probe.StatusCode -eq 200) { $medReady = $true; break } } catch {}
        Start-Sleep -Seconds 1
    }
}
if (-not $medReady) { throw 'MedForensics did not become ready on 127.0.0.1:5077.' }

Write-Host 'FINAL DEMO SERVICES READY'
Write-Host 'OWASP Juice Shop: http://127.0.0.1:3000'
Write-Host 'MedForensics:     http://127.0.0.1:5077'
Write-Host "Pinned image:     $image"
