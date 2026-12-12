[CmdletBinding()]
param()
$ErrorActionPreference = 'Continue'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$python = Join-Path $root '.venv\Scripts\python.exe'
$env:JUICE_SHOP_BASE_URL = 'http://127.0.0.1:3000'
$env:MFAI_ENABLED = 'true'
$env:MFAI_MODEL_VERSION = 'v3'
$errorLog = Join-Path $root 'logs\final-demo-verification.stderr.log'
New-Item -ItemType Directory -Path (Split-Path $errorLog) -Force | Out-Null
$json = & $python (Join-Path $root 'scripts\verify_release_integrity.py') 2> $errorLog
$exitCode = $LASTEXITCODE
try {
    $result = ($json -join "`n") | ConvertFrom-Json
    foreach ($property in $result.checks.PSObject.Properties) {
        $state = if ($property.Value.passed) { 'PASS' } else { 'FAIL' }
        $detail = if ($property.Value.value) { " - $($property.Value.value)" } elseif ($property.Value.detail) { " - $($property.Value.detail)" } else { '' }
        Write-Host "$state - $($property.Name)$detail"
    }
    if ($result.ready) { Write-Host 'DEMO ENVIRONMENT READY' } else { Write-Host 'DEMO ENVIRONMENT NOT READY' }
} catch {
    Write-Host 'FAIL - Verification helper did not return valid JSON.'
    Write-Host ($json -join "`n")
    Write-Host 'DEMO ENVIRONMENT NOT READY'
    exit 1
}
exit $exitCode
