# Burndown

Estado real da execucao contra o §14 do `PLANO.md`. Escopo vigente: **M-nucleo**
(ADR-001). Atualizado a cada fase; os checkpoints formais sao ao fim da F2 e da F4.

---

## F0 - Fundacoes

| Criterio de aceite (§14) | Estado |
|---|---|
| Login funciona | **cumprido** |
| Licenca invalida bloqueia login | **cumprido** (403; testado em `tests/api/test_auth.py`) |
| `pytest tests/unit` verde no CI | **cumprido** (25 testes backend + 7 front) |
| `GET /sistema/ambiente` mostra a RTX 3060 e a VRAM livre | **bloqueado pelo Dia 0** - o endpoint esta pronto e testado, mas so reporta a GPU depois do torch cu126 instalado. Hoje responde "torch nao instalado". |
| Rig portatil fotografando | **nao iniciado** - tarefa de calendario do Felipe (§14) |

Entregaveis alem dos criterios: estrutura do repo com LFS, ADRs 001-005, licenca
Ed25519 + `emitir_licenca.py`, seed idempotente, `run_dev.ps1`, CI com ruff/pytest/
gen_openapi/gitleaks/tipos/vitest/build, e o design system em `frontend/src/estilo/`.

Nao entregue da F0: `alembic` rodando na venv definitiva (depende do Dia 0).

---

## F1 - Coleta minima

| Criterio de aceite (§14) | Estado |
|---|---|
| `Modelo_Tubos/data` importado: 108 img, 245 caixas, **4 blocos** | **cumprido** - conferido contra os numeros do §2.1: blocos de 2, 2, 86 e 18 imagens, 135 defeito / 110 normal |
| 4 fotos brutas de `Fotos_Tubos_2` como "sem rotulo" | **cumprido** - as 112 fotos foram importadas, 108 deduplicadas por sha256 e 4 entraram (bloco 18:33-18:36) |
| Sessoes rig-A, rig-B, celular-C, celular-D | **bloqueado** - dependem da campanha de captura, que depende dos tubos fisicos (§21.2) |

Entregue: CRUD de projeto, classes criadas a partir do `classes.txt` (mapeadas por NOME,
nunca por ordem), sessoes de captura inferidas por gap de 3 min, ingestao com
`exif_transpose` + original + versao 1600 px + thumb 320 px + sha256, importacao de pasta e
de ZIP (com protecao contra path traversal e zip bomb), galeria com filtro por sessao e por
status, e ticket HMAC para as URLs de `<img>`.

Cortado por ser M2 (ADR-001): captura pela webcam do navegador e painel de cobertura.

---

## F2 - Split e treino

| Criterio de aceite (§14) | Estado |
|---|---|
| Preset Rapido ao vivo < 3 min com progresso | **cumprido** - 8 epocas na RTX 3060 em **25 s** |
| `melhor_epoca > 0` e ficha completa | **cumprido** - melhor_epoca=8, calculada do `epochs.jsonl` |
| Teste Windows de `os.replace` verde | pendente (o mecanismo tolerante existe; falta o teste dedicado) |
| Treino offline funciona | **cumprido** - pesos e fontes pre-baixados em `weights/` e `YOLO_CONFIG_DIR` |
| `v1-oficial` (1 seed) | pendente - depende do dataset v2, que depende da campanha |

Go/no-go CUDA aprovado (17 s a epoca no coco8). Dois achados registrados na ADR:
o comando do §13 precisa de `workers=0` no Windows, e `expandable_segments` e
no-op nesta plataforma.

---

## F3 - Rotulagem

| Criterio de aceite (§14) | Estado |
|---|---|
| `.txt` identicos em formato aos do Label Studio | **cumprido** - export.zip conferido no teste |
| Editor react-konva | **cortado** pela ADR-001; o caminho e o Label Studio |
| Rotular as fotos da campanha | pendente - depende da campanha |

---

## F4 - Avaliacao, modelos e v2

| Criterio de aceite (§14) | Estado |
|---|---|
| `evaluate` em subprocesso | **cumprido** - rodou na GPU em 9 s, com matriz e curvas |
| `conf_sugerida` das classes de defeito | **cumprido** - argmax de F1, deu 0,05 no modelo de 8 epocas |
| Flag `contaminado` | **cumprido** - por sha256, com 11 testes |
| Promover / ativar com `implantacoes` e rollback | **cumprido** |
| **v2-oficial com teste congelado** | **bloqueado** - depende da campanha de captura (§21.2) |
| Pacote `my_model.zip`, latencia CPU x GPU, predizer-lote | pendente |

---

## Dia 0 - CONCLUIDO em 05/09/2026

Sem estes quatro itens nao ha venv definitiva, nem torch cu126, nem go/no-go, nem F2.

1. Rotacionar a senha do Supabase do DETEKTA e revogar chaves antigas.
2. `Remove-Item -Recurse -Force C:\projetos\DETEKTA_PY\build, C:\projetos\DETEKTA_PY\dist`
3. Python 3.11.9 do python.org em `C:\Python311` + desabilitar os App Execution Aliases.
   Hoje o `python` da maquina e o build da Microsoft Store.
4. Driver NVIDIA >= 560. Hoje esta em 555.99.

Enquanto isso, o backend e validado numa venv descartavel sem torch - o que cobre
auth, licenca e modelo de dados, mas nao cobre nada de GPU.

---

## Pendencias que bloqueiam as proximas fases

| Bloqueia | Pergunta | Status |
|---|---|---|
| F1 | §21.2 - existem tubos fisicos com e sem defeito, e quantos? Define a campanha de captura e, por consequencia, o modelo v2 da banca. | **aberta** |
| F1 | §21.1 - classes definitivas (tubos ou objeto novo) | aberta |
| F5 | §21.4 - webcam USB para o rig; orcamento para Arduino | aberta |
