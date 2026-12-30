param(
    [string]$Distro = "Ubuntu-PyCBC-Test2",
    [string]$Port = "8502"
)

$ErrorActionPreference = "Stop"
$container = "spacegw-test"
$apiContainer = "spacegw-api"
$projectPath = "/mnt/c/Users/ASUS/Documents/deepseek-harness/default-workspace/SpaceGW-Lens"

Write-Host "Starting SpaceGW-Lens web + Mini Program API..." -ForegroundColor Cyan

# Docker runs inside the WSL distro.  If WSL has no Windows-side client, the
# distro may shut down after idle time and take the containers with it.  Keep a
# hidden WSL client alive for the lifetime of the Windows session.
$keepAlive = $null
try {
    $keepAlive = Get-CimInstance Win32_Process -Filter "Name='wsl.exe'" |
        Where-Object { $_.CommandLine -match 'sleep infinity' } |
        Select-Object -First 1
} catch {
    $keepAlive = $null
}
if (-not $keepAlive) {
    Start-Process -FilePath "wsl.exe" -ArgumentList @("-d", $Distro, "--", "sleep", "infinity") -WindowStyle Hidden
}

# Starting the distro also starts its Docker daemon when configured by the
# distro.  Re-apply the container restart policy on every launch.
$startCommand = @"
docker info >/dev/null 2>&1 || sudo service docker start >/dev/null 2>&1 || true
docker update --restart unless-stopped $container >/dev/null 2>&1 || true
docker start $container
if docker inspect $apiContainer >/dev/null 2>&1; then
  docker update --restart unless-stopped $apiContainer >/dev/null 2>&1 || true
  docker start $apiContainer
else
  docker run -d --name $apiContainer --restart unless-stopped -p 8720:8720 \
    -v "$projectPath/data:/app/data" -v "$projectPath/results:/app/results" \
    spacegw-lens:0.7.0 uvicorn server.app:app --host 0.0.0.0 --port 8720
fi
"@
& wsl.exe -d $Distro -- bash -lc $startCommand | Out-Host
if ($LASTEXITCODE -ne 0) {
    Write-Host "Could not start the Docker containers." -ForegroundColor Red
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

$apiReady = $false
for ($i = 0; $i -lt 30; $i++) {
    try {
        $apiResponse = Invoke-WebRequest -UseBasicParsing -Uri "http://127.0.0.1:8720/health" -TimeoutSec 3
        if ($apiResponse.StatusCode -eq 200) {
            $apiReady = $true
            break
        }
    } catch {
        Start-Sleep -Seconds 2
    }
}

if ($apiReady) {
    Write-Host "Mini Program API is ready: http://127.0.0.1:8720" -ForegroundColor Green
} else {
    Write-Host "Web is ready, but the Mini Program API is not healthy yet." -ForegroundColor Yellow
    Write-Host "Check: wsl -d $Distro -- docker logs $apiContainer" -ForegroundColor Yellow
}

Write-Host "SpaceGW-Lens is ready: $url" -ForegroundColor Green
Start-Process $url
