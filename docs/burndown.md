# Burndown

Estado real da execucao contra o §14 do `PLANO.md`. Escopo vigente: **M-nucleo**
(ADR-001). Atualizado a cada fase; os checkpoints formais sao ao fim da F2 e da F4.

---

## Onde estamos

As oito fases estao implementadas. O que falta nao e codigo: e a campanha de captura,
os ensaios e a medicao da latencia no rig.

| Fase | O que entrega | Software | Falta o que |
|---|---|---|---|
| F0 | login, licenca, CI, ambiente | pronta | rig fisico |
| F1 | acervo de imagens, importacao, galeria | pronta | campanha de captura |
| F2 | split, dataset versionado, treino | pronta | dataset v2 da campanha |
| F3 | classes, editor de caixas, export YOLO | pronta | rotular as fotos novas |
| F4 | avaliacao, promocao, contaminacao, playground | pronta | v2-oficial com teste congelado |
| F5 | inspecao ao vivo, contagem por peca, sinais | pronta | fixtures e latencia no rig |
| F6 | dashboard, historico, CSV | pronta | teste com 3 leigos |
| F7 | roteiro da banca, scripts de demo | pronta | 2 ensaios cronometrados |
| F8 | modo celular (bonus) | pronta | internet na sala |

**O unico criterio de aceite nao cumprido** e a latencia de decisao (§14): 3064 ms
contra a meta de 500 ms. Explicacao na F5, e a conclusao vale repetir: precisa ser
medida no rig antes de virar numero de monografia.

---

## F0 - Fundacoes

| Criterio de aceite (§14) | Estado |
|---|---|
| Login funciona | **cumprido** |
| Licenca invalida bloqueia login | **cumprido** (403; testado em `tests/api/test_auth.py`) |
| `pytest tests/unit` verde no CI | **cumprido** - hoje sao 201 testes no backend e 7 no front |
| `GET /sistema/ambiente` mostra a RTX 3060 e a VRAM livre | **cumprido** - RTX 3060 Laptop, 5,38 de 6,44 GB livres, torch 2.7.1+cu126 |
| Rig portatil fotografando | **nao iniciado** - tarefa de calendario do Felipe (§14) |

**F0 fechada**, exceto o rig (tarefa fisica).

Entregaveis alem dos criterios: estrutura do repo com LFS, ADRs 001-005, licenca
Ed25519 + `emitir_licenca.py`, seed idempotente, `run_dev.ps1`, CI com ruff/pytest/
gen_openapi/gitleaks/tipos/vitest/build, e o design system em `frontend/src/estilo/`.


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

Cortado por ser M2 (ADR-001): ingestao pela webcam do navegador e painel de cobertura.
A tela `/celular` da F8 usa a camera do aparelho, mas so para DEMONSTRAR deteccao -
ela nao grava imagem no acervo, entao o corte continua valendo.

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
| Editor react-konva | **cumprido** - a ADR-006 reverteu o corte da ADR-001 a pedido do Felipe. Caixas, atalhos `1`/`2`, navegacao por seta e salvamento automatico; o Label Studio virou plano B |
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
| Playground (uma foto solta contra o modelo ativo) | **cumprido** - reposto pela ADR-006 |
| Pacote `my_model.zip`, latencia CPU x GPU, predizer-lote | pendente |

---

## F5 - Inspecao ao vivo

| Criterio de aceite (§14) | Estado |
|---|---|
| Um evento por peca, contagem por track | **cumprido** - 17 pecas / 17 eventos sobre video real |
| NC acende a lampada e chega ao webhook | **cumprido** - 10 sinais (5 NC x 2 regras), 0 falhas |
| Duas latencias por evento | **cumprido** - gravadas, com a decomposicao (permanencia x expiracao) |
| FPS registrado | **cumprido** - 26,7 medio, 25,0 minimo sobre 1280x720 |
| `latencia_decisao_ms` < 500 ms | **NAO cumprido: 3064 ms** - ver nota abaixo |
| Fixtures de contagem (`simples_10`, `reentrada_5`, `duplas_6`) | **bloqueado** - dependem do rig |

**Sobre a latencia.** Os 3064 ms sao de um video de BANCADA, onde os objetos ficam parados
2-3 s em cena. A metrica vai do primeiro frame ate o sinal, entao ela inclui a permanencia.
No rig a peca desliza e sai. Mas `t_esquece_ms` entra inteiro em toda peca e e escolha
nossa - por isso a decomposicao e gravada. **Precisa ser medida no rig antes de virar numero
de monografia.**

---

## F6 - Gestao

| Criterio de aceite (§14) | Estado |
|---|---|
| Evento aparece no dashboard | **cumprido** - 5 sessoes, 60 pecas, 16 NC, taxa 26,67% |
| CSV abre no Excel | **cumprido** - BOM UTF-8, separador `;`, decimal com virgula |
| Historico com drill-down | **cumprido** |
| Dashboard por turno (M2) | cortado pela ADR-001 |
| Teste de usabilidade com 3 leigos | pendente - tarefa de calendario |

---

## F7 - Estabilizacao e banca

| Item | Estado |
|---|---|
| `docs/roteiro_banca.md` (6 min + estendida, com plano B) | **escrito** |
| `run_demo.ps1` com checagem de CUDA e VRAM | **feito** |
| `reset_demo.ps1` | **feito** |
| README com o que a plataforma faz | **feito** |
| Ensaios cronometrados 2x | pendente - tarefa de calendario |
| Video do fluxo gravado no rig | bloqueado pelo rig |

---

## F8 - Modo celular (ADR-007)

| Item | Estado |
|---|---|
| Tela `/celular` com captura e deteccao a ~3 FPS | **feito** |
| Aviso quando nao esta em HTTPS | **feito** |
| `cloudflared` documentado no roteiro | **feito** |

E BONUS: depende de internet na sala. Se cair, a inspecao no rig segue funcionando.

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
| F1 | §21.2 - existem tubos fisicos com e sem defeito, e quantos? Define a campanha de captura e, por consequencia, o modelo v2 da banca. | **respondida** - existem e estao com o Felipe. Falta so a contagem por classe, que sai da propria campanha |
| F1 | §21.1 - classes definitivas (tubos ou objeto novo) | aberta |
| F5 | §21.4 - webcam USB para o rig; orcamento para Arduino | aberta |
