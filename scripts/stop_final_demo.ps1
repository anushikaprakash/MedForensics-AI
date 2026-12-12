[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$pidFile = Join-Path $root 'instance\final-demo-medforensics.pid'
if (Test-Path -LiteralPath $pidFile) {
    $processId = [int](Get-Content -LiteralPath $pidFile -Raw)
    Stop-Process -Id $processId -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $pidFile -Force
}
$container = 'medforensics-juice-shop'
$exists = docker ps -a --filter "name=^/$container$" --format '{{.Names}}'
if ($exists) { docker stop $container *> $null }
Write-Host 'MedForensics and OWASP Juice Shop final-demo services are stopped.'
