# Sobe a API nesta máquina (a chave GROK fica no .env local) e abre um endereço público.
# Quem clona o repo não recebe a chave. No frontend deles, frontend/.env.local:
#   NEXT_PUBLIC_API_URL=https://....trycloudflare.com
# Depois: npm run dev e abrir http://localhost:3000

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root "backend"
$var = Join-Path $backend "var"
New-Item -ItemType Directory -Force -Path $var | Out-Null
$cloud = Join-Path $var "cloudflared.exe"
if (-not (Test-Path $cloud)) {
    Write-Host "Baixando o túnel (não entra no git)..."
    Invoke-WebRequest -Uri "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe" -OutFile $cloud
}
$uvicorn = Join-Path $backend ".venv\Scripts\uvicorn.exe"
if (-not (Test-Path $uvicorn)) {
    throw "Falta o venv do backend. Crie com: python -m venv .venv e pip install -r requirements.txt"
}
Write-Host "API em http://127.0.0.1:8000 (a chave não sai desta pasta)."
Write-Host "Iniciando a API; mensagens de erro aparecerão neste terminal."
Push-Location $backend
try {
    & $uvicorn "src.app.main:app" "--host" "127.0.0.1" "--port" "8000" "--timeout-keep-alive" "5" 2>&1 | ForEach-Object {
        Write-Host "[API] $_"
    }
    throw "A API encerrou. O túnel não foi iniciado."
} finally {
    Pop-Location
}
Start-Sleep -Seconds 2
& $cloud tunnel --url http://127.0.0.1:8000
