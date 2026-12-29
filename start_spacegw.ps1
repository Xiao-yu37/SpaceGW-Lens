param(
    [string]$Distro = "Ubuntu-PyCBC-Test2",
    [string]$Port = "8502"
)

$ErrorActionPreference = "Stop"
$container = "spacegw-test"

Write-Host "Starting SpaceGW-Lens (Docker, port $Port)..." -ForegroundColor Cyan

# Starting the distro also starts its Docker daemon when configured by the
# distro.  Re-apply the container restart policy on every launch.
& wsl.exe -d $Distro -- bash -lc "docker info >/dev/null 2>&1 || sudo service docker start >/dev/null 2>&1 || true; docker update --restart unless-stopped $container >/dev/null 2>&1 || true; docker start $container" | Out-Host
if ($LASTEXITCODE -ne 0) {
    Write-Host "Could not start the Docker container '$container'." -ForegroundColor Red
    Write-Host "Check: wsl -d $Distro -- docker ps -a" -ForegroundColor Yellow
    exit 1
}

$url = "http://127.0.0.1:$Port"
$ready = $false
for ($i = 0; $i -lt 45; $i++) {
    try {
        $response = Invoke-WebRequest -UseBasicParsing -Uri "$url/_stcore/health" -TimeoutSec 3
        if ($response.StatusCode -eq 200) {
            $ready = $true
            break
        }
    } catch {
        Start-Sleep -Seconds 2
    }
}

if (-not $ready) {
    Write-Host "The container started but $url is not healthy yet." -ForegroundColor Red
    Write-Host "Try again in a few seconds, or check: wsl -d $Distro -- docker logs $container" -ForegroundColor Yellow
    exit 1
}

Write-Host "SpaceGW-Lens is ready: $url" -ForegroundColor Green
Start-Process $url
