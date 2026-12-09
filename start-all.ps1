# Запуск всего проекта одной командой: каждый сервис в своём окне PowerShell.
#
#   .\start-all.ps1            # всё: старый kadastrcheck и новый КадастрИО
#   .\start-all.ps1 -Only new  # только КадастрИО: backend-v2 (8001) + frontend-v2 (3001)
#   .\start-all.ps1 -Only old  # только kadastrcheck: backend (8000) + frontend (3000)
#
# Если PowerShell ругается на политику выполнения — запускайте start-all.cmd (он делает то же самое).
# При первом запуске скрипт сам создаёт .venv, ставит зависимости и копирует .env из .env.example.

param([ValidateSet("all", "new", "old")][string]$Only = "all")

$ErrorActionPreference = "Stop"
$root = $PSScriptRoot

function Initialize-Backend([string]$dir) {
    if (-not (Test-Path "$dir\.venv\Scripts\python.exe")) {
        Write-Host "[$dir] создаю .venv и ставлю зависимости..." -ForegroundColor Cyan
        python -m venv "$dir\.venv"
        & "$dir\.venv\Scripts\python.exe" -m pip install -q -r "$dir\requirements.txt"
    }
    if (-not (Test-Path "$dir\.env") -and (Test-Path "$dir\.env.example")) {
        Copy-Item "$dir\.env.example" "$dir\.env"
        Write-Host "[$dir] создан .env из .env.example" -ForegroundColor Cyan
    }
}

function Initialize-Frontend([string]$dir) {
    if (-not (Test-Path "$dir\node_modules")) {
        Write-Host "[$dir] ставлю npm-зависимости..." -ForegroundColor Cyan
        Push-Location $dir
        try { npm ci --no-audit --no-fund } finally { Pop-Location }
    }
}

function Start-Part([string]$title, [string]$dir, [string]$command) {
    $script = "`$Host.UI.RawUI.WindowTitle = '$title'; Set-Location -LiteralPath '$dir'; $command"
    Start-Process powershell -ArgumentList @("-NoExit", "-ExecutionPolicy", "Bypass", "-Command", $script) | Out-Null
    Write-Host "  запущен: $title" -ForegroundColor Green
}

try {
    Invoke-WebRequest -Uri "http://localhost:11434/api/tags" -UseBasicParsing -TimeoutSec 3 | Out-Null
    Write-Host "Ollama работает." -ForegroundColor Green
} catch {
    Write-Host "Ollama не отвечает на localhost:11434 — тексты ИИ будут шаблонными. Запустите 'ollama serve'." -ForegroundColor Yellow
}

if ($Only -in @("all", "old")) {
    Initialize-Backend "$root\backend"
    Initialize-Frontend "$root\frontend"
    Start-Part "kadastrcheck API :8000" "$root\backend" ".\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000"
    Start-Part "kadastrcheck UI :3000" "$root\frontend" "npm run dev -- -p 3000"
}

if ($Only -in @("all", "new")) {
    Initialize-Backend "$root\backend-v2"
    if (-not (Test-Path "$root\backend-v2\kadastrio.db")) {
        # Первый запуск: демо-аккаунт и объекты. Окружение и тексты ИИ сервер досчитает сам после старта.
        Write-Host "[backend-v2] заливаю демо-данные..." -ForegroundColor Cyan
        Push-Location "$root\backend-v2"
        try { & ".\.venv\Scripts\python.exe" seed_demo.py --offline } finally { Pop-Location }
    }
    Initialize-Frontend "$root\frontend-v2"
    Start-Part "КадастрИО API :8001" "$root\backend-v2" ".\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8001"
    # frontend-v2 в живом режиме: данные из backend-v2 (без этой переменной он работает на моках)
    Start-Part "КадастрИО UI :3001" "$root\frontend-v2" "`$env:NEXT_PUBLIC_API_BASE_URL = 'http://localhost:8001'; npm run dev -- -p 3001"
}

Write-Host ""
if ($Only -in @("all", "old")) { Write-Host "kadastrcheck (подбор локации):  http://localhost:3000   API http://localhost:8000/health" }
if ($Only -in @("all", "new")) {
    Write-Host "КадастрИО (продажа объектов):   http://localhost:3001   API http://localhost:8001/docs"
    Write-Host "Вход в КадастрИО (демо):         demo@kadastrio.ru / 12345678"
    Write-Host "Без бэкенда, на моках:            cd frontend-v2; npm run dev"
}
