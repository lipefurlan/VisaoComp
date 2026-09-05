# Sobe a plataforma no modo da banca (§13, §18).
# Sem --reload: um reload no meio da demonstracao derruba a inspecao.
$ErrorActionPreference = "Stop"
$raiz = $PSScriptRoot
$python = Join-Path $raiz "backend\.venv\Scripts\python.exe"

if (-not (Test-Path $python)) {
    Write-Host "venv nao encontrada. Rode o setup do backend (README)." -ForegroundColor Red
    exit 1
}

Write-Host "== build do front ==" -ForegroundColor Cyan
Push-Location (Join-Path $raiz "frontend")
try { npm run build } finally { Pop-Location }

Write-Host "`n== ambiente ==" -ForegroundColor Cyan
& $python -c @"
import sys; sys.path.insert(0, r'$raiz\backend')
from app.core.gpu import ler_ambiente
a = ler_ambiente()
print(f'  torch {a.torch_versao} | CUDA {a.torch_cuda}')
if a.cuda_disponivel:
    print(f'  {a.gpu_nome}: {a.vram_livre_gb} de {a.vram_total_gb} GB livres')
    if a.vram_livre_gb and a.vram_livre_gb < 1.5:
        print('  ATENCAO: menos de 1,5 GB livres. Feche o que estiver usando a GPU')
        print('  antes de inspecionar, senao a inferencia cai para CPU.')
else:
    print(f'  SEM GPU: {a.motivo_indisponivel}')
    print('  A demonstracao vai rodar em CPU, muito mais lenta.')
"@

Write-Host "`n== lembretes ==" -ForegroundColor Cyan
Write-Host "  1. Teste a captura da camera pela tela de Inspecao antes de comecar."
Write-Host "  2. Faca um ensaio com o Wi-Fi DESLIGADO."
Write-Host "  3. storage\ deve estar excluido do Windows Defender."

Write-Host "`nAbrindo http://localhost:8000 ..." -ForegroundColor Green
Start-Process "http://localhost:8000"

Push-Location (Join-Path $raiz "backend")
try {
    & $python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
} finally { Pop-Location }
