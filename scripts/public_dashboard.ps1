# Public dashboard for the jury QR: ngrok tunnel + dashboard that accepts the tunnel's name.
#
#   powershell -ExecutionPolicy Bypass -File scripts\public_dashboard.ps1
#
# Start the demo stack first (NATS + gateway). Ctrl+C stops the dashboard and the tunnel.
# Read-only: phones can watch, never send anything (dashboard/argodash/server.py).
# Free ngrok: same URL every run (one dev domain per account), a warning page before the first
# visit ("Visit Site"), 1 GB + 20k requests a month.
#
#   -Port 8080       dashboard port
#   -DataRoot DIR    checkout that holds infra\.env, the certs and the DB (default: this one;
#                    use C:\Users\USER\Argonauts-TSYP14 when running from a worktree)
param(
    [int]$Port = 8080,
    [string]$DataRoot = ""
)
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
if ($DataRoot -eq "") { $DataRoot = $root }
$DataRoot = (Resolve-Path $DataRoot).Path

if (-not (Get-Command ngrok -ErrorAction SilentlyContinue)) {
    throw "ngrok not found: winget install ngrok.ngrok, then ngrok config add-authtoken <token from dashboard.ngrok.com>"
}
if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
    throw "port $Port is busy: stop the dashboard you already started (it must restart with --public-host)"
}

# 1. tunnel (reuse one that is already up)
function Get-TunnelUrl {
    try {
        $t = (Invoke-RestMethod -Uri "http://127.0.0.1:4040/api/tunnels" -TimeoutSec 2).tunnels
        return ($t | Where-Object { $_.public_url -like "https://*" } | Select-Object -First 1).public_url
    } catch { return $null }
}
$url = Get-TunnelUrl
$ngrok = $null
if (-not $url) {
    $ngrok = Start-Process ngrok -ArgumentList "http", "$Port" -WindowStyle Minimized -PassThru
    for ($i = 0; $i -lt 20 -and -not $url; $i++) { Start-Sleep -Milliseconds 500; $url = Get-TunnelUrl }
    if (-not $url) { throw "ngrok started but gave no URL (check its window)" }
}
$hostName = ([uri]$url).Host

# 2. is it the URL the deck's QR points to?
$qr = Join-Path $root "presentation\tsyp14\src\qr-dashboard.svg"
if ((Test-Path $qr) -and -not ((Get-Content $qr -Raw).Contains($url))) {
    Write-Warning "the deck QR points to another URL. Remake it:"
    Write-Warning "  python presentation\tsyp14\make_qr.py $url presentation\tsyp14\src\qr-dashboard.svg; python presentation\tsyp14\build.py"
}

Write-Host ""
Write-Host "  PUBLIC DASHBOARD  $url" -ForegroundColor Green
Write-Host "  local             http://localhost:$Port" -ForegroundColor Green
Write-Host ""

# 3. dashboard, in this window until Ctrl+C
$py = Join-Path $DataRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }
$env:PYTHONPATH = "$root\dashboard;$root\security"
$env:ARGONAUTS_ENV_FILE = Join-Path $DataRoot "infra\.env"
if ($DataRoot -ne $root) {                         # relative paths in .env would resolve to this checkout
    $env:NATS_CA = Join-Path $DataRoot "infra\nats\certs\ca.pem"
    $env:GATEWAY_DB = Join-Path $DataRoot "gateway\data\argonauts.db"
}
try {
    & $py (Join-Path $root "dashboard\serve.py") --port $Port --public-host $hostName
} finally {
    if ($ngrok) { Stop-Process -Id $ngrok.Id -ErrorAction SilentlyContinue }
}
