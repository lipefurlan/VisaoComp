# Zera o ambiente de demonstracao e reaplica o seed (§13).
# Rode ANTES do ensaio e antes da banca: o dia da apresentacao nao e hora de
# descobrir que o banco tem 40 sessoes de teste no historico.
$ErrorActionPreference = "Stop"
$raiz = $PSScriptRoot
$python = Join-Path $raiz "backend\.venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
    Write-Host "venv nao encontrada. Rode o setup do backend (README)." -ForegroundColor Red
    exit 1
}

Write-Host "Isto apaga o banco e as inspecoes gravadas." -ForegroundColor Yellow
$resposta = Read-Host "Continuar? (s/N)"
if ($resposta -ne "s") { Write-Host "cancelado."; exit 0 }

Remove-Item -Force -ErrorAction SilentlyContinue `
    (Join-Path $raiz "storage\app.db"), `
    (Join-Path $raiz "storage\app.db-wal"), `
    (Join-Path $raiz "storage\app.db-shm")

Get-ChildItem -Path (Join-Path $raiz "storage") -Directory -ErrorAction SilentlyContinue |
    ForEach-Object {
        Get-ChildItem -Path $_.FullName -Directory -Filter "inspecoes" -ErrorAction SilentlyContinue |
            Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
    }

Push-Location (Join-Path $raiz "backend")
try {
    & $python -m alembic upgrade head
    & $python -m app.seed --demo
} finally {
    Pop-Location
}
Write-Host "`nAmbiente de demonstracao pronto." -ForegroundColor Green
