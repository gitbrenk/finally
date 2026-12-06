<#
.SYNOPSIS
  Start FinAlly in Docker (Windows). Safe to run repeatedly.
.PARAMETER Build
  Rebuild the image even if it exists.
.PARAMETER NoBrowser
  Don't open the browser.
.PARAMETER Port
  Host port (default 8000).
#>
param(
    [switch]$Build,
    [switch]$NoBrowser,
    [int]$Port = 8000
)
$ErrorActionPreference = 'Stop'

$Image = 'finally'
$Container = 'finally'
$Volume = 'finally-data'
$Url = "http://localhost:$Port"

Set-Location (Join-Path $PSScriptRoot '..')

docker info *> $null
if ($LASTEXITCODE -ne 0) {
    Write-Error "Docker isn't running. Start Docker Desktop and try again."
}

docker image inspect $Image *> $null
if ($Build -or $LASTEXITCODE -ne 0) {
    Write-Host "Building the $Image image..."
    docker build -t $Image .
    if ($LASTEXITCODE -ne 0) { Write-Error 'Docker build failed.' }
}

$running = docker ps -q --filter "name=^$Container$"
if ($running -and -not $Build) {
    Write-Host "FinAlly is already running at $Url"
    exit 0
}
docker rm -f $Container *> $null

$runArgs = @('run', '-d', '--name', $Container, '--restart', 'unless-stopped',
    '-p', "${Port}:8000", '-v', "${Volume}:/app/db")
if (Test-Path .env) {
    $runArgs += @('--env-file', '.env')
} else {
    Write-Host 'No .env file found: starting with defaults (AI chat needs OPENROUTER_API_KEY; see .env.example).'
}
docker @runArgs $Image | Out-Null
if ($LASTEXITCODE -ne 0) { Write-Error 'docker run failed.' }

Write-Host -NoNewline 'Starting FinAlly'
for ($i = 0; $i -lt 30; $i++) {
    try {
        Invoke-WebRequest "$Url/api/health" -UseBasicParsing -TimeoutSec 2 | Out-Null
        Write-Host ''
        Write-Host "FinAlly is running at $Url"
        if (-not $NoBrowser) { Start-Process $Url }
        exit 0
    } catch {
        Write-Host -NoNewline '.'
        Start-Sleep -Seconds 1
    }
}
Write-Host ''
Write-Error "FinAlly didn't answer within 30 seconds. Check the logs: docker logs $Container"
