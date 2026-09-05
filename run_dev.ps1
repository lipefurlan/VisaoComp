# Sobe a API em modo desenvolvimento. NUNCA usar --reload com treino ativo (CLAUDE.md).
$ErrorActionPreference = "Stop"
$raiz = $PSScriptRoot
$python = Join-Path $raiz "backend\.venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
    Write-Host "venv nao encontrada em backend\.venv" -ForegroundColor Red
    Write-Host "Rode o setup do backend (README, secao 'Rodando localmente')." -ForegroundColor Yellow
    exit 1
}

Push-Location (Join-Path $raiz "backend")
try {
    & $python -m alembic upgrade head
    & $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
}
finally {
    Pop-Location
}
