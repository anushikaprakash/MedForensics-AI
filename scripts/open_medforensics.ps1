[CmdletBinding()]
param(
    [switch]$NoBrowser,
    [switch]$SkipDemoSource
)

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$python = Join-Path $root '.venv\Scripts\python.exe'
$pidFile = Join-Path $root 'instance\final-demo-medforensics.pid'
$stdoutLog = Join-Path $root 'logs\final-demo-medforensics.stdout.log'
$stderrLog = Join-Path $root 'logs\final-demo-medforensics.stderr.log'
$dockerDesktopCandidates = @(
    (Join-Path $env:LOCALAPPDATA 'Programs\DockerDesktop\Docker Desktop.exe'),
    (Join-Path $env:LOCALAPPDATA 'Programs\Docker\Docker\Docker Desktop.exe'),
    (Join-Path $env:ProgramFiles 'Docker\Docker\Docker Desktop.exe')
)
$dockerDesktop = $dockerDesktopCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
$image = 'bkimminich/juice-shop:v20.3.0'
$container = 'medforensics-juice-shop'

function Test-LocalUrl {
    param([string]$Url)
    try {
        $response = Invoke-WebRequest -UseBasicParsing -Uri $Url -TimeoutSec 2
        return $response.StatusCode -ge 200 -and $response.StatusCode -lt 500
    } catch {
        return $false
    }
}

function Test-DockerEngine {
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { return $false }
    try {
        & docker info *> $null
        return $LASTEXITCODE -eq 0
    } catch {
        return $false
    }
}

function Test-MedForensicsProcess {
    param([int]$ProcessId)
    $details = Get-CimInstance Win32_Process -Filter "ProcessId=$ProcessId" -ErrorAction SilentlyContinue
    if (-not $details -or $details.CommandLine -notmatch '(^|[\\/\s])serve\.py(\s|$)') { return $false }
    if ($details.ExecutablePath -eq $python) { return $true }
    $parent = Get-CimInstance Win32_Process -Filter "ProcessId=$($details.ParentProcessId)" -ErrorAction SilentlyContinue
    return [bool]($parent -and $parent.ExecutablePath -eq $python -and $parent.CommandLine -match '(^|[\\/\s])serve\.py(\s|$)')
}

function Stop-MedForensicsProcessTree {
    param([int]$ProcessId)
    if (-not (Test-MedForensicsProcess -ProcessId $ProcessId)) { return }
    $allProcesses = @(Get-CimInstance Win32_Process -ErrorAction SilentlyContinue)
    $processIds = [System.Collections.Generic.List[int]]::new()
    $processIds.Add($ProcessId)
    for ($index = 0; $index -lt $processIds.Count; $index++) {
        $parentId = $processIds[$index]
        foreach ($child in $allProcesses | Where-Object { $_.ParentProcessId -eq $parentId }) {
            if (-not $processIds.Contains([int]$child.ProcessId)) { $processIds.Add([int]$child.ProcessId) }
        }
    }
    for ($index = $processIds.Count - 1; $index -ge 0; $index--) {
        Stop-Process -Id $processIds[$index] -Force -ErrorAction SilentlyContinue
    }
}

if (-not (Test-Path -LiteralPath $python)) {
    throw "Python runtime missing: $python"
}

# Restart only the MedForensics server. Juice Shop is managed separately so a
# stopped Docker engine can never prevent the main application from opening.
if (Test-Path -LiteralPath $pidFile) {
    $savedPid = 0
    [void][int]::TryParse((Get-Content -LiteralPath $pidFile -Raw).Trim(), [ref]$savedPid)
    if ($savedPid -gt 0) {
        Stop-MedForensicsProcessTree -ProcessId $savedPid
    }
    Remove-Item -LiteralPath $pidFile -Force -ErrorAction SilentlyContinue
}

