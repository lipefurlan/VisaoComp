# VisaoComp

Plataforma web local do TCC "Sistema de Visao Computacional": coleta -> rotulagem ->
treino YOLO11 -> avaliacao -> inspecao ao vivo com contagem por peca, mais a camada de
gestao (dashboard de nao conformidades, regras de saida, licenca).

Um unico processo `uvicorn` serve a API FastAPI e o build do React em
`http://localhost:8000`. Sem Docker, sem nuvem, sem banco remoto.

- **Plano completo:** [`PLANO.md`](PLANO.md) (22 secoes) - fonte da verdade.
- **Decisoes:** [`docs/decisoes.md`](docs/decisoes.md) - escopo, pinos de versao, go/no-go.
- **Escopo atual:** somente M-nucleo (ADR-001).

---

## Dia 0 - antes de qualquer codigo

Tarefas manuais, ~2 h, so o Felipe pode fazer (§13):

1. **Rotacionar a senha do Supabase** usado pelo DETEKTA (painel -> Database -> Reset
   password) e revogar chaves de API antigas.
2. **Apagar os binarios com credencial embutida:**
   ```powershell
   Remove-Item -Recurse -Force C:\projetos\DETEKTA_PY\build, C:\projetos\DETEKTA_PY\dist
   ```
   Nunca copiar `core/cloud.py` para este repositorio.
3. **Instalar o Python 3.11.9 x64 do python.org em `C:\Python311`** ("Add to PATH") e
   **desabilitar os App Execution Aliases** de `python.exe`/`python3.exe`
   (Configuracoes -> Aplicativos -> Configuracoes avancadas de aplicativos -> Aliases de
   execucao). O build da Microsoft Store virtualiza o sistema de arquivos e tem historico
   de quebrar com wheels grandes - o torch cu126 tem ~2,5 GB.
4. **Atualizar o driver NVIDIA** para >= 560 (o atual e 555.99). Elimina o ramo de
   fallback cu124.
5. `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` - **ja feito**.

Verificacao rapida do que falta:

```powershell
(Get-Command python).Source                                  # deve ser C:\Python311\python.exe
nvidia-smi --query-gpu=driver_version --format=csv           # deve ser >= 560
```

---

## Rodando localmente

### Backend

```powershell
cd C:\projetos\VisaoComp\backend
C:\Python311\python.exe -m venv .venv; .\.venv\Scripts\Activate.ps1
python -c "import sys; print(sys.executable)"     # deve apontar para backend\.venv
python -m pip install --upgrade pip
pip install -r requirements-gpu.txt               # torch/torchvision cu126 (~2,5 GB)
pip install -r requirements.txt
```

### Go/no-go CUDA (D+1)

```powershell
python -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available(), torch.cuda.get_device_name(0)); print('VRAM livre/total GB', [round(x/1e9,2) for x in torch.cuda.mem_get_info()])"
# esperado: 2.7.1+cu126 12.6 True NVIDIA GeForce RTX 3060 Laptop GPU · livre ~5,2 de 6,4

$t = Get-Date; yolo detect train data=coco8.yaml model=yolo11n.pt epochs=1 imgsz=640 device=0 workers=0; (Get-Date) - $t
# workers=0 e obrigatorio no Windows: sem ele o spawn de DataLoader mata o treino
# com "DataLoader worker exited unexpectedly", o que nada tem a ver com CUDA.
```

- Concluiu em < 3 min com `device=0` -> **GO cu126**. Registrar em `docs/decisoes.md`.
- Erro de driver -> `pip uninstall -y torch torchvision` e instalar cu124
  (`torch==2.6.0`, `torchvision==0.21.0`), repetir no mesmo dia.
- Nada na GPU -> treino ao vivo em CPU (yolo11n, 3 epocas) + run oficial importado do Colab.

Nao usar `Measure-Command`: ele engole a mensagem de erro do driver.

### Frontend

```powershell
cd C:\projetos\VisaoComp\frontend
npm install
npm run dev     # http://localhost:5173, proxy /api -> :8000
```

---

## Demo e plano B

`run_demo.ps1` faz o build do front, sobe o uvicorn **sem `--reload`**, checa CUDA e VRAM
livre, exige o "Testar captura" na camera do rig e abre `http://localhost:8000`.
`reset_demo.ps1` zera o banco e recria o seed.

Plano B de cada passo do roteiro (§14/F7): run pre-executado, fonte "arquivo de video" ja
selecionada e video gravado do fluxo completo. Excluir `storage/` do Windows Defender.
Ensaiar uma vez com o Wi-Fi desligado, para provar que nao ha download implicito de pesos.

---

## Backup

```powershell
.\backup.ps1     # scripts/backup.py: SQLite online backup + robocopy de storage/ e docs/runs_oficiais/
```

---

## Regras do repositorio

- Segredos **so** em `.env` (gitignored). O `.env.example` documenta cada variavel.
- A chave privada Ed25519 das licencas fica em `.keys/`, fora do versionamento.
- `storage/` nunca sobe: imagens, datasets, runs e o SQLite vivem so em disco + backup.
- `docs/runs_oficiais/**/*.pt` sao os unicos pesos versionados, via Git LFS.
