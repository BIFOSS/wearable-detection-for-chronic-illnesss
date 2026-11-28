# Start Swasya for a demo: server (reachable from phones), fresh demo data, the app, BenchTwin and the phone QR page.
#
#   powershell -ExecutionPolicy Bypass -File .\start.ps1            # normal start
#   powershell -ExecutionPolicy Bypass -File .\start.ps1 -NoSeed    # keep the current demo data
#   powershell -ExecutionPolicy Bypass -File .\start.ps1 -Tunnel    # server behind a Cloudflare https tunnel
#
# Stop: close the "Swasya server" window (and the tunnel window if you used -Tunnel).
param([switch]$NoSeed, [switch]$Tunnel, [int]$Port = 8000)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$plat = Join-Path $root "platform"
$py = Join-Path $plat ".venv\Scripts\python.exe"
Set-Location $plat

function Step($t) { Write-Host "`n== $t" -ForegroundColor Magenta }

Step "1/6 Python environment"
if (-not (Test-Path $py)) {
    python -m venv .venv
    & $py -m pip install -q --disable-pip-version-check -r requirements.txt
} else { & $py -m pip install -q --disable-pip-version-check -r requirements.txt; Write-Host "ok (.venv, requirements checked)" }

Step "2/6 Settings"
if (-not (Test-Path ".env")) {
    Copy-Item .env.example .env
    Write-Host "Made platform\.env from the example. Put your OPENROUTER_API_KEY in it for AI wording." -ForegroundColor Yellow
} else { Write-Host "ok (platform\.env)" }

Step "3/6 Shared anomaly model"
if (-not (Test-Path "models\population.joblib")) { & $py train.py population } else { Write-Host "ok (models\population.joblib)" }

Step "4/6 Demo data"
if ($NoSeed) { Write-Host "kept (-NoSeed)" } else { & $py simulate.py seed }

Step "5/6 Server on port $Port (reachable from phones)"
$busy = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
if ($busy) { throw "Port $Port is already in use. Close the other Swasya server window first." }
$envs = "`$env:NN_HOST='0.0.0.0'; `$env:NN_PORT='$Port'; `$env:NN_RELOAD='0';"
if ($Tunnel) { $envs += " `$env:NN_TRUST_PROXY='1';" }
Start-Process powershell -ArgumentList "-NoExit", "-Command", "`$host.UI.RawUI.WindowTitle='Swasya server'; $envs & '$py' run.py" -WorkingDirectory $plat
$ok = $false
foreach ($i in 1..60) {
    try { if ((Invoke-WebRequest "http://127.0.0.1:$Port/api/health" -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200) { $ok = $true; break } } catch {}
    Start-Sleep -Milliseconds 500
}
if (-not $ok) { throw "The server did not start. Read the 'Swasya server' window." }
Write-Host "Server is up: http://localhost:$Port"

Step "6/6 App, BenchTwin and the phone QR code"
Start-Process "http://localhost:$Port"
$link = (Get-Content (Join-Path $root "firmware\swasya_sim\benchtwin-view-link.txt") -Raw).Trim()
Start-Process $link
$tunnelUrl = $null
if ($Tunnel) {
    if (-not (Get-Command cloudflared -ErrorAction SilentlyContinue)) {
        Write-Host "cloudflared is not installed: winget install --id Cloudflare.cloudflared. Using the local addresses." -ForegroundColor Yellow
    } else {
        $log = Join-Path $env:TEMP "swasya-tunnel.log"
        if (Test-Path $log) { Remove-Item $log }
        Start-Process powershell -ArgumentList "-NoExit", "-Command", "`$host.UI.RawUI.WindowTitle='Swasya tunnel'; cloudflared tunnel --url http://localhost:$Port 2>&1 | Tee-Object -FilePath '$log'"
        foreach ($i in 1..60) {
            Start-Sleep -Milliseconds 500
            if (Test-Path $log) { $m = Select-String -Path $log -Pattern "https://[a-z0-9-]+\.trycloudflare\.com" | Select-Object -First 1 }
            if ($m) { $tunnelUrl = $m.Matches[0].Value; break }
        }
    }
}
if ($tunnelUrl) { & $py phone.py --url $tunnelUrl } else { & $py phone.py }

Write-Host @"

Swasya is running.
  App on this laptop : http://localhost:$Port   (demo login: demo@example.com / demo-pass-2026, or press Try the demo)
  BenchTwin          : opened in your browser. Press Simulate, set GPS Lat 12.9716 then Lng 77.5946, type HOME.
  Connect the band   : in the app open an elder, Family & device, BenchTwin simulator, copy the bridge code;
                       in BenchTwin press F12, Console, paste, Enter, then 'Connect through a window'.
  Phones             : scan the QR page that just opened.
  Stop               : close the 'Swasya server' window.
"@ -ForegroundColor Green