$listener = Get-NetTCPConnection -LocalPort 5077 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($listener) {
    if (Test-MedForensicsProcess -ProcessId $listener.OwningProcess) {
        Stop-MedForensicsProcessTree -ProcessId $listener.OwningProcess
    } else {
        throw "Port 5077 is already used by another process (PID $($listener.OwningProcess))."
    }
}

$env:JUICE_SHOP_BASE_URL = 'http://127.0.0.1:3000'
$env:MEDFORENSICS_HOST = '127.0.0.1'
$env:MEDFORENSICS_PORT = '5077'
$env:MFAI_ENABLED = 'true'
$env:MFAI_MODEL_VERSION = 'v3'

& $python (Join-Path $root 'scripts\verify_release_integrity.py') --without-services
if ($LASTEXITCODE -ne 0) {
    Write-Warning 'One or more optional forensic-tool checks failed. The web application will still start; unavailable tools remain clearly marked in the interface.'
}

New-Item -ItemType Directory -Path (Split-Path $stdoutLog) -Force | Out-Null
$process = Start-Process -FilePath $python -ArgumentList @('serve.py') -WorkingDirectory $root `
    -WindowStyle Hidden -RedirectStandardOutput $stdoutLog -RedirectStandardError $stderrLog -PassThru
Set-Content -LiteralPath $pidFile -Value $process.Id -Encoding ascii

$medReady = $false
for ($i = 0; $i -lt 60; $i++) {
    if ($process.HasExited) {
        $details = if (Test-Path -LiteralPath $stderrLog) { Get-Content -LiteralPath $stderrLog -Tail 20 | Out-String } else { '' }
        throw "MedForensics exited during startup.`n$details"
    }
    if (Test-LocalUrl 'http://127.0.0.1:5077/health') {
        $medReady = $true
        break
    }
    Start-Sleep -Seconds 1
}
if (-not $medReady) {
    throw "MedForensics did not become ready. Check $stderrLog"
}

# Juice Shop is optional for opening the site. Start it when Docker is
# available; otherwise leave MedForensics online and print a clear warning.
$dockerReady = $false
if (-not $SkipDemoSource) {
    $dockerReady = Test-DockerEngine
}
if (-not $SkipDemoSource -and -not $dockerReady -and $dockerDesktop) {
    Start-Process -FilePath $dockerDesktop -WindowStyle Hidden
    for ($i = 0; $i -lt 45; $i++) {
        Start-Sleep -Seconds 1
        if (Test-DockerEngine) {
            $dockerReady = $true
            break
        }
    }
}

$juiceReady = $false
if (-not $SkipDemoSource -and $dockerReady) {
    try {
        $existing = & docker ps -a --filter "name=^/$container$" --format '{{.Names}}' 2>$null
        if ($existing) {
            & docker start $container *> $null
        } else {
            & docker image inspect $image *> $null
            if ($LASTEXITCODE -eq 0) {
                & docker run -d --name $container --restart unless-stopped -p 127.0.0.1:3000:3000 $image *> $null
            }
        }
        for ($i = 0; $i -lt 30; $i++) {
            if (Test-LocalUrl 'http://127.0.0.1:3000/') {
                $juiceReady = $true
                break
            }
            Start-Sleep -Seconds 1
        }
    } catch {
        $juiceReady = $false
    }
}

$reloadId = [DateTimeOffset]::Now.ToUnixTimeSeconds()
$siteUrl = "http://127.0.0.1:5077/?reload=$reloadId"
if (-not $NoBrowser) {
    Start-Process $siteUrl
}

Write-Host ''
Write-Host 'MEDFORENSICS IS READY' -ForegroundColor Green
Write-Host "Site:       $siteUrl"
Write-Host "Process ID: $($process.Id)"
if ($SkipDemoSource) {
    Write-Host 'Demo source: skipped for this restart'
} elseif ($juiceReady) {
    Write-Host 'Demo source: ready at http://127.0.0.1:3000' -ForegroundColor Green
} else {
    Write-Warning 'MedForensics is online. Docker/Juice Shop is not ready, so only the external-source demo is unavailable.'
}
