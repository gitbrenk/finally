# Stop and remove the FinAlly container (Windows). Your data volume is kept.
$ErrorActionPreference = 'Stop'
$Container = 'finally'

if (docker ps -aq --filter "name=^$Container$") {
    docker rm -f $Container | Out-Null
    Write-Host 'FinAlly stopped. Your portfolio is kept in the finally-data volume.'
} else {
    Write-Host "FinAlly isn't running."
}
