# PLANO v2 — Plataforma web "VisãoComp": pipeline YOLO ponta a ponta + gestão de inspeção (MVP para a banca)

Base: Proposta A (MVP para a banca), com os enxertos e alertas dos juízes incorporados e a **revisão da rodada 1** (viabilidade, completude, técnica e banca) aplicada. Ambiente-alvo: notebook Windows 11, RTX 3060 Laptop 6 GB, Python 3.11.9 (build do python.org), Node 20.14, sem Docker. Idioma da UI, do código de domínio e da documentação: português do Brasil. Data de referência do plano: **05/09/2026** (semana 1 = 08/09).

---

## 1. Resumo executivo

**O que é.** Uma aplicação web local (um único processo `uvicorn` servindo API FastAPI + build React, acessível em `http://localhost:8000`) que reúne, em telas sem código, todo o fluxo do vídeo do Edje Electronics — coletar imagens → rotular caixas → dividir dataset → treinar YOLO11 na GPU local → avaliar → promover modelo → inferência ao vivo com contagem por peça — e acrescenta a "plataforma de gestão" do plano de negócios: dashboard de não conformidades (NC) por linha (e turno), histórico com evidência, cadastro de projeto/classes/câmeras/regras de saída sem código, sinal de saída de NC (lâmpada virtual, webhook assinado; serial/Arduino se sobrar tempo) e licença por empresa.

**Para quem.** Persona central: administrador/engenheiro de processo de uma PME de plásticos ou metal-mecânica sem especialista em IA (o "cliente autônomo" da E2 §3.1). Personas secundárias: supervisor de qualidade, operador de linha, fornecedor (DETEKTA) e a banca do TCC.

**Decisão de arquitetura em 5 linhas.**
1. Um processo, uma máquina, uma pasta: FastAPI + SQLite (WAL) + `storage/` em disco; sem Docker, Redis, Postgres ou nuvem no MVP.
2. A API é o único escritor do banco; treino/avaliação/export rodam em subprocessos CUDA que só escrevem arquivos (`progress.json`, `epochs.jsonl`, `done.json`), importados pelo `TrainingScheduler` (thread daemon). Toda telemetria do worker é *best-effort*: nunca derruba um treino.
3. Inferência ao vivo em `app/inference/` (thread `CameraWorker` + thread *grabber* por fonte, sem importar FastAPI/SQLAlchemy), com ByteTrack alimentado em `conf=0,10` (= `track_low_thresh`) e veredito por peça por `conf_max_nc` (máximo entre classes `eh_defeito`) + `fracao_nc_min`; duas latências por peça: `latencia_frame_ms` (frame de confirmação → sinal) e `latencia_decisao_ms` (primeiro frame do track → sinal, o "tempo de resposta").
4. Ultralytics 8.3.168 faz o trabalho pesado (`train/val/predict/track/export`); a plataforma orquestra, registra proveniência e exibe. A GPU de 6 GB é orçada com `torch.cuda.mem_get_info()` antes de cada decisão (treinar, inspecionar, sugerir caixas).
5. Multi-tenant barato (`empresa_id` em tudo), RBAC de 3 perfis, licença Ed25519 mínima verificável offline (assinatura + validade; limites e revogação ficam para depois).

**Escopo em dois níveis (§3.3).** *M-núcleo* = o que precisa existir mesmo no pior prazo: fluxo do vídeo ponta a ponta + inspeção com contagem por peça + lâmpada virtual/webhook + dashboard por linha + histórico/CSV + relatório de treino + licença mínima (≈ 40 dias-dev). *M-banca* = o restante do M (≈ 20 dias-dev). Orçamento total realista: **65 dias-dev** (§14), decidido contra a data da banca na semana 1.

**O que será demonstrado na banca.** Dois roteiros ensaiados e cronometrados (`docs/roteiro_banca.md`):
- **Demo de 6 min (padrão)**: no primeiro slide, disparar o treino "Rápido" (yolo11n, 8 épocas, ~2–3 min) para ele terminar durante a fala → inspeção ao vivo no rig portátil com o modelo **v2** (treinado com fotos do rig): contagem por peça, evento NC com recorte, lâmpada virtual + webhook (LED Arduino só se o item S tiver sido feito), tempo de resposta em ms no HUD → dashboard por linha com o evento recém-criado → abrir o run v2-oficial (curvas, matriz, painel de rigor, comparação de seeds) → mostrar o "Rápido" concluído. Coleta e rotulagem entram como vídeo de 40 s dentro dos slides.
- **Demo estendida (se a banca pedir)**: capturar 5 fotos pela webcam → rotular com pré-anotação → prévia do split por sessão → CSV → pacote `my_model.zip` rodando `yolo_detect.py` fora da plataforma.
Plano B em cada passo: run pré-executado, fonte "arquivo de vídeo" já selecionada, vídeo gravado do fluxo completo no rig. A inspeção só é iniciada **depois** que o Rápido terminar (ou com a GPU comprovadamente com ≥ 1,5 GB livres), para nunca cair em CPU na frente da banca.

---

## 2. Contexto: o que já existe e o que muda

### 2.1 O que existe

| Ativo | Estado verificado | Uso no plano |
|---|---|---|
| `C:/projetos/DETEKTA_PY` (app desktop PyQt5, jul–nov/2025) | Funciona parcialmente: login/licença, inspeção com dedupe temporal por nome de classe, cadastros; histórico e cronograma simulados; "Re-Treinamento" nunca implementado; **credencial hardcoded** de banco em `core/cloud.py` e embutida em `build/` e `dist/main.exe`; contagem por nome de classe; `erros_detectados=0` sempre; a cópia de `yolo_detect.py` em `modelo_ia/` **não é a original** (prints em pt-BR adicionados) e ignora `--thresh` | Reaproveitar a **semântica** (empresas/usuários/perfis, sessão de inspeção, evento com evidência, licença validada com carência, dedupe → tracking). Descartar o código. `yolo_detect.py` do pacote é baixado do repositório do Edje, não copiado daqui. |
| `modelo_ia/my_model_tubos.pt` (26/08/2025, ultralytics 8.3.186, yolo11s, 60 ép., batch 16, imgsz 640) | Carrega no 8.3.168; classes `0 Tubo Com Defeito`, `1 Tubo Normal`; **sem `results.csv`, sem curvas, sem split registrado**; `epoch=-1` no checkpoint (efeito do `strip_optimizer`). `yolo val` sobre as 108 imagens (todas vistas no treino): mAP50-95 0,803 — **número contaminado** | Entra no seed como modelo **v0 "importado (Colab)"**, `metricas_json = null`, toda avaliação marcada `contaminado=true`. Nunca citado como resultado. |
| `modelo_ia/train3/` + `my_model.pt` (21/04/2025, 8.3.112) | **É o modelo de GÉIS energéticos (6 classes)**, não de tubos. Métricas P 0,850 / R 0,848 / mAP50 0,846 / mAP50-95 0,543 (época 35) pertencem aos géis. `EXISTING_CODE.md` está errado nesse ponto | Entra no seed **como item S** ("Exemplo: géis (outro domínio)", badge "demonstração de generalidade", ocultável com `--sem-geis`) para demonstrar galeria de curvas/matriz importadas. Métricas de géis nunca aparecem no capítulo de tubos. |
| `C:/projetos/Modelo_Tubos/data` (export YOLO do Label Studio) | 108 JPG iPhone 4032 px, 108 `.txt`, 245 caixas (135 defeito / 110 normal), `classes.txt`, `notes.json`; **uma única sessão real** (26/08/2025, 17:58–18:51). Por gap > 3 min há **4 blocos: 2, 2, 86 e 18 imagens** (gaps de 29,9 / 8,7 / 5,3 min) — não os "3 blocos A/B/C" assumidos antes | Importado no seed com 4 `sessoes_captura` (blocos B1–B4). Único split por sessão possível hoje: B4 (18 img, ~45 caixas) como validação; sem teste independente. Justifica a **campanha de captura nova com o rig** (§14). |
| `C:/projetos/Fotos_Tubos_2` (112 fotos brutas) | Mesma sessão; 4 fotos (18:33–18:36) não rotuladas | Entram como "sem rótulo" para demonstrar o passo Label. |
| `demo1.avi` (géis, 44 MB) | Vídeo de bancada | Fonte "arquivo" para testar a inspeção sem câmera (projeto Géis, S). |
| Documentos do TCC | `treino.md` (metodologia; classes ainda "[DESCREVER AQUI AS CLASSES]"; diz que o treino foi no Colab por falta de GPU), `entrega2.md`/`entrega3.md` (plano de negócios, autores Guilherme e Laura) | O plano gera as evidências da monografia (§20) e agenda a **revisão do texto** do treino.md (§14). |
| Ambiente | `torch 2.7.1+cpu` (CUDA indisponível), ultralytics 8.3.168, opencv 4.11, label-studio 1.20, Node 20.14, sem Docker; **Python 3.11 é o build da Microsoft Store** (site-packages em `LocalCache`, App Execution Alias); `sqlite3.exe` não existe no PATH; driver NVIDIA 555.99; área de trabalho já ocupa ~0,9 GB dos 6 GB de VRAM | Dia 0: instalar Python 3.11.9 do python.org em `C:\Python311`, atualizar o driver NVIDIA, criar a venv e reinstalar torch cu126 com go/no-go (§13). Backup do SQLite via módulo `sqlite3` do Python. |

### 2.2 O que muda em relação ao DETEKTA

| DETEKTA (antigo) | VisãoComp (novo) |
|---|---|
| Desktop PyQt5 + PyInstaller (300 MB, banco perdido no `_MEIPASS`) | Web local (navegador), um processo, dados em `storage/` |
| Treino no Colab, `.pt` copiado à mão, sem proveniência | Treino na RTX 3060 dentro da plataforma; todo modelo nasce de `treino ← dataset(split) ← imagens/sessões`; Colab vira fallback com export `data.zip` e import `my_model.zip` |
| Contagem por nome de classe, dedupe de 1 s | Contagem por `track_id` (ByteTrack), 1 evento por peça, veredito por fração de NC e confiança das classes de defeito |
| `erros_detectados = 0` sempre | `nao_conforme` deriva de `classes.eh_defeito`; sinal de saída real |
| Credencial de banco no código e no `.exe` | Segredos só em `.env`; cliente nunca fala com banco remoto |
| Licença `sha256(nome-id)` forjável | Licença assinada Ed25519 (chave privada só no fornecedor); revogação = validade curta + reemissão |
| Histórico/cronograma simulados | Nenhuma tela com dado fictício; seed marcado `sessoes_inspecao.origem=demo` (filtro "ocultar demo" no dashboard) |
| Perfis por menu escondido | RBAC no backend, filtro por `empresa_id` do token |
| **Cronograma** (produto × linha × data, simulado) | **Removido** do MVP: turnos ficam em `linhas.turnos_json` e o projeto é escolhido ao iniciar a inspeção; agenda de produção é "Could" (§22) |
| **Gerenciar Empresas** (ativar/desativar, validade da licença, Supabase) | **Substituído** pela CLI `scripts/emitir_licenca.py` + tabela `licencas` (tenant único no MVP); console do fornecedor em trabalhos futuros (§22) |

---

## 3. Objetivos e escopo

### 3.1 Tabela "vídeo → plataforma"

Legenda: **M¹** = M-núcleo (entra mesmo no pior prazo); **M²** = M-banca (M, mas cortável se a data apertar — ordem de corte em §14); **S** se sobrar tempo na fase; **C** could; **F** fora do MVP.

| Etapa do vídeo | Recurso do vídeo / `yolo_detect.py` | Na plataforma | Prio |
|---|---|---|---|
| Gather (0:57) | Fotos no celular → `images/` | Upload em lote (arquivos/ZIP), `exif_transpose`, versão de trabalho 1600 px + **original guardado** em `originals/` (`config_json.guardar_original`, padrão `true` para upload/import), sha256, thumb 320 px, escolha/criação de sessão de captura | M¹ |
| Gather | Webcam | Captura pela webcam do navegador (`getUserMedia`), foto/rajada, "nova sessão" ou "continuar sessão existente", checklist de diversidade; `track.stop()` em todas as tracks ao fechar | M² |
| Gather | — | Importar pasta/ZIP YOLO (Label Studio) com relatório e sessões inferidas por timestamp (gap > 3 min) | M¹ |
| Gather | — | "Capturar frame" / "Marcar erro" na inspeção: frame limpo + caixas do modelo viram imagens `status=rascunho` na sessão da inspeção (fecha o ciclo do treino.md §10) | M² |
| Gather | — | `FrameSampler` automático (frames incertos 0,30–0,60, NC, a cada N s) | S |
| Gather | — | Painel de cobertura (imagens, caixas por classe, por sessão, alertas "1 sessão" / "< 200 imagens" / "sessões na mesma cena") | M² |
| Gather | — | Vídeo → frames | F |
| Label (2:13) | Label Studio: caixas, classes, export YOLO | Editor react-konva (desenhar/mover/redimensionar/apagar, `1..9`, `←/→`, zoom, "sem objetos", `Ctrl+S`) | M² |
| Label | Label Studio | Fallback **de mão única**: rotular no Label Studio 1.20 já instalado a partir das fotos originais → exportar YOLO → "Importar ZIP" | M¹ |
| Label | Configurar labels | CRUD de classes com cor e `eh_defeito`, `class_id` estável | M¹ |
| Label | `labels/*.txt`, `classes.txt`, `notes.json` | Regenerados a cada salvamento; banco é a fonte da verdade | M¹ |
| Label | — | "Sugerir caixas" com modelo ativo (pré-anotação unitária, mapeada **por nome de classe**) | M² |
| Label | — | "Sugerir para todas sem rótulo" (job em lote) | S |
| Label | — | Lint de rótulos (sem rótulo, caixa minúscula, duplicada, desbalanceamento) | S |
| Train (8:45) | `!nvidia-smi` | Card "Ambiente" (`torch.cuda.is_available()`, GPU, **VRAM livre real** via `mem_get_info`, versões, treinos `executando` órfãos com "Forçar parada"); bloqueia treino GPU se falso | M¹ |
| Train | `train_val_split.py --train_pct 0.9` | Dataset versionado e **materializado** (`datasets/vN/images` = hardlinks NTFS, `datasets/vN/labels` = cópia congelada): modo Aleatório (seed) ou Por sessão (recusa com 1 sessão) | M¹ |
| Train | `create_data_yaml` | `data.yaml` com `path` absoluto e `names` dict, validado com `check_det_dataset` | M¹ |
| Train | `yolo detect train data=... model=yolo11s.pt epochs=60 imgsz=640` | Formulário com presets Rápido/Padrão/Preciso + avançado; `comando_equivalente` gravado e exibido | M¹ |
| Train | Célula do Colab rodando | Fila (1 por vez) + subprocesso CUDA; progresso por SSE (época, batch, losses, mAP, ETA, log); cancelar suave/forçado | M¹ |
| Train | `runs/detect/train/*` | Galeria de artefatos (results.png, matriz, PR/F1, labels.jpg, train_batch, val_batch), ficha do experimento (args.yaml + comando + hash do dataset), pesos | M¹ |
| Train | — | Histórico de runs; comparação em **tabela** (grupos/seeds com média ± desvio) | M² |
| Train | — | Comparação com curvas sobrepostas | S |
| Train | Todo o notebook | Fallback Colab: baixar `data.zip` (já dividido, **sem** célula de split no notebook); importar `my_model.zip` como run `origem=colab` | M² |
| Train | — | Gerar `colab.ipynb` pré-preenchido | S |
| Train | — | Re-treino a partir de `best.pt` anterior | S |
| Test | Métricas ao fim do treino | "Avaliar" modelo × dataset × partição em subprocesso (`model.val`): geral, por classe, matriz (PNG do Ultralytics), `conf_sugerida` (argmax F1 das classes de defeito), flag `contaminado`, painel de rigor, linha "IoU NMS 0,7 · IoU métrica 0,5 / 0,5:0,95" | M¹ |
| Test | — | Matriz de confusão interativa | S |
| Test | — | Comparação v0 × v1 × v1-aleatório × v2 na mesma validação; **generalização entre sessões** (figura-chave da monografia, §20) | M² |
| Test | `yolo predict source=validation save=True` | `POST /modelos/{id}/predizer-lote {dataset_id, particao}` → galeria de JPGs anotados da partição + aba "Validação visual" com `val_batch*_labels/pred.jpg` (versão mínima do treino.md §10) | M² |
| Test | — | Tabela de latência CPU × GPU (`model.val(device=cpu)` + predição em 30 imagens) — a "métrica de implantação" do treino.md §11 | M² |
| Test | — | Galeria GT × predição com slider de limiar; análise FP/FN por imagem (IoU 0,5) | S |
| Test | `--source imagem` | Playground: imagem (imediato) | M² |
| Test | `--source pasta/vídeo` | Playground: pasta/vídeo (job com progresso, CSV) | S |
| Deploy (16:23) | `my_model.pt` copiado | Promover `best.pt` como vN; ativar por projeto; tabela `implantacoes` com motivo; rollback | M¹ |
| Deploy | `--source usb0 --resolution WxH` | Cadastro de câmera (USB/arquivo, resolução, linha), "Testar captura" (grava `testada_em`) | M¹ |
| Deploy | — | Fonte RTSP | S |
| Deploy | Janela OpenCV com caixas/FPS/contagem | Tela de inspeção: MJPEG (ticket assinado) + HUD por WS (FPS, tempo de resposta p50/p95, contagem, NC), slider de limiar | M¹ |
| Deploy | `object_count` | Contagem por peça: ByteTrack em conf 0,10, confirmação por tempo/frames, veredito por `conf_max_nc`/`fracao_nc_min`, estado `indeterminada` | M¹ |
| Deploy | — | Eventos com recorte e carimbos de tempo (duas latências) | M¹ |
| Deploy | — | Revisão humana de eventos (confirmar/rejeitar) | S |
| Deploy | — | Regras de saída no-code: lâmpada virtual, webhook (HMAC) | M¹ |
| Deploy | — | Serial/Arduino (pulso, atraso, estado seguro, ACK, handshake) + firmware | S |
| Deploy | `--record` | Gravar `.avi` MJPG | C |
| Deploy | `yolo export` | "Exportar ONNX" (export em CPU, validado no onnxruntime) | S |
| Deploy | `my_model.zip` | "Baixar pacote de implantação" (`my_model.zip` com `yolo_detect.py` original do Edje + patch mínimo do `--thresh` + `amostras/`) | M² |
| Deploy | Webcam do navegador como fonte de inferência | — | F |
| Deploy | `picamera0`, NCNN/TensorRT, agente edge | — | F |

### 3.2 Tabela "plano de negócios → plataforma"

| Requisito (E2/E3) | Na plataforma | Prio |
|---|---|---|
| Plataforma de gestão: acompanhar resultados | Dashboard (KPIs, Pareto por classe, série temporal, tempo de resposta p50/p95, sinais, modelo ativo) com filtros projeto/linha/câmera/período | M¹ |
| | Filtro por turno (turno derivado por evento), comparação com período anterior, "custo evitado estimado" (parâmetro do cliente, seed nulo) | M² |
| Administrar dados | Histórico de sessões e eventos com drill-down; CSV | M¹ |
| | Relatório de treino imprimível (evidência da monografia) | M² |
| | Relatório de sessão imprimível | S |
| Configurar sem código (low-code/no-code) | Todos os cadastros por formulário; glossário e ajuda contextual | M¹ |
| | Checklist de onboarding no card do projeto (8 passos derivados do estado) | S |
| Sinal de saída de NC conectável a automação | Regras de saída (classes, conf mínima, frames mínimos, cooldown, atraso, pulso) → lâmpada virtual / webhook assinado; `logs_saida` com latência | M¹ |
| | Serial/Arduino com ACK | S |
| Tempo real | Tempo de resposta por peça (`primeiro_ts → t_sinal`), meta por linha, alerta | M¹ |
| Autonomia do cliente | Teste de usabilidade com **3 leigos** (Guilherme, Laura + 1; critério: criar classe, rotular 5 fotos, disparar treino rápido e configurar regra em < 15 min sem ajuda) ao fim da F6 | M² |
| Licença de software (receita) | Licença Ed25519 mínima por empresa (assinatura + `exp` + carência offline 7 dias), `emitir_licenca.py`; revogação = `exp` curto + reemissão | M² |
| | Limites de câmeras/projetos, lista de revogação assinada | S |
| Modularidade de hardware | Entidade `linhas` (turnos JSON, meta de latência, custo unitário de NC) e `cameras` por linha; multi-câmera simultânea | M¹ (cadastro) / F (multi-câmera) |
| Segurança cibernética (ameaça E3) | On-premise, argon2, JWT, RBAC, ticket de stream, webhook HMAC, segredos em `.env`, uploads validados, fonte de vídeo restrita ao `storage/` | M¹ |
| | Rate limit no login; backup por script | M² |
| | Refresh token rotativo, auditoria, retenção noturna, backup agendado | S |
| Multiempresa / console do fornecedor | `empresa_id` em tudo; console do fornecedor e impersonação | M¹ (coluna) / F (console) |
| Validação em ambiente real | Rig físico **portátil** montado nas semanas 1–2, campanha de captura no rig, vídeos-fixture de contagem | M¹ (rig) |

### 3.3 MoSCoW em dois níveis

- **M-núcleo (≈ 40 dias-dev; nunca cortar):** fluxo do vídeo ponta a ponta (upload/import → rotular no editor *ou* no Label Studio → split por sessão materializado → treino com progresso → avaliar → promover/ativar → pacote) + inspeção ao vivo com contagem por peça e duas latências + lâmpada virtual + webhook + dashboard por linha + histórico/CSV + relatório de treino + licença mínima + rig + campanha de captura + **modelo v2 com teste congelado** + fixtures de contagem + vídeo do plano B.
- **M-banca (≈ 20 dias-dev; corta na ordem de §14):** captura pela webcam, painel de cobertura, editor react-konva (com LS como fallback), pré-anotação unitária, tabela de comparação de runs com seeds, `data.zip`/import `my_model.zip`, predizer-lote sobre partição, tabela de latência CPU × GPU, playground de imagem, "Capturar/Marcar erro" → dataset, dashboard por turno, relatório de treino imprimível, rate limit, backup por script, teste de usabilidade com 3 pessoas, 3 seeds do v2-oficial (custam GPU de madrugada, não dias-dev).
- **Should:** FrameSampler automático, lint de rótulos, sugerir em lote, galeria GT × predição, análise FP/FN, matriz interativa, curvas sobrepostas, `colab.ipynb`, re-treino incremental, export ONNX, serial/Arduino + firmware, modo quiosque completo com PIN, RTSP, revisão humana de eventos, relatório de sessão, auditoria, refresh token rotativo, retenção noturna, backup agendado, checklist de onboarding, limites/revogação de licença, projeto Géis no seed, playground pasta/vídeo, HEIC.
- **Could:** gravação `.avi`, MQTT, Modbus TCP, linha/zona de contagem (`ObjectCounter`), export OpenVINO/NCNN, cronograma de produção, alertas por e-mail.
- **Won't (MVP):** Postgres, Docker, nuvem, agente edge, WebRTC, LS embutido, k-fold automático (o leave-one-session-out do v2 cobre a ideia), drift, console multiempresa, LGPD formal além da retenção mínima.

---

## 4. Personas e perfis de acesso

Perfis no MVP: `admin` (administrador da empresa cliente; na demo também faz o papel do fornecedor), `supervisor`, `operador`. Um único tenant seed ("Demo"). O perfil `fornecedor` (superadmin) fica como enum reservado, sem telas.

| Funcionalidade | admin | supervisor | operador |
|---|---|---|---|
| Projetos, classes, sessões, imagens, rotulagem | CRUD | CRUD | ver |
| Datasets, treinos, avaliações, promoção/ativação de modelo | CRUD | CRUD | ver |
| Playground (testar imagem) | sim | sim | sim |
| Inspeção ao vivo: iniciar/pausar/encerrar, marcar erro, capturar frame | sim | sim | sim (só `modo=linha` com o modelo ativo do projeto) |
| Inspeção: escolher `modelo_id` (só em `modo=teste`), mudar limiar/regra durante a sessão | sim | sim | não |
| Revisão de eventos (S) / enviar ao dataset | sim | sim | não |
| Dashboard, histórico, relatórios, CSV | sim | sim | só as próprias sessões |
| Câmeras, linhas, regras de saída | CRUD | CRUD | ver |
| Usuários, PIN de operador (S) | CRUD | não | trocar o próprio PIN |
| Empresa e licença | ver/colar chave | ver | não |
| Auditoria (S) | ver | não | não |

Implementação: dependência `require_roles("admin","supervisor")` no FastAPI; toda consulta filtra `empresa_id` do token; operador vê `sessoes_inspecao.operador_id == usuario.id`. Em `POST /inspecoes`, `modelo_id` só é aceito de admin/supervisor e apenas em `modo=teste`; em `modo=linha` a API ignora o campo e usa `projetos.modelo_ativo_id` (teste em `tests/api/test_inspecoes.py`).

---

## 5. Arquitetura e stack

### 5.1 Componentes

| Componente | Responsabilidade | Tecnologia |
|---|---|---|
| SPA (navegador) | Todas as telas; editor de caixas; captura de fotos pela webcam; consumo de MJPEG/WS/SSE; painel "Tarefas em execução"; modo quiosque (variante CSS da tela de inspeção, S) | React 18 + Vite + TS + Tailwind, react-konva, Recharts, react-query, zustand |
| API `app` (1 processo uvicorn) | REST/JSON, JWT, RBAC, licença, uploads, geração de `labels/*.txt`/`classes.txt`/`data.yaml`, fila de treino, importação de artefatos, arquivos autenticados, build do front; **único escritor do SQLite**; `os.environ.setdefault("YOLO_CONFIG_DIR", ...)` e `ultralytics.settings.update(sync=False)` em `app/config.py` antes de qualquer `import ultralytics` | FastAPI 0.115 + SQLAlchemy 2.0 + Alembic |
| `TrainingScheduler` (**thread daemon** iniciada na `lifespan`, tick de 2 s — I/O de arquivo e SQLite fora do event loop) | Lança o próximo job `na_fila` como subprocesso; importa `progress.json`/`epochs.jsonl`/`done.json` para `treino_epocas`/`treinos`; watchdog por `Popen.poll()` + (`pid`, `create_time`); descarrega modelos do cache da API antes de lançar um treino; mesmo mecanismo para jobs de avaliação/predição em lote/export | `subprocess.Popen`, `psutil` |
| Workers (`app.workers.train/evaluate/predict_folder/export`) | Processos CUDA separados; só escrevem arquivos na pasta do job (escrita tolerante a `PermissionError`, callbacks nunca lançam); respeitam `CANCEL`; medem VRAM livre antes de começar | Ultralytics 8.3.168 + torch cu126 |
| `app/inference/` (`CameraWorker` thread + `Grabber` thread por fonte + `FrameHub` + `PieceTracker` + `RuleEngine` + `OutputDispatcher`; `FrameSampler` S) | Captura (sempre o último frame), `model.track`, veredito por peça, carimbos de latência, evidências, regras e sinais; **sem importar FastAPI/SQLAlchemy** (recebe callbacks e uma `queue.Queue`); documentado como extraível para processo `visao-station` (trocar `queue.Queue` por `multiprocessing.Queue` se o FPS medido no dia 1 da F5 for < 15) | OpenCV 4.11, Ultralytics, httpx, pyserial (S) |
| `EventWriter` (thread na API) | Consome a fila do worker, grava `eventos`/`imagens` (capturas)/`logs_saida` em lote; ids UUID gerados no worker → gravação idempotente; deriva `eventos.turno` por `resolve_turno(linha, evento.ts)` | SQLAlchemy |
| Storage | `storage/<empresa_slug>/<projeto_slug>/{originals,images,thumbs,labels,datasets,runs,models,inspecoes}`; `storage/<empresa_slug>/videos/` (fontes `arquivo`); `storage/app.db` | sistema de arquivos |
| Hardware/externos | Webcam USB no rig portátil, endpoint webhook, Arduino + LED/relé (S), Google Colab (fallback) | — |

### 5.2 Diagrama

```mermaid
flowchart LR
  subgraph NAV["Navegador (React SPA)"]
    UI["Telas: Dataset, Rotular, Datasets, Treinos, Modelos, Testar, Inspecao, Dashboard, Historico, Config"]
    KONVA["Editor de caixas (react-konva)"]
    CAMNAV["getUserMedia (fotos)"]
    KIOSK["Modo quiosque (S)"]
  end
  subgraph API["uvicorn (FastAPI) - unico escritor do SQLite"]
    REST["Routers /api/*"]
    AUTH["JWT + RBAC + licenca Ed25519 + tickets"]
    SCHED["TrainingScheduler (thread, 2 s): Popen + importa arquivos"]
    EW["EventWriter (thread, fila -> banco)"]
    HUB["FrameHub: ultimo JPEG + JSON"]
    STATIC["StaticFiles frontend/dist"]
  end
  subgraph INF["app/inference (sem FastAPI/SQLAlchemy)"]
    GRAB["Grabber (thread): sempre o ultimo frame"]
    CW["CameraWorker (thread)"]
    PT["PieceTracker: ByteTrack conf 0.10, veredito por peca"]
    FS["FrameSampler (S)"]
    RE["RuleEngine + OutputDispatcher"]
  end
  subgraph WORKERS["Subprocessos CUDA (so escrevem arquivos)"]
    TRAIN["app.workers.train -> progress.json, epochs.jsonl, done.json"]
    EVAL["app.workers.evaluate -> done.json"]
    PRED["app.workers.predict_folder"]
    EXP["app.workers.export (S)"]
  end
  subgraph DISK["storage/"]
    DB[("app.db (WAL)")]
    IMGS["originals/ images/ thumbs/ labels/"]
    DS["datasets/vN/{images (hardlinks), labels (copia)}, train.txt, data.yaml"]
    RUNS["runs/<treino>/train/ results.csv best.pt"]
    MODELS["models/vN/best.pt (+ onnx S)"]
    INSP["inspecoes/<id>/crops frames"]
  end
  subgraph HW["Hardware / externos"]
    USB["Webcam USB / arquivo (RTSP S)"]
    ARD["Arduino LED/rele (S)"]
    WH["Webhook HTTP (X-Signature HMAC)"]
    COLAB["Google Colab (fallback)"]
  end
  UI -->|REST| REST
  UI -->|"SSE /treinos/{id}/eventos"| REST
  UI -->|"MJPEG ?t=ticket + WS JSON"| HUB
  KONVA --> REST
  CAMNAV --> REST
  REST --> AUTH
  REST --> DB
  REST --> IMGS
  REST --> DS
  SCHED -->|Popen| TRAIN
  SCHED -->|Popen| EVAL
  SCHED -->|Popen| PRED
  SCHED -->|Popen| EXP
  TRAIN --> RUNS
  SCHED -->|"le arquivos"| RUNS
  SCHED --> DB
  RUNS -->|promover| MODELS
  GRAB --> USB
  GRAB --> CW
  CW -->|"YOLO(models/vN).track"| MODELS
  CW --> PT --> FS
  PT --> RE
  CW --> HUB
  PT -->|"fila (UUID)"| EW
  FS -->|fila| EW
  RE -->|fila logs| EW
  EW --> DB
  EW --> INSP
  RE --> ARD
  RE --> WH
  RE -->|lampada| HUB
  REST -.->|data.zip| COLAB
  COLAB -.->|my_model.zip| REST
  STATIC --> UI
```

**Sequência de uma peça:** grabber → último frame + `t_captura` (instante em que o frame ficou disponível no software) → `model.track(conf=0,10, persist=True)` → `t_inferencia` → `PieceTracker` acumula votos/confs por `track_id` (guarda `primeiro_ts`) → após `t_confirmacao_ms` ou `frames_confirmacao` (o que vier primeiro): veredito (`nao_conforme = fracao_nc ≥ fracao_nc_min and conf_max_nc ≥ conf_operacao`; se NC, `classe_final` = classe `eh_defeito` majoritária; senão, voto majoritário) → `t_decisao` → `Evento` (UUID, recorte JPEG) na fila → `RuleEngine` avalia regras sobre `classe_final` (conf, frames, cooldown, `atraso_ms`) → `OutputDispatcher` executa (lâmpada/webhook; serial S), registra `t_sinal` → `EventWriter` grava `eventos` + `logs_saida` com `latencia_frame_ms` (= `t_sinal − t_captura` do frame de confirmação; "custo por frame") e `latencia_decisao_ms` (= `t_sinal − primeiro_ts`; "tempo de resposta", a que o HUD, o dashboard, a meta por linha e a monografia usam) → HUD via WS mostra p50/p95 → dashboard lê por polling de 5 s.

### 5.3 Stack com versões e justificativa

**Por que Python no backend.** Ultralytics, torch, OpenCV e o script do vídeo são Python; treino/inferência não têm equivalente em Node. FastAPI é a stack que o autor já domina (projetos Tigela/cadeoCarro), gera OpenAPI para tipar o front e roda um único processo no Windows sem Docker.

Backend (Python 3.11.9 **do python.org**, venv `backend/.venv`):

| Pacote | Versão | Justificativa |
|---|---|---|
| `torch` / `torchvision` | `2.7.1+cu126` / `0.22.1+cu126` | Mesmas versões já instaladas (build CPU); só troca a build. Driver NVIDIA atualizado no Dia 0 (≥ 560; atuais ≥ 580) elimina a dependência de compatibilidade de versão menor. Fallback `2.6.0+cu124` / `0.21.0+cu124` só se o driver não puder ser atualizado. |
| `ultralytics` | `==8.3.168` | Já instalado e validado com `my_model_tubos.pt`; traz `bytetrack.yaml`, callbacks, `check_det_dataset`, `strip_optimizer`, `ultralytics.data.split.autosplit`. Pinado para o TCC (decisão em `docs/decisoes.md`). |
| `opencv-python` | `4.11.0.86` | `CAP_DSHOW`, `imencode`, `VideoWriter`. |
| `fastapi[standard]` | `0.115.x` (último patch) | Inclui uvicorn, python-multipart, httpx. |
| `uvicorn` | `0.34.x` | Servidor único. |
| `sqlalchemy` | `2.0.x` | ORM `Mapped[]`, sessões síncronas em endpoints `def`. |
| `alembic` | `1.16.x` | `render_as_batch=True` para SQLite. |
| `pydantic` / `pydantic-settings` | `2.11.x` / `2.9.x` | Schemas e `.env`. |
| `pyjwt[crypto]` + `cryptography` | `2.10.x` / `45.x` (último patch) | JWT HS256 de sessão; **EdDSA (Ed25519)** para licenças. |
| `pwdlib[argon2,bcrypt]` | `0.2.x` | Hash argon2 (bcrypt legado aceito). |
| `slowapi` | `0.1.9` | Rate limit no login (5/min por IP) — M². |
| `pillow` (+ `pillow-heif` opcional, S) | `11.x` | Resize, `exif_transpose`, thumbs. |
| `numpy` | `>=1.26,<2.3` | Compatível com torch 2.7 / ultralytics 8.3.168. |
| `pandas` | `2.2.x` | `results.csv`. |
| `pyyaml` | `6.0.2` | `data.yaml` (`allow_unicode=True`). |
| `sse-starlette` | `2.3.x` | Progresso do treino. |
| `httpx` | `0.28.x` | Webhook. |
| `pyserial` | `3.5` | Arduino (S). |
| `psutil` | `7.0.x` | Watchdog/kill de subprocessos, `create_time`. |
| `pywin32` | opcional | Job Object (`JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`) para matar filhos junto com a API — S. |
| `onnx` + `onnxslim` + `onnxruntime` | `1.17.x` / `>=0.1.59` / `1.21.x` | Export ONNX offline (S) — pinados para o Ultralytics não rodar `pip install` implícito no meio do job. |
| `pytest` + `pytest-cov` | `8.3.x` / `6.1.x` | Testes. |
| `ruff` | `0.11.x` | Lint/format. |

**Arquivos de dependências (separados para a CI não baixar 3 GB de CUDA):**
- `requirements.txt` — a aplicação, **sem torch**;
- `requirements-gpu.txt` — `--index-url https://download.pytorch.org/whl/cu126` + `torch==2.7.1+cu126 torchvision==0.22.1+cu126` (máquina de desenvolvimento/demo);
- `requirements-ci.txt` — `--index-url https://download.pytorch.org/whl/cpu` + `torch==2.7.1+cpu torchvision==0.22.1+cpu` (GitHub Actions).
Antes da F0: `pip index versions <pkg>` / `npm outdated` para subir ao último patch das mesmas linhas; `torch 2.7.1+cu126`, `ultralytics 8.3.168` e `react-konva 18.2.10` ficam fixos (registrado em `docs/decisoes.md`).

Frontend (Node 20.14, npm 10.7):

| Pacote | Versão | Justificativa |
|---|---|---|
| `react` / `react-dom` | `18.3.1` | Conhecido pelo dev. |
| `vite` | `6.3.x` | Proxy `/api` → `:8000`; build em `frontend/dist`. |
| `typescript` | `5.8.x` | Tipos gerados de `openapi.json` com `openapi-typescript 7.x` (gerado **sem servidor** por `scripts/gen_openapi.py`). |
| `tailwindcss` | `3.4.x` | Versão que o dev já usa. |
| `react-router-dom` | `6.30.x` | Rotas por projeto/aba e `/kiosk` (S). |
| `@tanstack/react-query` | `5.76.x` | Cache, invalidação, polling 5 s. |
| `react-konva` / `konva` | `18.2.10` / `9.3.x` | Editor de caixas. |
| `recharts` | `2.15.x` | Curvas por época, séries, Pareto. |
| `zustand` | `5.0.x` | Estado do editor e da inspeção. |
| `lucide-react` | `0.503.x` | Ícones. |
| `vitest` | `3.x` | 2–3 testes do editor (conversão px↔normalizado) e do mapeamento de classes. |

Ferramentas: Git + GitHub (`gh`) com **Git LFS** para `docs/runs_oficiais/**/best.pt`, scripts PowerShell (`run_dev.ps1`, `run_demo.ps1`, `reset_demo.ps1`, `backup.ps1` → `scripts/backup.py`), Label Studio 1.20 (fallback do editor), GitHub Actions (lint + testes unitários sem GPU), Arduino IDE 2 (firmware de 40 linhas, S).

---

## 6. Módulos detalhados

### 6.1 Projetos & classes

- `projetos`: nome, slug, descrição, `conf_padrao` (0,50; substituído por `conf_sugerida` do modelo ativo quando existir), `modelo_ativo_id`, `frames_confirmacao` (5), `t_confirmacao_ms` (200), `fracao_nc_min` (0,40), `t_esquece_ms` (1000), `conf_tracker` (0,10 — sinônimo de `track_low_thresh`), `label_studio_project_id` (nullable, preenchido à mão para o deep link do fallback).
- `classes`: `class_id` (índice YOLO, estável), nome, cor (`#hex`, paleta Tableau 10 por padrão), `eh_defeito`, ordem. Renomear mantém `class_id`; reordenar bloqueado após o primeiro rótulo; remover classe com anotações exige confirmação e remapeia `class_id > removido` nas anotações e regrava todos os `.txt`.
- Invariante: `classes.class_id` = linha de `classes.txt` = chave em `names` do `data.yaml` = índice usado em `labels/*.txt` — uma fonte, três saídas.
- **Modelagem das classes (decisão registrada em `docs/decisoes.md` e no treino.md §1)**: "Tubo Com Defeito" × "Tubo Normal" modela o defeito como atributo da peça inteira (defeito difuso/de forma geral: amassado, deformação); a alternativa "tubo" + "defeito" (defeito como objeto localizado, útil para defeitos pequenos e para responder "onde") é suportada pela plataforma (basta criar as classes) e fica como experimento opcional do v2 no mesmo split — se rodar, vira um parágrafo de discussão.
- **Checklist de onboarding** (S; componente `ChecklistProjeto`, `GET /projetos/{id}/checklist`): 8 passos derivados do estado, cada um com link: (1) classes definidas (≥ 1 com `eh_defeito`), (2) câmera cadastrada e testada (`cameras.testada_em` + `ultimo_teste_ok`), (3) ≥ 200 imagens em ≥ 2 sessões distintas, (4) ≥ 90 % das imagens `revisada`, (5) dataset criado, (6) treino concluído, (7) modelo ativo, (8) regra de saída testada. Sem estado próprio.

### 6.2 Coleta de imagens

- **Upload em lote** (`POST /projetos/{id}/imagens`, multipart com N arquivos ou 1 ZIP, `sessao_id` ou `nova_sessao`): por arquivo, `ImageOps.exif_transpose` → **original guardado em `originals/<sha>.jpg`** (quando `config_json.guardar_original=true`, padrão para upload/import; `false` para capturas do rig a 1280×720) → `thumbnail((1600,1600))` → `convert("RGB").save(q=92)` como versão de trabalho servida na UI e usada no treino padrão; sha256 do conteúdo original (UNIQUE por projeto → duplicata ignorada e reportada); thumb 320 px JPEG q=80; grava `largura/altura` pós-resize; `capturado_em` do EXIF `DateTimeOriginal` ou do nome (`YYYYMMDD_HHMMSS`) ou `now()`. Opção "usar originais" no treino avançado (`imgsz=1280` para defeitos pequenos, trabalhos futuros do treino.md).
- **Webcam do navegador** (modal Capturar, M²): `getUserMedia({video:{width:1280,height:720}})`, seletor de dispositivo, botão Foto e modo Rajada (1 a cada 2 s), `canvas.toBlob("image/jpeg",0.92)` → mesmo endpoint. O modal oferece **"nova sessão"** (`sessoes_captura(origem=webcam)`, nome sugerido `"webcam AAAA-MM-DD HH:MM"`, campos local/iluminação/observação e checklist de diversidade) **ou "continuar sessão existente"** (mesmo `sessao_id`, como o upload) — evita criar 10 "sessões" da mesma cena. No `onClose`/unmount, `stream.getTracks().forEach(t => t.stop())` **antes** de liberar o botão de inspeção (a mesma webcam é usada pela inspeção logo depois na demo). Funciona em `localhost`; fora dele exige HTTPS (fora do MVP).
- **Captura da linha**: botões "Capturar frame" e "Marcar erro" na inspeção (M²) salvam o frame limpo (BGR original, sem caixas) + caixas do modelo como anotações `origem=modelo`, `status=rascunho`, em `sessoes_captura(origem=inspecao, nome="inspecao #<id>")`, dedupe por sha256. **`FrameSampler` automático (S)**: (a) alguma detecção com conf em `[0,30, 0,60]`, (b) peça fechada como NC, (c) a cada `amostrar_a_cada_s` (30 s); limite de 300 frames por sessão; parâmetros em `projetos.amostragem_json`.
- **Importação YOLO / Label Studio** (`POST /projetos/{id}/imagens/importar` com `{caminho}` de pasta local sob `IMPORT_ROOTS` ou ZIP): aceita `images/ + labels/ + classes.txt (+ notes.json)` plano ou já dividido em `train/validation/test`. Classes mapeadas por nome com diálogo de mapeamento se divergirem (nunca por ordem); cada `.txt` validado (`0 ≤ id < nc`, coords em `[0,1]`, `w,h > 0`); nome LS `<8hex>-<original>` → `nome_original` sem prefixo; sessões inferidas pelo timestamp do nome (gap > 3 min = nova sessão, nome `"bloco N (HH:MM–HH:MM)"`), editáveis depois. Retorna relatório (imagens, caixas por classe, txt inválidos, duplicatas, sem rótulo).
- **Sessões de captura** como entidade de primeira classe: nome, origem (`upload|webcam|import|inspecao`), local, iluminação, câmera (nullable), `capturado_em`, observação. Galeria filtra por sessão; o split por sessão depende delas. **Sessões distintas** = agrupadas por (dia, câmera, local): é essa contagem que alimenta o gate "≥ 2 sessões" do split e o alerta "sessões no mesmo dia/câmera/local: provável mesma cena".
- **Painel de cobertura** (M²; `GET /projetos/{id}/resumo`): total de imagens, por sessão, caixas e imagens por classe, sem rótulo/rascunho/revisada, histograma de área das caixas; alertas: "apenas 1 sessão distinta", "< 200 imagens", "classe com < 15 % das caixas", "N rascunhos pendentes", "sessões na mesma cena".

### 6.3 Rotulagem

- **Editor** (M²; `features/rotular/Editor.tsx`, react-konva): imagem em `Stage` com zoom por scroll e pan por arraste com espaço; desenhar retângulo com clique-arraste; `Transformer` para mover/redimensionar; `Del` apaga selecionada; `1..9` define classe da seleção ou classe ativa; `←/→` navega (auto-salva se houver alteração); `Ctrl+S` salva; `N` marca "sem objetos" (txt vazio = negativo explícito); `Esc` cancela desenho. Caixas coloridas por classe; caixas `origem=modelo` tracejadas até serem aceitas (clique) ou editadas. Lista lateral com status colorido (cinza sem rótulo, amarelo rascunho, verde revisada) e filtros. Escopo mínimo fechado em 6 dias-dev (F3); se estourar, o fallback abaixo já é M¹.
- **Pré-anotação** (M²): botão "Sugerir caixas" → `POST /imagens/{id}/sugerir?modelo_id&conf=0.25` (roda no processo web com cache de **no máximo 1 modelo residente**; `device=cpu` enquanto houver treino `executando`; warm-up com imagem em branco ao carregar, com aviso "aquecendo modelo" na UI — a primeira inferência CUDA num processo leva 5–20 s no Windows). **Mapeamento por nome**: `modelos.nomes_json` → `classes.nome` (case-insensitive, sem acento); classes desconhecidas são ignoradas com aviso "N caixas de classes não existentes no projeto"; `anotacoes.modelo_id` registra a origem. Nunca mapear por `class_id` (rótulo trocado silencioso — treino.md §6). "Sugerir para todas sem rótulo" (S) cria job em lote (`app.workers.predict_folder` com `salvar_como=rascunho`).
- **Persistência**: `PUT /imagens/{id}/anotacoes` recebe `[{x1,y1,x2,y2,classe_id}]` em px ou normalizado + `sem_objetos`; converte para `xc,yc,w,h` normalizados com 6 casas; grava `anotacoes` (substitui todas), marca `status=revisada`, regrava `labels/<img>.txt` (o do projeto — os datasets versionados têm cópia própria, §6.4); `classes.txt` e `notes.json` regenerados a cada alteração de classe.
- **Fallback do editor (M¹, de mão única)**: o Label Studio 1.20 já instalado rotula **a partir das fotos originais** (`originals/` ou a pasta de origem) → exportar YOLO → "Importar ZIP YOLO" na plataforma. O sentido plataforma → LS não existe (o LS não importa YOLO nativamente). Botão "Abrir no Label Studio" abre `LABEL_STUDIO_URL/projects/<label_studio_project_id>/data` se o id estiver preenchido em `projetos`, senão `LABEL_STUDIO_URL/projects/`. Decisão editor × LS registrada no fim da F3.
- **Lint de rótulos** (S, `GET /projetos/{id}/lint`): imagens sem rótulo, caixas < 0,5 % da área, caixas tocando a borda, duplicadas (IoU > 0,9 via `ultralytics.utils.metrics.box_iou`), imagem sem rótulo com predição conf > 0,6, classe < 15 %. Erros bloqueantes (id inválido, coords fora) impedem criar dataset e são M¹ (validação simples no `POST /datasets`).
- **Estatísticas**: por imagem (n caixas, classes), por projeto (painel de cobertura), tempo médio por imagem (para o teste de usabilidade).
- **Export YOLO**: `GET /projetos/{id}/export.zip` gera `images/ labels/ classes.txt notes.json` (formato exato do Label Studio/vídeo).

### 6.4 Dataset & split

- **Versão de dataset imutável** (`datasets` vN): modo `aleatorio` (proporção 90/10 ou 80/20, seed; equivale ao `train_val_split.py`) ou `por_sessao` (anti-leakage): sessões distintas ordenadas por tamanho, alocação gulosa até a fração de treino, garantindo cada classe com ≥ 1 caixa na validação (tenta até 200 seeds); o usuário pode fixar manualmente "sessão X → validação" e "sessão Y → teste (congelado)". Recusa `por_sessao` com 1 sessão distinta com a mensagem "apenas 1 sessão de captura; registre como limitação" e grava em `limitacoes_json`.
- **Materialização congelada** (substitui as "listas sem cópia" da v1 — as listas apontavam para `images/` do projeto e o Ultralytics resolvia `labels/` ao lado, ou seja, editar uma caixa depois de criar v1 mudava silenciosamente o treino v1): `datasets/vN/images/<particao>/*.jpg` são **hardlinks NTFS** (`os.link`, sem admin, mesmo volume, não duplica os ~400 MB; fallback: cópia se `os.link` falhar) e `datasets/vN/labels/<particao>/*.txt` são **cópias** feitas no momento da versão. `data.yaml`:
  ```yaml
  path: C:/projetos/VisaoComp/storage/demo/tubos/datasets/v3
  train: images/train
  val: images/val
  test: images/test   # só se houver
  nc: 2
  names: {0: Tubo Com Defeito, 1: Tubo Normal}
  ```
  Validado com `ultralytics.data.utils.check_det_dataset`. `hash_conteudo` = sha256 da concatenação ordenada (caminho + sha256 da imagem + conteúdo do txt); o `POST /treinos` recalcula o hash da pasta materializada e recusa com "dataset corrompido" se divergir (defesa em profundidade). O `labels.cache` do Ultralytics fica **dentro** de `datasets/vN/labels/<particao>.cache` (pasta do primeiro label + `.cache`), por versão; `*.cache` no `.gitignore` e na exclusão do Defender. A árvore `train/validation/{images,labels}` do vídeo é gerada só no `data.zip` para o Colab.
- **Prévia** (`POST /datasets/previa`): tabela sessão → partição, caixas por classe por partição, badge de risco de vazamento (aleatório com sessões multi-frame; sessões na mesma cena), n imagens/instâncias de validação.
- **Validação de rótulos** antes de materializar: erros bloqueantes (M¹) e lint (S). Imagens com `status=sem_rotulo` **só entram se `incluir_sem_rotulo=true` (padrão `false`)** — nunca entram silenciosamente como negativos (treino.md §4.2); imagens com `sem_objetos=true` (negativo explícito, txt vazio) entram sempre. Teste em `test_split.py`.
- **Teste independente**: partição `test` opcional, congelada, marcada "use uma vez"; avaliação em `test` exige confirmação e fica destacada no relatório. Para os tubos existe a partir do dataset v2 (sessão celular-D, §14).
- **Painel de rigor** por dataset (`GET /datasets/{id}/rigor`): n imagens/instâncias por partição e classe, n sessões distintas, "1 sessão só", "sem teste", "desbalanceamento", "validação com < 30 imagens (variância alta)", "sessões na mesma cena"; texto pronto em pt-BR para a seção de limitações.
- **Fallback Colab**: `GET /datasets/{id}/data.zip` (M²; árvore do vídeo `data/train`, `data/validation` (+ `data/test`) + `data.yaml` com `path: /content/data`, **já dividido pela plataforma**) e `GET /datasets/{id}/colab.ipynb` (S; notebook do Edje **sem a célula `train_val_split.py`** — ela re-dividiria aleatoriamente e jogaria fora o split por sessão — com células de modelo/épocas/imgsz preenchidas). O `data.zip` inclui `dataset.json` com `hash_conteudo` e `dataset_id`, que o import do `my_model.zip` confere.
- **Limpeza**: `DELETE /datasets/{id}` bloqueado se referenciado por treino/avaliação.

### 6.5 Treinamento

- **Formulário no-code**: presets **Rápido** (yolo11n, 8 épocas, imgsz 640, batch 16, `close_mosaic=2`, `plots=False`, `cache="ram"`, para a demo ao vivo), **Padrão** (yolo11s, 60, 640, 16, patience 25, `close_mosaic=10`), **Preciso** (yolo11m, 60, 640, **batch 4**, `close_mosaic=10`; marcado "lento, exige ≥ 5 GB livres"). Avançado: epochs, imgsz, batch (inteiro; **sem** opção de fração da VRAM — o `autobatch` do Ultralytics mede a memória livre do próprio processo e ignora os ~0,9 GB do desktop e o contexto da API), patience, seed, `device` (0/cpu), pesos iniciais (COCO `weights/yolo11{n,s,m}.pt` ou `best.pt` de run anterior), augmentation (`fliplr, mosaic, hsv_h/s/v, degrees, scale, close_mosaic`), "usar originais" (imgsz 1280), nome do run (slugificado; `UNIQUE(projeto_id, nome)` com sufixo automático `-2`, `-3`), dataset vN. Textos de ajuda por campo.
- **Validações no `POST`**: dataset existe, hash confere e sem erros bloqueantes; GPU disponível se `device=0`; **VRAM livre (`torch.cuda.mem_get_info()`) ≥ 4,5 GB para yolo11s b16 / ≥ 2,5 GB para yolo11n b16 / ≥ 5 GB para yolo11m b4**, senão recusa com sugestão de batch menor ou de encerrar a inspeção; licença ativa; se já há `executando`, entra `na_fila`. Grava `comando_equivalente`:
  `yolo detect train data="<abs>/data.yaml" model=yolo11s.pt epochs=60 imgsz=640 batch=16 patience=25 seed=0 deterministic=True workers=0 close_mosaic=10`.
- **Execução**: subprocesso `python -m app.workers.train --pasta <dir>` (o worker lê `params.json` e **não abre o banco**; detalhes em §10). Antes do `Popen`, o scheduler **descarrega os modelos do cache da API** (`del` + `gc.collect()` + `torch.cuda.empty_cache()`) e o `CameraWorker`, se ativo, passa a `device=cpu`. Progresso ao vivo por SSE; log `train.log` com tail; card de GPU (VRAM usada e livre).
- **Cancelamento**: suave (`CANCEL` → `trainer.stop=True` → `final_eval` + `strip_optimizer`, status `cancelado`, pesos otimizados) e forçado (`taskkill /T /F`, status `cancelado`, aviso "pesos não otimizados" + botão "Otimizar last.pt" que chama `strip_optimizer`). Treinos `executando` cujo processo sumiu aparecem no card Ambiente com "Forçar parada".
- **Histórico de runs**: tabela (modelo base, dataset vN + modo, épocas, best epoch, mAP50, mAP50-95, P, R, tempo, tamanho, seed, status); seleção múltipla → comparar em **tabela lado a lado** (M²); curvas sobrepostas (S). Runs do mesmo `grupo_experimento` (ex.: 3 seeds) mostram média ± desvio na tabela. `DELETE /treinos/{id}` bloqueado se promovido.
- **Ficha do experimento**: `args.yaml` renderizado, `comando_equivalente`, `hash_conteudo` do dataset, versões (ultralytics, torch, GPU), augmentation registrada, `melhor_epoca` (argmax de fitness em `epochs.jsonl`, nunca do checkpoint — §10), tempo, painel de rigor do dataset.
- **Fallback Colab**: `POST /projetos/{id}/treinos/importar` com `my_model.zip` (`my_model.pt`/`best.pt` + opcional `train/` com `results.csv`, `args.yaml`, PNGs) → `treinos(status=importado, origem=colab)`, `treino_epocas` e `melhor_epoca` calculados **do CSV** (o checkpoint traz `epoch=-1`); confere `hash_conteudo` do `dataset.json` se presente; mesma tela de artefatos.
- **Política de GPU (baseada em medida, não em regra fixa)**: um treino por vez. Antes de iniciar uma inspeção, `mem_get_info()`: **≥ 1,5 GB livres → GPU**; senão CPU (`imgsz=480`) com aviso explícito no HUD e na tela. Antes de iniciar um treino com inspeção ativa: o formulário mostra a VRAM livre e avisa "treinar agora reduzirá o FPS da inspeção" e oferece `agendar_para` (hora fora do turno; o scheduler respeita). Na banca, o roteiro **aguarda o Rápido concluir** antes de iniciar a inspeção (o intervalo é preenchido com as curvas do run oficial); o Rápido é cronometrado em F2 com o navegador aberto e o `CameraWorker` parado.

### 6.6 Avaliação

- **Avaliar** (`POST /modelos/{id}/avaliar {dataset_id, particao}` → job `app.workers.evaluate`): `model.val(data, split, imgsz=640, batch=16, conf=0.001, iou=0.7, device, workers=0, plots=True, save_json=True, project, name)`. `done.json` traz `map50, map, mp, mr, maps (por classe), results_dict, confusion_matrix.matrix, speed` e a curva F1 obtida de `metrics.box.curves_results` (não existe `f1_curve` na `Metric`; alternativa: recalcular F1 de `p_curve`/`r_curve`) → **`conf_sugerida` = argmax da F1 média das classes `eh_defeito`** (fallback: todas as classes). Tela: métricas gerais, tabela por classe (Images, Instances, P, R, mAP50, mAP50-95), matriz de confusão (PNG do Ultralytics, com "background"; interativa é S), curvas PNG, linha **"IoU NMS 0,7 · IoU métrica 0,5 (mAP50) / 0,5:0,95 (mAP50-95)"**, botão "Usar este limiar" (grava `conf_sugerida` em `modelos.metricas_json` e como padrão do projeto).
- **Latência CPU × GPU** (M²): o mesmo job roda `model.val(device="cpu")` sobre 30 imagens e uma predição unitária em ambos os dispositivos → `velocidade_json = {gpu_ms_img, cpu_ms_img, imgsz}`; vira a tabela "latência no hardware alvo" da monografia (treino.md §11).
- **Flag `contaminado`**: `true` quando `modelos.treino_id` é nulo (importado) ou quando a partição avaliada compartilha imagens (sha256) com o dataset do treino do modelo. Aparece em vermelho na tela e no relatório: "número não pode ser citado como resultado".
- **Comparação de runs/modelos** na mesma validação (M²): v0 (contaminado) × v1-por-sessão × v1-aleatório × v2 (com dados da campanha). Exportável como tabela markdown/CSV para a monografia.
- **Generalização entre sessões (figura-chave, M²)**: o modelo treinado só na sessão 26/08 avaliado (a) no split aleatório da própria sessão e (b) nas sessões novas da campanha (rig e celular). A queda de (a) para (b) é a evidência de vazamento/viés de captura do treino.md §5 e §12. A comparação v1-sessão × v1a-aleatório (B4 é a mesma cena de B3, 5 min depois, 18 imagens) fica **só como nota de rodapé** com a ressalva de cena única em `limitacoes_json` — a diferença cai dentro do ruído e não sustenta a tese.
- **Predizer sobre partição** (M²; `POST /modelos/{id}/predizer-lote {dataset_id, particao, conf}` → job `predict_folder` sobre `datasets/vN/images/<particao>` com `save=True`) → galeria de JPGs anotados (o `yolo predict source=validation save=True` do vídeo) com botão "abrir no editor" por imagem. Na tela do treino, a aba **"Validação visual"** mostra `val_batch*_labels.jpg` × `val_batch*_pred.jpg` que o `val(plots=True)` já produz — versão mínima do treino.md §10.
- **Galeria GT × predição com slider** (S): predições em `conf=0.001` em cache, slider de limiar recalcula TP/FP/FN no cliente; GT verde, predição vermelha.
- **Análise de erros FP/FN** (S): matching por `box_iou` a IoU 0,5 → TP/FP/FN/confusão/"localização frouxa"; lista por imagem com link "abrir no editor" e "coletar mais deste caso".
- **Painel de rigor** por avaliação: n imagens/instâncias ao lado de cada métrica, seeds do grupo (média ± desvio), contaminação, limitações do dataset — vira a seção "Limitações" do relatório de treino.

### 6.7 Modelos

- **Promover** (`POST /treinos/{id}/promover {nome, motivo}`): copia `best.pt` para `models/vN/best.pt`, grava `names` (de `YOLO(best).names`), sha256, tamanho, versão do framework, `metricas_json` (do treino), `conf_sugerida`, `melhor_epoca` (do `epochs.jsonl`).
- **Ativar** (`POST /modelos/{id}/ativar {motivo}`): define `projetos.modelo_ativo_id`; grava `implantacoes(modelo_id, modelo_anterior_id, usuario, motivo, inicio)` e fecha a anterior (`fim`); entrada em `auditoria` (S). Rollback = ativar outra versão com motivo. Tela mostra o histórico de implantações ("quem colocou o quê na linha e quando").
- **Export ONNX** (S; `POST /modelos/{id}/exportar?formato=onnx` → job `app.workers.export`: `YOLO(best).export(format="onnx", imgsz=640, simplify=True, opset=17, dynamic=False, device="cpu")` — em CPU o `check_requirements` do exporter pede só `onnxslim` + `onnxruntime` (ambos pinados), não `onnxruntime-gpu`; valida rodando 5 imagens no `onnxruntime` CPU e comparando com o `.pt`; `simplify=False` como fallback). Rodar uma vez em F4 com Wi-Fi desligado para provar que não há `pip install` implícito. OpenVINO/NCNN ficam como C; TensorRT/TFLite fora.
- **Pacote de implantação** (M²; `GET /modelos/{id}/pacote.zip`): `my_model.pt` (best renomeado), `train/` do run (se houver), `data.yaml`, `classes.txt`, **`yolo_detect.py` baixado do repositório original do Edje** (`utils/yolo_detect.py` no Train-and-Deploy-YOLO-Models — não a cópia do DETEKTA) com **patch mínimo documentado** (`if conf > float(min_thresh)` em vez do `0.5` fixo; nota "patch: --thresh respeitado" no README), pasta `amostras/` com 5 imagens da validação, `README.md` com `python yolo_detect.py --model my_model.pt --source amostras --thresh <conf_sugerida>` e a variante `--source usb0 --resolution 1280x720`. Prova de portabilidade: roda sem a plataforma e sem câmera.
- **Download** do `.pt`/`.onnx` autenticado (`GET /modelos/{id}/arquivo?formato=`).

### 6.8 Estação de inspeção / inferência ao vivo

- **Fontes**: `cameras.tipo` = `usb` (índice; `cv2.VideoCapture(idx, cv2.CAP_DSHOW)`, `CAP_PROP_FRAME_WIDTH/HEIGHT`, `FOURCC MJPG`; **thread `Grabber`** que lê continuamente e guarda só o último frame — o DirectShow ignora `CAP_PROP_BUFFERSIZE`, então sem isso os frames se acumulam quando a inferência fica abaixo do FPS da câmera), `arquivo` (M¹; vídeo em `storage/<empresa>/videos/`, enviado por `POST /cameras/{id}/video` ou escolhido em seletor — nunca caminho arbitrário do host; extensão validada; `loop=true` — plano B da banca; `CAP_PROP_POS_MSEC` como referência de tempo nos testes de fixture), `rtsp` (S; URL; mesmo grabber; reconexão com backoff 1–5 s). Pasta e imagem única ficam no Playground. Webcam do navegador só captura fotos (evita dois donos da mesma USB e HTTPS). Enumeração de câmeras: índices 0..4 via `CAP_DSHOW` em thread com cache de 60 s + nomes via `Get-PnpDevice -Class Camera` (PowerShell) no card de ambiente; em notebook o índice 0 costuma ser a câmera embutida e a externa aparece como 1 (pode mudar entre boots) — o seed **não fixa índice** para a câmera do rig e o `run_demo.ps1` obriga "Testar captura".
- **Sessão de inspeção** (`POST /inspecoes {projeto_id, camera_id, modelo_id?, modo: teste|linha, conf?}`): congela `modelo_id` (admin/supervisor em `modo=teste`; em `modo=linha` sempre o ativo), `conf_operacao` (padrão `conf_sugerida` do modelo ou `projetos.conf_padrao`), `frames_confirmacao`, `t_confirmacao_ms`, `fracao_nc_min`, `conf_tracker`, resolve `linha_id` da câmera e `turno` de início (`resolve_turno(linha.turnos_json, hora local)`); cada evento recebe **o próprio turno** pelo `ts`. Dispositivo decidido por `mem_get_info()` (§6.5). Uma sessão ativa por câmera; MVP: uma ativa por vez. `origem ENUM(real, demo, importado)`.
- **Streaming**: `<img src="/api/inspecoes/{id}/mjpeg?t=<ticket>">` (MJPEG do `FrameHub`, ticket HMAC de 60 s com escopo `inspecao:{id}`, renovado pelo WS; **gerador assíncrono** acordado por `loop.call_soon_threadsafe` + `asyncio.Event` — não ocupa thread do threadpool; **máximo 3 clientes MJPEG por inspeção**; threadpool do `anyio` ampliado na `lifespan`) + `WS /ws/inspecoes/{id}` (≤ 15 msg/s): `{ts, fps, idade_frame_ms, latencia:{decisao:{p50,p95}, frame:{p50,p95}}, neste_frame:{classe:n}, acumulado:{classe:n}, total, nc, indeterminadas, dets:[{id,cls,conf,xyxy}], lampada, ultimo_evento, gpu:"cuda|cpu"}`; cliente → `{"conf":0.6}`, `{"acao":"pausar|retomar|marcar_erro|capturar"}`.
- **Limiar em tempo real**: o slider muda `conf_operacao` (decisão), nunca o `conf_tracker` (0,10) do ByteTrack — o tracker precisa das caixas de baixa confiança para manter a associação (alerta dos juízes). Invariante validada em `PUT /inspecoes/{id}/parametros`: `conf_tracker ≤ conf_operacao`. Ambos visíveis na tela com ajuda; o MJPEG desenha só caixas ≥ `conf_operacao` (as de baixa confiança alimentam o tracker, não a tela).
- **Tracking + contagem**: `app/tracking/bytetrack_linha.yaml` é **cópia integral** de `ultralytics/cfg/trackers/bytetrack.yaml` (inclui `tracker_type: bytetrack` e `fuse_score: True` — sem elas o `model.track` lança `AssertionError`/`AttributeError` no primeiro frame) com só os valores alterados: `track_high_thresh 0.25, track_low_thresh 0.10, new_track_thresh 0.25, track_buffer 30, match_thresh 0.8`. `model.track(conf=conf_tracker=0.10)` — o Ultralytics filtra as caixas por `conf` **antes** de entregá-las ao ByteTrack, então `conf_tracker` é o sinônimo operacional de `track_low_thresh`; com `new_track_thresh 0.25`, peças vistas entre 0,25 e 0,6 (as "incertas") passam a ser rastreadas e contadas como `indeterminada` ou decididas pelo `conf_operacao`. `PieceTracker` por `track_id` (§11). Estados da peça: `rastreando` → `confirmada` (após `t_confirmacao_ms` ou `frames_confirmacao`, o que vier primeiro) → `fechada`; tracks que morrem antes de confirmar viram `indeterminada` (contadas à parte, não geram sinal). Ao cair para CPU, `track_buffer` é recalculado em função do FPS real (≈ 1 s). Ao encerrar: `model.predictor.trackers[0].reset()`. Teste unitário carrega o YAML com `check_yaml` + `IterableSimpleNamespace` e instancia `BYTETracker(args, frame_rate=30)`.
- **HUD**: FPS (média móvel 60 frames), idade do frame (grab → início da inferência), **tempo de resposta** p50/p95 (`latencia_decisao_ms`) dos últimos 100 eventos vs `linhas.meta_latencia_ms` (vermelho se estourar) e custo por frame p50 (`latencia_frame_ms`), "neste frame", acumulado por classe, total, NC, indeterminadas, lâmpada virtual (verde/vermelho 2 s), dispositivo (GPU/CPU), últimos 5 eventos com recorte. Números realistas a registrar (medidos no dia 1 da F5): yolo11s@640 half na 3060 Laptop isolado ≈ 20–25 FPS; dentro do uvicorn com 1–2 navegadores ≈ 12–18 FPS; se < 15, reduzir `imgsz` para 480 ou extrair `app/inference` para um segundo processo.
- **Botões**: Iniciar, Pausar/Retomar, Marcar erro (última peça → frame ao dataset como rascunho; `revisao=rejeitado` se a revisão S existir), Capturar frame (frame limpo + rascunho ao dataset), Encerrar (resumo: totais, por classe, fps médio, p50/p95 das duas latências, sinais emitidos/falhos, link do relatório). Gravar `.avi` é C.
- **Modo quiosque (S)**: toggle "Tela cheia do operador" na mesma tela (rota `/kiosk/inspecao/{id}`): fontes grandes, semáforo, 4 botões, atalhos `Espaço`, `E`, `P`, `Esc`, tela "degradado" quando a câmera cai ou o worker está em CPU. Login por PIN (`GET /auth/pin/operadores` lista nome+id, habilitado por `config_json.kiosk_habilitado` e só em `BIND_HOST` local; `POST /auth/pin {usuario_id, pin}` → token de 8 h escopo operador; `PinPad` mostra a lista de nomes).
- **Registro de NC**: todo track confirmado vira `eventos` (conforme ou não) com `t_captura, t_inferencia, t_decisao, t_sinal, primeiro_ts, latencia_frame_ms, latencia_decisao_ms, classe_final, conf_max_nc, conf_max_geral, turno`, recorte JPEG sempre, `frame_full` anotado só para NC. Revisão humana (S): `confirmado|rejeitado`; "enviar ao dataset" (M²) cria imagem + caixa-rascunho na sessão da inspeção.
- **Sinal de saída** (`regras_saida`, por `projeto_id` **e `linha_id` nullable** — porta serial/URL pertencem à estação física; o mesmo projeto em 2 linhas usa 2 regras): condições `classes_json` (avaliadas sobre `classe_final`), `conf_min` (sobre `conf_max_nc`), `frames_min`, `cooldown_ms`; ação `lampada|webhook|serial` com `params_json`; temporização `atraso_ms` (distância câmera→ejetor ÷ velocidade da esteira; 0 na demo), `pulso_ms` (1000), `estado_seguro` (`OK\n` ao encerrar, `WARN\n` se a câmera cair). Adaptadores M¹: lâmpada virtual (sempre), webhook (`POST` JSON com `X-Signature: sha256=HMAC(segredo, corpo)` e `X-Evento-Id`, timeout 3 s, 3 tentativas). Adaptador S: serial (`NC\n`/`OK\n`/`WARN\n`, espera `ACK\n` 200 ms; **ao abrir a porta, esperar 2 s e trocar `PING\n` → `ACK\n` antes de marcar a regra como pronta** — abrir a COM reseta o Arduino via DTR e o primeiro comando se perde; alternativa `dsrdtr=False` + `setDTR(False)`; porta escolhida na UI a partir de `/sistema/portas-seriais` e guardada em `params_json`, **não** no `.env`; firmware `arduino/sinal_nc/sinal_nc.ino`: LED vermelho/relé por `pulso_ms`, LED verde em `OK`, amarelo piscando em `WARN`). Botão "Disparar teste" (`evento_id=null`, `teste=true`). MQTT/Modbus como C via interface `AcaoSaida.executar(payload)`.
- **Amostragem para o dataset**: "Capturar"/"Marcar erro" (M²) e `FrameSampler` automático (S) — §6.2.
- **Playground** (`/projetos/:id/testar`): imagem → `model.predict` no processo web (`r.summary()` + `r.plot()` base64, < 1 s após warm-up; `device=cpu` durante treino) — M²; pasta/vídeo → job `predict_folder` (S).

### 6.9 Dashboard, histórico e relatórios

- **Dashboard** (`GET /dashboard/kpis?projeto&linha&turno&camera&inicio&fim&granularidade=hora|dia&ocultar_demo`): inspecionadas, NC, taxa de NC (%), indeterminadas, por classe (Pareto), série temporal (taxa de NC com média móvel), peças/hora, FPS médio/mínimo, **tempo de resposta** p50/p95 vs meta, sinais emitidos/falhos, % pendentes/rejeitados na revisão (S), modelo ativo (versão, mAP50-95 e n de validação), uso da licença. Filtro por **turno** usa `eventos.turno` (derivado por evento, não pelo início da sessão — uma sessão que cruza a troca de turno é contada certo). Polling 5 s (react-query). M²: comparação com período anterior; **"custo evitado estimado"** = NC detectadas × `linhas.custo_unitario_nc`, com `custo_unitario_nc` definido no formulário da linha como "custo de uma NC **não detectada** (retrabalho, devolução)" e tooltip com a fórmula e a premissa "supõe que a NC teria escapado ao cliente"; seed com custo **nulo** → card exibe "informe o custo de uma NC para estimar" (nenhum valor inventado na tela).
- **Histórico**: aba Sessões (filtros projeto/linha/turno/câmera/operador/período; totais; abrir relatório) e aba Eventos (filtros + classe/NC/revisão; paginação 50; modal com recorte e frame completo; enviar ao dataset; confirmar/rejeitar S); "Exportar CSV" (`GET /exportacoes/eventos.csv`, `GET /exportacoes/inspecoes.csv` — rotas estáticas fora dos routers parametrizados).
- **Relatórios** (páginas imprimíveis → PDF pelo navegador, `@media print`): **relatório de treino** (M²: dataset com sessões, split, hiperparâmetros, `comando_equivalente`, augmentation, métricas com n, curvas, matriz, seeds em tabela, latência CPU × GPU, painel de rigor como "Limitações"); relatório de sessão (S: empresa, linha, turno, operador, modelo, totais, NC por classe, latências, sinais, miniaturas de evidência). `GET /treinos/{id}/relatorio`, `GET /inspecoes/{id}/relatorio` devolvem JSON para a página.
- **Retenção mínima** (S): `empresas.config_json.retencao_dias_evidencia` (90), `retencao_dias_jobs` (30); job noturno na `lifespan` apaga arquivos e marca `evidencia_removida_em`; por padrão só o recorte de NC é guardado, frame completo opcional. Enquanto o job não existir, `DELETE /treinos/{id}` e `DELETE /datasets/{id}` são a limpeza manual.

### 6.10 Administração

- **Empresa**: nome, slug, fuso (`America/Sao_Paulo`), `config_json` (retenção, custo padrão de NC, meta de latência padrão, `guardar_original`, `kiosk_habilitado`, `pseudonimizar_export`).
- **Linhas**: nome, `turnos_json` (`[{nome, inicio:"06:00", fim:"14:00"}]`, cruzando meia-noite permitido), `meta_latencia_ms` (300), `custo_unitario_nc` (R$, nullable), `limite_taxa_nc_pct`. Câmeras pertencem a uma linha.
- **Usuários**: CRUD com perfil e ativo, redefinir senha, PIN de operador (hash, S).
- **Licença mínima** (`GET/PUT /empresa/licenca`): cola a chave (JWT EdDSA) → verificação offline com `LICENSE_PUBLIC_KEY` do `.env`; claims `sub=empresa_slug, jti, plano, exp, iat` (limites `max_cameras`/`max_projetos` aceitos mas só aplicados como S); carência offline de 7 dias após `exp` com banner; bloqueia login se inválida/expirada além da carência. **Revogação não entra no MVP**: sem validação online, uma lista local nunca seria alimentada — a política é `exp` curto (ex.: 90 dias no piloto) + reemissão; a coluna `licencas.revogada` e a tabela `licencas_revogadas` saem do modelo. `scripts/emitir_licenca.py` gera par de chaves e emite `.lic` (só o fornecedor tem a privada). Validação online diária fica fora do MVP.
- **Logs/auditoria** (S): `auditoria` (login, promoção/ativação de modelo, alteração de regra, disparo de teste, revisão de evento, alteração de licença) com usuário, IP, entidade, detalhes; tela `/config/auditoria` (tabela paginada com filtros usuário/ação/período) para admin.
- **Configurações**: câmeras (enumerar + testar 1 frame → `testada_em`, `ultimo_teste_ok`), regras de saída, portas seriais (`serial.tools.list_ports`, S), backup (`backup.ps1` chama `python scripts/backup.py`: `sqlite3.connect(src).backup(sqlite3.connect(dst))` — API de backup online do módulo `sqlite3`, segura com WAL; não existe `sqlite3.exe` nesta máquina — + `robocopy storage/ BACKUP_DIR/storage` (sem `/MIR` sobre pasta com outros backups) + `robocopy docs/runs_oficiais/`; restauração documentada). `POST /sistema/backup` chama o mesmo script.

---

## 7. Modelo de dados

Convenções: `id` inteiro autoincremento (eventos usam `uuid` texto gerado no worker); `criado_em` UTC; tabelas de domínio com `empresa_id` (direto ou via projeto); caminhos relativos a `STORAGE_ROOT`; colunas `*_json` tipo `JSON`.

| Tabela | Campos principais | Relacionamentos |
|---|---|---|
| `empresas` | id, nome, slug UNIQUE, fuso, config_json, ativo, criado_em | 1:N usuarios, projetos, linhas, cameras, licencas |
| `licencas` | id, empresa_id, chave (JWT EdDSA), jti UNIQUE, plano, modulos_json, max_cameras, max_projetos, emitida_em, expira_em, criado_em | N:1 empresas |
| `usuarios` | id, empresa_id, nome, email UNIQUE, senha_hash, pin_hash (nullable, S), perfil ENUM(admin, supervisor, operador, fornecedor), ativo, criado_em, ultimo_login | N:1 empresas |
| `refresh_tokens` (S) | id, usuario_id, token_hash, expira_em, revogado | N:1 usuarios |
| `linhas` | id, empresa_id, nome, turnos_json, meta_latencia_ms, custo_unitario_nc (nullable), limite_taxa_nc_pct, ativo | N:1 empresas; 1:N cameras, sessoes_inspecao, regras_saida |
| `cameras` | id, empresa_id, linha_id, nome, tipo ENUM(usb, rtsp, arquivo), fonte (índice, URL ou caminho relativo a `videos/`), largura, altura, fps_alvo, loop BOOL, **testada_em, ultimo_teste_ok**, ativo | N:1 linhas; 1:N sessoes_inspecao |
| `projetos` | id, empresa_id, nome, slug, descricao, conf_padrao, conf_tracker, frames_confirmacao, **t_confirmacao_ms**, fracao_nc_min, t_esquece_ms, amostragem_json, modelo_ativo_id (nullable), **label_studio_project_id** (nullable), criado_em | N:1 empresas; 1:N classes, sessoes_captura, imagens, datasets, treinos, modelos, regras_saida, implantacoes, jobs |
| `classes` | id, projeto_id, class_id INT, nome, cor, eh_defeito BOOL, ordem; UNIQUE(projeto_id, class_id), UNIQUE(projeto_id, nome) | 1:N anotacoes |
| `sessoes_captura` | id, projeto_id, nome, origem ENUM(upload, webcam, import, inspecao), local, iluminacao, camera_id, sessao_inspecao_id (nullable), capturado_em, observacao | 1:N imagens |
| `imagens` | id, projeto_id, sessao_id, arquivo, **arquivo_original** (nullable), thumb, largura, altura, sha256, nome_original, status ENUM(sem_rotulo, rascunho, revisada), sem_objetos BOOL, capturado_em, criado_em; UNIQUE(projeto_id, sha256) | 1:N anotacoes; N:M datasets via dataset_imagens |
| `anotacoes` | id, imagem_id, classe_id, xc, yc, w, h, origem ENUM(manual, modelo, import), conf, **modelo_id** (nullable), criado_em | N:1 imagens, classes, modelos |
| `datasets` | id, projeto_id, versao INT, nome, modo ENUM(aleatorio, por_sessao, importado), proporcao_treino, seed, sessoes_val_json, sessoes_teste_json, n_treino, n_val, n_teste, caixas_por_classe_json, pasta (materializada), data_yaml, hash_conteudo, limitacoes_json, criado_por, criado_em; UNIQUE(projeto_id, versao) | 1:N dataset_imagens, treinos, avaliacoes |
| `dataset_imagens` | dataset_id, imagem_id, particao ENUM(train, val, test); PK composta | — |
| `treinos` | id, projeto_id, dataset_id, nome, grupo_experimento, status ENUM(na_fila, executando, concluido, cancelado, falhou, importado), origem ENUM(local, colab), modelo_base, pesos_iniciais, epochs, imgsz, batch, patience, seed, device, params_json, comando_equivalente, pid, **pid_create_time**, pasta, epoca_atual, melhor_epoca, metricas_json, versoes_json, tempo_total_s, erro, agendar_para, criado_por, criado_em, iniciado_em, finalizado_em; **UNIQUE(projeto_id, nome)** | 1:N treino_epocas; 1:0..1 modelos |
| `treino_epocas` | id, treino_id, epoca, train_box, train_cls, train_dfl, val_box, val_cls, val_dfl, precision, recall, map50, map50_95, fitness, lr, tempo_s, **final_eval BOOL**; UNIQUE(treino_id, epoca, final_eval) | N:1 treinos |
| `modelos` | id, projeto_id, treino_id (nullable), versao INT, nome, arquivo, arquivo_onnx (nullable), tamanho_bytes, sha256, nomes_json, framework_versao, metricas_json (inclui conf_sugerida, melhor_epoca), origem ENUM(treino, importado), criado_em; UNIQUE(projeto_id, versao) | 1:N avaliacoes, sessoes_inspecao, implantacoes |
| `implantacoes` | id, projeto_id, modelo_id, modelo_anterior_id, usuario_id, motivo, inicio, fim | N:1 projetos, modelos |
| `avaliacoes` | id, modelo_id, dataset_id, particao, conf, iou, metricas_json, por_classe_json, matriz_json, velocidade_json (gpu/cpu ms/img), conf_sugerida, pasta, contaminado BOOL, rigor_json, **criado_por**, criado_em | N:1 modelos, datasets |
| `jobs` | id, **empresa_id, projeto_id, criado_por**, tipo ENUM(avaliar, predizer_lote, exportar, sugerir_lote), status, params_json, pasta, pid, pid_create_time, progresso, resultado_json, erro, criado_em, finalizado_em | genérico para subprocessos não-treino; filtrado por `empresa_id` do token |
| `sessoes_inspecao` | id, empresa_id, projeto_id, modelo_id, camera_id, linha_id, turno (de início), operador_id, modo ENUM(teste, linha), **origem ENUM(real, demo, importado)**, conf_operacao, conf_tracker, frames_confirmacao, t_confirmacao_ms, fracao_nc_min, dispositivo, iniciada_em, encerrada_em, total_pecas, total_nc, total_indeterminadas, por_classe_json, fps_medio, fps_min, latencia_decisao_p50_ms, latencia_decisao_p95_ms, latencia_frame_p50_ms, sinais_emitidos, sinais_falhos, status ENUM(ativa, pausada, encerrada, erro) | 1:N eventos |
| `eventos` | uuid PK, sessao_id, track_id, **classe_final_id**, classe_nome, nao_conforme BOOL, veredito ENUM(conforme, nao_conforme, indeterminada), **conf_max_nc, conf_max_geral**, conf_media, fracao_nc, frames, bbox_json, crop, frame_full, **primeiro_ts**, t_captura, t_inferencia, t_decisao, t_sinal, **latencia_frame_ms, latencia_decisao_ms**, ts, **turno**, revisao ENUM(pendente, confirmado, rejeitado) (S), revisado_por, revisado_em, imagem_id (nullable), sinal_enviado BOOL | N:1 sessoes_inspecao, classes; 1:N logs_saida |
| `regras_saida` | id, projeto_id, **linha_id (nullable = todas)**, nome, classes_json, conf_min, frames_min, cooldown_ms, atraso_ms, pulso_ms, tipo ENUM(lampada, webhook, serial), params_json, estado_seguro_json, ativo | 1:N logs_saida |
| `logs_saida` | id, regra_id, evento_uuid (nullable), ts, t_sinal, latencia_ms, sucesso BOOL, ack BOOL, resposta, tentativas, teste BOOL | N:1 regras_saida, eventos |
| `auditoria` (S) | id, usuario_id, acao, entidade, entidade_id, detalhes_json, ip, ts | N:1 usuarios |

```mermaid
erDiagram
  empresas ||--o{ usuarios : tem
  empresas ||--o{ licencas : tem
  empresas ||--o{ linhas : opera
  empresas ||--o{ projetos : tem
  linhas ||--o{ cameras : possui
  linhas ||--o{ regras_saida : estacao
  projetos ||--o{ classes : define
  projetos ||--o{ sessoes_captura : agrupa
  sessoes_captura ||--o{ imagens : contem
  imagens ||--o{ anotacoes : possui
  classes ||--o{ anotacoes : rotula
  modelos ||--o{ anotacoes : sugeriu
  projetos ||--o{ datasets : versiona
  datasets ||--o{ dataset_imagens : particiona
  imagens ||--o{ dataset_imagens : entra
  datasets ||--o{ treinos : alimenta
  treinos ||--o{ treino_epocas : registra
  treinos ||--o| modelos : gera
  modelos ||--o{ avaliacoes : avaliado
  datasets ||--o{ avaliacoes : sobre
  projetos ||--o{ jobs : executa
  projetos ||--o{ implantacoes : historico
  modelos ||--o{ implantacoes : ativado
  projetos ||--o{ sessoes_inspecao : inspeciona
  modelos ||--o{ sessoes_inspecao : usa
  cameras ||--o{ sessoes_inspecao : capta
  linhas ||--o{ sessoes_inspecao : em
  usuarios ||--o{ sessoes_inspecao : opera
  sessoes_inspecao ||--o{ eventos : produz
  sessoes_inspecao ||--o| sessoes_captura : amostra
  eventos ||--o| imagens : enviado_ao_dataset
  projetos ||--o{ regras_saida : configura
  regras_saida ||--o{ logs_saida : dispara
  eventos ||--o{ logs_saida : origina
  usuarios ||--o{ auditoria : registra
```

Invariantes: (1) `classes.class_id` = `classes.txt` = `names` do `data.yaml`; (2) datasets imutáveis **por materialização** (hardlinks + cópia dos rótulos; nova versão para qualquer mudança; hash conferido no `POST /treinos`); (3) um único modelo ativo por projeto, toda ativação gera `implantacoes`; (4) `avaliacoes.contaminado = true` se modelo importado ou interseção de sha256 entre partição avaliada e dataset de treino; (5) `eventos.nao_conforme` deriva do veredito (`fracao_nc` + `conf_max_nc`), nunca do nome da classe; se NC, `classe_final` é uma classe `eh_defeito`; (6) somente a API escreve em `app.db`; (7) `melhor_epoca` vem de `epochs.jsonl`/`results.csv`, nunca do checkpoint; (8) `conf_tracker ≤ conf_operacao`.

---

## 8. API

Prefixo `/api`. Auth `Authorization: Bearer <access>` (access de 8 h no MVP; refresh rotativo de 7 dias é S). Para `<img>`/downloads: ticket curto `?t=` (HMAC-SHA256 com `SECRET_KEY`, 60 s, escopo `inspecao:{id}` ou `arquivo:{caminho}`), nunca o access token na URL. Rate limit `5/min` em `/auth/login` e `/auth/pin` (M²). Todas as consultas filtram `empresa_id` do token (inclusive `jobs`). OpenAPI em `/docs`; `openapi.json` gerado sem servidor por `scripts/gen_openapi.py` (importa `app.main:app`) → `openapi.d.ts` no front. **Rotas estáticas são declaradas antes das parametrizadas** no mesmo router (`/treinos/comparacao` antes de `/treinos/{id}`; `/exportacoes/*.csv` em router próprio) — teste de API para cada uma.

| Grupo | Endpoints |
|---|---|
| Auth | `POST /auth/login` · `POST /auth/logout` · `GET /auth/me` · (S) `POST /auth/refresh` · `GET /auth/pin/operadores` · `POST /auth/pin` |
| Sistema | `GET /sistema/ambiente` (CUDA, GPU, **VRAM livre/total via `mem_get_info`**, versões, disco, treino em execução e órfãos, inspeção ativa, câmeras por nome) · `GET /sistema/cameras/dispositivos` · `GET /sistema/portas-seriais` (S) · `POST /sistema/backup` |
| Empresa | `GET/PUT /empresa` · `GET/PUT /empresa/licenca` · (S) `GET /empresa/auditoria?page` |
| Usuários | `GET/POST /usuarios` · `GET/PUT/DELETE /usuarios/{id}` · (S) `PUT /usuarios/{id}/pin` |
| Linhas | `GET/POST /linhas` · `PUT/DELETE /linhas/{id}` |
| Câmeras | `GET/POST /cameras` · `PUT/DELETE /cameras/{id}` · `GET /cameras/{id}/testar` (1 JPEG; grava `testada_em`) · `POST /cameras/{id}/video` (upload do vídeo da fonte `arquivo`) |
| Projetos | `GET/POST /projetos` · `GET/PUT/DELETE /projetos/{id}` · `GET /projetos/{id}/resumo` · `GET /projetos/{id}/jobs?status` · `GET /projetos/{id}/export.zip` · (S) `GET /projetos/{id}/checklist` · `GET /projetos/{id}/lint` |
| Classes | `GET/POST /projetos/{id}/classes` · `PUT/DELETE /classes/{id}` |
| Sessões | `GET/POST /projetos/{id}/sessoes` · `PUT /sessoes/{id}` |
| Imagens | `POST /projetos/{id}/imagens` (multipart) · `POST /projetos/{id}/imagens/importar` · `GET /projetos/{id}/imagens?sessao&status&classe&page` · `GET/DELETE /imagens/{id}` · `GET /imagens/{id}/arquivo?t=&original=` · `GET /imagens/{id}/thumb?t=` |
| Anotações | `GET /imagens/{id}/anotacoes` · `PUT /imagens/{id}/anotacoes` · `POST /imagens/{id}/sugerir?modelo_id&conf` · (S) `POST /projetos/{id}/sugerir-lote` (job) |
| Datasets | `POST /projetos/{id}/datasets/previa` · `POST /projetos/{id}/datasets` · `GET /projetos/{id}/datasets` · `GET /datasets/{id}` · `DELETE /datasets/{id}` · `GET /datasets/{id}/rigor` · `GET /datasets/{id}/data.yaml` · `GET /datasets/{id}/data.zip` · (S) `GET /datasets/{id}/colab.ipynb` |
| Treinos | `POST /projetos/{id}/treinos` (202) · `GET /projetos/{id}/treinos` · `GET /treinos/comparacao?ids=1,2,3` · `POST /projetos/{id}/treinos/importar` · `GET /treinos/{id}` · `DELETE /treinos/{id}` · `GET /treinos/{id}/epocas` · `GET /treinos/{id}/eventos` (SSE) · `GET /treinos/{id}/log?tail=200` · `POST /treinos/{id}/cancelar` · `POST /treinos/{id}/forcar-parada` · `POST /treinos/{id}/otimizar-last` · `GET /treinos/{id}/artefatos` · `GET /treinos/{id}/artefatos/{nome}?t=` · `GET /treinos/{id}/relatorio` |
| Modelos | `POST /treinos/{id}/promover` · `GET /projetos/{id}/modelos` · `GET /modelos/{id}` · `POST /modelos/{id}/ativar` · `GET /projetos/{id}/implantacoes` · `POST /modelos/{id}/avaliar` (202 job) · `GET /modelos/{id}/avaliacoes` · `GET /avaliacoes/{id}` · `GET /avaliacoes/{id}/artefatos/{nome}?t=` · `GET /modelos/{id}/arquivo?formato&t=` · `GET /modelos/{id}/pacote.zip?t=` · (S) `POST /modelos/{id}/exportar?formato=onnx` (job) |
| Playground/jobs | `POST /modelos/{id}/predizer` (imagem) · `POST /modelos/{id}/predizer-lote {dataset_id, particao, conf}` ou `{pasta|video}` (S) (job) · `GET /jobs/{id}` · `GET /jobs/{id}/saida/{nome}?t=` |
| Inspeção | `POST /inspecoes` · `GET /inspecoes?filtros` · `GET /inspecoes/{id}` · `POST /inspecoes/{id}/pausar|retomar|encerrar` · `PUT /inspecoes/{id}/parametros {conf}` · `POST /inspecoes/{id}/marcar-erro` · `POST /inspecoes/{id}/capturar` · `GET /inspecoes/{id}/ticket` · `GET /inspecoes/{id}/mjpeg?t=` (máx. 3 clientes) · `WS /ws/inspecoes/{id}?token=` (token de WS de 5 min emitido por `/ticket`) · `GET /inspecoes/{id}/relatorio` (S) |
| Eventos | `GET /eventos?projeto&linha&turno&camera&classe&nc&revisao&inicio&fim&page` · `GET /eventos/{uuid}` · `GET /eventos/{uuid}/crop?t=` · `GET /eventos/{uuid}/frame?t=` · `POST /eventos/{uuid}/enviar-ao-dataset` · (S) `POST /eventos/{uuid}/revisar` |
| Exportações | `GET /exportacoes/eventos.csv?filtros` · `GET /exportacoes/inspecoes.csv?filtros` |
| Regras | `GET/POST /projetos/{id}/regras-saida` · `PUT/DELETE /regras-saida/{id}` · `POST /regras-saida/{id}/testar` · `GET /regras-saida/{id}/logs` · `POST /_webhook_teste` (receptor local que exibe o payload na tela) |
| Dashboard | `GET /dashboard/kpis?projeto&linha&turno&camera&inicio&fim&granularidade&ocultar_demo` |

**Streaming.** SSE de treino a cada 1 s: `{status, epoca, epochs, batch, batches, losses:[box,cls,dfl], ultima_epoca:{...}, eta_s, gpu_mem_gb, log_tail}` lendo `progress.json` (com `Path.read_bytes()` + retry em `PermissionError`/JSON parcial) + `treino_epocas`; encerra com `event: fim`. MJPEG: `StreamingResponse(media_type="multipart/x-mixed-replace; boundary=frame")` com gerador **assíncrono** acordado pelo `FrameHub` (cliente lento perde frames; limite de 3 clientes por inspeção). WS de inspeção: JSON ≤ 15 msg/s. Jobs: polling 2 s em `GET /jobs/{id}`; painel "Tarefas em execução" na barra lateral lista `GET /projetos/{id}/jobs?status=executando` para quem sai da página do Playground/avaliação.

**Formatos.** Anotações em px `[x1,y1,x2,y2,classe_id]` ou normalizadas `{xc,yc,w,h,classe_id}`; detecções `{id,cls,conf,xyxy}`; erros `{detail, codigo}` em pt-BR; datas ISO-8601 UTC; CSV UTF-8 com BOM (abre no Excel).

---

## 9. Frontend

Layout: barra lateral (Projetos · Inspeção · Dashboard · Histórico · Configurações · ícone "Tarefas" com contador); dentro do projeto, abas Dataset · Rotular · Datasets · Treinos · Modelos · Testar. Tudo em pt-BR com tooltips e glossário (**IoU**, mAP, recall, limiar do tracker × limiar de decisão, sessão, vazamento, tempo de resposta × custo por frame).

| Rota | Tela | Componentes-chave | Perfis |
|---|---|---|---|
| `/login` | Login (e-mail/senha; aviso de licença) | `LoginForm` | todos |
| `/kiosk` | Entrada por PIN (S; lista de operadores) | `PinPad` | operador |
| `/projetos` | Cards com imagens/caixas/modelo ativo/último treino; "Novo projeto" (nome, classes iniciais com cor e `eh_defeito`); checklist de onboarding (S) | `ProjetoCard`, `NovoProjetoModal`, `ChecklistProjeto` (S) | admin, supervisor |
| `/projetos/:id/dataset` | Painel de cobertura; galeria paginada (filtros sessão/status/classe); Upload (drop/ZIP); Importar; Capturar (modal webcam com "nova/continuar sessão" e `track.stop()` no fechamento); editar sessão | `Cobertura`, `ImageGrid`, `UploadDrop`, `CapturarModal`, `ImportarModal`, `SessaoForm` | admin, supervisor |
| `/projetos/:id/rotular/:imagemId?` | Editor react-konva; lista lateral; paleta de classes com atalhos; Sugerir caixas (mapeadas por nome, aviso de classes desconhecidas); Sem objetos; "Abrir no Label Studio"; aba Qualidade (S) | `Editor`, `Paleta`, `ListaImagens`, `useEditorStore`, `LintPanel` (S) | admin, supervisor |
| `/projetos/:id/classes` | CRUD de classes | `ClassesTable` | admin, supervisor |
| `/projetos/:id/datasets` | Lista de versões; Novo dataset (modo, proporção, seed, prévia, badge de vazamento/mesma cena); detalhe com `data.yaml`, painel de rigor, Baixar data.zip (colab.ipynb S); excluir | `NovoDatasetWizard`, `PreviaSplit`, `RigorPanel` | admin, supervisor |
| `/projetos/:id/treinos` | Card Ambiente (VRAM livre, órfãos); tabela de runs (grupo/seed/média±desvio); Novo treino (presets + avançado + agendar; VRAM exigida × livre); Importar my_model.zip; Comparar (tabela) | `AmbienteCard`, `TreinosTable`, `NovoTreinoForm`, `CompararTreinos` | admin, supervisor |
| `/projetos/:id/treinos/:tid` | Progresso (barra por época **e por batch**, ETA, gráficos via SSE, log); Cancelar/Forçar; abas Curvas · Matriz · P/R/F1 · Dataset · Augmentation · **Validação visual** (`val_batch*_labels/pred.jpg`) · Ficha · Pesos; Promover; Avaliar; Relatório | `ProgressoTreino`, `MetricChart`, `Artefatos`, `FichaExperimento` | admin, supervisor |
| `/projetos/:id/modelos` | Versões (origem, mAP, conf sugerida, tamanho, ativo); Ativar (motivo); histórico de implantações; Avaliar em dataset/partição; resultado (métricas, por classe, matriz PNG, **linha de IoU**, latência GPU × CPU, contaminado, Usar este limiar); Predizer sobre partição (galeria); Baixar pacote; Exportar ONNX (S) | `ModelosTable`, `ImplantacoesTimeline`, `AvaliacaoView`, `GaleriaPredicoes` | admin, supervisor |
| `/projetos/:id/testar` | Modelo + limiar; imagem → anotada + detecções + contagem ("aquecendo modelo" no primeiro uso); pasta/vídeo (S) | `Playground`, `JobProgress` | todos |
| `/inspecao` | Seleção projeto/câmera/modo/limiar (modelo só em `modo=teste` para admin/supervisor); mostra dispositivo previsto (GPU/CPU) pela VRAM livre → `/inspecao/:id` | `NovaInspecaoForm` | todos |
| `/inspecao/:id` e `/kiosk/inspecao/:id` (S) | `<img>` MJPEG + HUD (FPS, idade do frame, tempo de resposta p50/p95 vs meta, custo por frame, contagens, NC, indeterminadas, lâmpada, GPU/CPU); slider limiar (não operador); painel de eventos; botões; resumo ao encerrar; variante quiosque (S) | `AoVivo`, `Hud`, `Lampada`, `PainelEventos`, `useInspecaoWs`, `KioskLayout` (S) | todos |
| `/dashboard` | Filtros (com turno e "ocultar demo"); KPIs; Pareto; série temporal; tempo de resposta vs meta; sessões recentes; modelo ativo; sinais; custo evitado estimado (M²) | `KpiCard`, `ParetoChart`, `SerieChart`, `LatenciaCard` | admin, supervisor |
| `/historico` | Abas Sessões e Eventos; filtros; modal de evidência; enviar ao dataset; revisar (S); CSV | `SessoesTable`, `EventosTable`, `EvidenciaModal` | admin, supervisor, operador (próprias) |
| `/relatorios/treino/:id` (M²), `/relatorios/sessao/:id` (S) | Páginas imprimíveis | `RelatorioTreino`, `RelatorioSessao` | admin, supervisor |
| `/tarefas` (painel lateral) | Jobs em execução/recentes do projeto com progresso | `JobProgress` | admin, supervisor |
| `/config/cameras`, `/config/linhas`, `/config/regras`, `/config/usuarios`, `/config/empresa`, `/config/auditoria` (S) | CRUDs; testar captura; enviar vídeo da fonte `arquivo`; enumerar USB por nome; portas seriais (S); Disparar teste; últimos logs; licença; backup; auditoria (S) | `CamerasForm`, `LinhasForm` (turnos), `RegrasForm`, `UsuariosTable`, `LicencaCard`, `AuditoriaTable` (S) | admin (usuários/empresa/auditoria), supervisor (demais) |

Wireframe textual da inspeção (desktop; números ilustrativos com a ordem de grandeza esperada dentro do uvicorn — os reais são medidos na F5):

```
┌ Inspeção #42 · Tubos · Linha 1 · Turno 2 · modelo v2 (mAP50-95 0,6x, n=58) · GPU ┐
│ ┌──────────────────────────────┐ ┌ HUD ─────────────────────────────┐        │
│ │  MJPEG 1280x720 com caixas   │ │ FPS 17   idade do frame 41 ms    │        │
│ │                              │ │ Resposta p50 210 ms · p95 340 ms │        │
│ │                              │ │ (meta 300) · custo/frame p50 68  │        │
│ │                              │ │ Neste frame: Normal 1            │        │
│ │                              │ │ Acumulado: Normal 9 · Def 3      │        │
│ └──────────────────────────────┘ │ Total 12 · NC 3 · Indet. 1       │        │
│ Limiar decisão [====o====] 0,55  │ ● Lâmpada  [ NC ]  Últimos: [img]│        │
│ [Pausar] [Marcar erro E] [Capturar P] [Encerrar Esc]           [Tela cheia]   │
└───────────────────────────────────────────────────────────────────────────────┘
```

Biblioteca de UI: Tailwind 3.4 com componentes próprios (`Button`, `Card`, `Table`, `Modal`, `Field`), tokens de cor por classe, `text-6xl` no quiosque (S). Estado: react-query para servidor; zustand para editor e inspeção. Tipos: `openapi-typescript` a partir de `openapi.json` gerado por `scripts/gen_openapi.py` (`npm run gen:api` chama o script antes; a CI faz o mesmo sem servidor). Testes: vitest para conversão px↔normalizado do editor e para o mapeamento de classes por nome.

---

## 10. Pipeline de treino — implementação

**Disparo.** `POST /projetos/{id}/treinos` valida (incluindo `mem_get_info()` e hash do dataset), grava `treinos(status='na_fila')`, cria `runs/<slug>/` e devolve 202.

**Scheduler** (`app/services/training_scheduler.py`, **`threading.Thread` daemon** iniciada na `lifespan` — mesmo padrão do `EventWriter`; I/O de arquivo e SQLite não bloqueiam o event loop, então SSE/WS/MJPEG não travam no tick — tick de 2 s):
1. Se não há `executando` e há `na_fila` com `agendar_para <= now()`: descarrega o cache de modelos da API (`del` + `gc.collect()` + `torch.cuda.empty_cache()`), sinaliza ao `CameraWorker` ativo para migrar a `device=cpu`, escreve `runs/<slug>/params.json` (tudo que o worker precisa — o worker **não abre o banco**), abre `train.log`, lança:
   ```python
   flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
   proc = subprocess.Popen([sys.executable, "-m", "app.workers.train", "--pasta", str(pasta)],
       cwd=BACKEND_ROOT / "weights",            # check_amp carrega 'yolo11n.pt' relativo ao cwd → offline
       stdout=log, stderr=subprocess.STDOUT, creationflags=flags,
       env={**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONPATH": str(BACKEND_ROOT),
            "YOLO_CONFIG_DIR": str(STORAGE / ".ultralytics"),
            "PYTORCH_CUDA_ALLOC_CONF": "expandable_segments:True"})
   ```
   e grava `pid`, `pid_create_time = psutil.Process(pid).create_time()`, `status='executando'`, `iniciado_em`; guarda o `Popen` em memória. Opcional (S, `pywin32`): Job Object com `JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE` para os filhos morrerem com a API.
2. Para o treino `executando`: lê `progress.json` com `Path.read_bytes()` (janela mínima; tolera `PermissionError` e `JSONDecodeError` — repete no próximo tick), consome linhas novas de `epochs.jsonl` (offset guardado em memória) → `INSERT OR IGNORE treino_epocas`; se `done.json` existe → importa métricas finais, `versoes_json`, `tempo_total_s`, `status` (`concluido|cancelado|falhou`), e calcula **`melhor_epoca` = argmax de `fitness` (0,1·mAP50 + 0,9·mAP50-95, a fórmula do trainer) sobre as linhas de `epochs.jsonl` com `final_eval=false`** (fallback: `results.csv`); artefatos ficam em `runs/<slug>/train/`. Nunca lê `epoch` do checkpoint: o `final_eval()` roda `strip_optimizer` **antes** de `on_train_end` e grava `epoch=-1`.
3. Watchdog: `executando` sem `done.json` e (`proc.poll() is not None` **ou**, após restart da API, `not psutil.pid_exists(pid) or psutil.Process(pid).create_time() != pid_create_time`) → `falhou` ("processo encerrado inesperadamente"; `last.pt` disponível para retomar — S). Comparar `create_time` evita o falso `executando` eterno quando o Windows reutiliza o PID. Na `lifespan`, treinos `executando` órfãos são listados no card Ambiente com "Forçar parada".
4. O mesmo tick atende a tabela `jobs` (avaliar/predizer-lote/exportar/sugerir-lote), 1 job GPU por vez além do treino (jobs curtos rodam mesmo com treino ativo, em `device=cpu`).

**Worker** (`app/workers/train.py`; sem SQLAlchemy/FastAPI; **nenhum callback pode lançar — telemetria é best-effort**):

```python
if __name__ == "__main__":
    from multiprocessing import freeze_support; freeze_support()
    pasta = Path(args.pasta); p = json.loads((pasta / "params.json").read_text())
    from ultralytics import YOLO; import torch, ultralytics

    def escrever(nome, obj):                       # escrita atômica tolerante ao Windows
        tmp = pasta / f"{nome}.tmp"; tmp.write_text(json.dumps(obj))
        for tentativa in range(5):
            try: os.replace(tmp, pasta / nome); return
            except PermissionError: time.sleep(0.03)  # leitor com o arquivo aberto (WinError 5/32)
        log.warning("progresso não gravado: %s", nome)   # engole: progresso nunca derruba o treino

    # orçamento de VRAM medido (não o autobatch): recusa antes de alocar
    if p["device"] != "cpu":
        livre, total = torch.cuda.mem_get_info()
        if livre < p["vram_min_bytes"]:
            escrever("done.json", {"status": "falhou", "erro": f"VRAM livre {livre/1e9:.1f} GB < mínimo"}); sys.exit(2)

    def seguro(fn):                                # decorator: exceção de telemetria vira log
        def w(tr):
            try: fn(tr)
            except Exception: log.exception("callback %s", fn.__name__)
        return w

    estado = {"batch": 0, "batches": 0, "ult_progress": 0.0, "epocas_escritas": set(), "melhor_epoca": None}

    @seguro
    def on_train_epoch_start(tr):
        estado["batch"] = 0; estado["batches"] = len(tr.train_loader)
    @seguro
    def on_train_batch_end(tr):                    # BaseTrainer não tem 'batch_i': contamos aqui
        estado["batch"] += 1
        if time.time() - estado["ult_progress"] < 0.5: return   # throttle: ≤ 2 escritas/s
        estado["ult_progress"] = time.time()
        escrever("progress.json", {"epoca": tr.epoch + 1, "epochs": tr.epochs,
            "batch": estado["batch"], "batches": estado["batches"], "losses": tr.tloss.tolist(),
            "gpu_mem_gb": torch.cuda.max_memory_reserved() / 1e9 if torch.cuda.is_available() else 0,
            "ts": time.time()})
    @seguro
    def on_train_epoch_end(tr):
        if (pasta / "CANCEL").exists(): tr.stop = True
    @seguro
    def on_fit_epoch_end(tr):                      # métricas de validação prontas
        ep = tr.epoch + 1
        final_eval = ep in estado["epocas_escritas"]          # o trainer dispara este callback de novo no final_eval()
        if not final_eval:
            estado["epocas_escritas"].add(ep)
            if tr.fitness is not None and tr.fitness == tr.best_fitness: estado["melhor_epoca"] = ep
        linha = {"epoca": ep, "final_eval": final_eval, **tr.label_loss_items(tr.tloss, prefix="train"), **tr.metrics,
                 "fitness": float(tr.fitness or 0), "best_fitness": float(tr.best_fitness or 0), "ts": time.time()}
        with open(pasta / "epochs.jsonl", "a") as f: f.write(json.dumps(linha) + "\n")   # append nunca conflita
    @seguro
    def on_train_end(tr):
        escrever("done.json", {"status": "cancelado" if (pasta / "CANCEL").exists() else "concluido",
            "best": str(tr.best), "last": str(tr.last), "save_dir": str(tr.save_dir),
            "melhor_epoca": estado["melhor_epoca"],            # o scheduler confere contra o argmax do jsonl
            "metricas_best": {k: float(v) for k, v in tr.metrics.items()},   # métricas do best.pt (final_eval)
            "versoes": {"ultralytics": ultralytics.__version__, "torch": torch.__version__,
                        "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu"}})

    model = YOLO(p["pesos_iniciais"])              # weights/yolo11s.pt ou best.pt anterior
    for ev, fn in {...}.items(): model.add_callback(ev, fn)
    try:
        model.train(data=p["data_yaml"], epochs=p["epochs"], imgsz=p["imgsz"], batch=p["batch"],
                    device=p["device"], workers=0, amp=True, cache="ram", patience=p["patience"],
                    seed=p["seed"], deterministic=True, project=str(pasta), name="train", exist_ok=True,
                    plots=p.get("plots", True), pretrained=True, close_mosaic=p["close_mosaic"], verbose=True, **p["augment"])
    except Exception as e:
        escrever("done.json", {"status": "falhou", "erro": repr(e)}); raise
```

Decisões: `workers=0` (evita spawn de DataLoader no Windows; `cache="ram"` compensa); `batch=16` para yolo11s@640 (≈ 4 GB com AMP — apertado nos ~5,2 GB que sobram depois do desktop), `batch=4` para yolo11m, yolo11l/x bloqueados na UI; **`vram_min_bytes` por preset** (2,5 / 4,5 / 5,0 GB) conferido com `mem_get_info()` na API e no worker; `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True` reduz fragmentação; `patience=25`; pesos COCO pré-baixados em `backend/weights/` (**cwd do worker**, para o `check_amp` achar `yolo11n.pt` offline); fontes `Arial.ttf` **e** `Arial.Unicode.ttf` pré-buscadas em `YOLO_CONFIG_DIR` (o plotting usa `Arial.ttf` para nomes ASCII); `project=` absoluto; slugs sem acento; preset Rápido com `plots=False` e `close_mosaic=2` (com `epochs=8`, `close_mosaic=10` nunca fecharia o mosaico: `epoch == epochs − close_mosaic` = −2); `epochs.jsonl` só com append (append nunca conflita com leitura). **Teste Windows-only** em `tests/api/test_treinos_scheduler.py`: worker simulado reescrevendo `progress.json` em loop enquanto o tick lê com o arquivo aberto → nenhuma exceção escapa; `melhor_epoca > 0` a partir de um jsonl sintético com linha duplicada de `final_eval`.

**Estrutura de um run:**
```
storage/demo/tubos/runs/v2-s0/
├── params.json  progress.json  epochs.jsonl  done.json  train.log  CANCEL (se cancelado)
└── train/  args.yaml  results.csv  results.png  confusion_matrix*.png  PR_curve.png  F1_curve.png
    P_curve.png  R_curve.png  labels.jpg  labels_correlogram.jpg  train_batch*.jpg  val_batch0_*.jpg
    └── weights/ best.pt  last.pt
```

**SSE** combina `progress.json` (batch/batches reais) + `treino_epocas` + tail de `train.log`; ETA = tempo médio por batch × batches restantes. `GET /treinos/{id}/artefatos` lista `train/` e serve PNG/JPG/CSV/YAML por `FileResponse` com ticket.

**Tempo esperado (RTX 3060 6 GB):** yolo11n 8 épocas com ~250 imagens ≈ 2–3 min (cronometrar em F2 com o navegador aberto e registrar no README); yolo11s 60 épocas ≈ 12–18 min; 3 seeds ≈ 45–60 min (rodam de madrugada via `agendar_para`). CPU (plano B extremo): yolo11n 3 épocas ≈ 5 min. Primeira inferência CUDA num processo: 5–20 s (warm-up na `lifespan` e ao ativar modelo).

**Experimentos oficiais (marcos):**
- `grupo_experimento="v1-oficial"` (fim da F2): yolo11s/60/640/16 sobre o dataset v1 (por sessão, só 26/08) — **1 seed obrigatória no marco**; seeds 1–2 de madrugada.
- `grupo_experimento="v2-oficial"` (fim da F4, **antes** da F5): 3 seeds sobre o dataset v2 (treino = 26/08 + rig-A + celular-C; validação = rig-B; teste congelado = celular-D) + **uma única** avaliação no teste; é o número final da monografia e o modelo da banca.
- `grupo_experimento="v2-loso"` (GPU ociosa, sem dev-time): leave-one-session-out sobre as 5 sessões — cobre o "k-fold" dos trabalhos futuros.
- `v1-cross` (F4): v1 avaliado nas sessões novas → figura "generalização entre sessões" (§6.6).

---

## 11. Inferência — implementação

`app/inference/` não importa FastAPI nem SQLAlchemy; recebe uma `queue.Queue` de saída e callbacks. É o pacote que vira `visao-station` no piloto (ou um segundo processo já na F5 se o FPS medido for < 15).

**Grabber + CameraWorker (threads):**

```python
class Grabber(threading.Thread):                  # lê sempre; guarda só o último frame (USB, arquivo, RTSP)
    def run(self):
        while not self.stop_evt.is_set():
            ok, frame = self.cap.read(); t = time.perf_counter()
            if not ok: self.falhas += 1; time.sleep(0.02); continue
            with self.lock: self.ultimo = (frame, t, self.cap.get(cv2.CAP_PROP_POS_MSEC))
            if self.arquivo: time.sleep(1 / self.fps_alvo)   # fonte 'arquivo' respeita o FPS nominal

class CameraWorker(threading.Thread):
    def run(self):
        grab = Grabber(abrir_fonte(self.camera)); grab.start()
        model = YOLO(self.modelo_arquivo); model.predict(np.zeros((640, 640, 3), np.uint8), device=self.device, verbose=False)  # warm-up
        pt = PieceTracker(self.cfg, self.classes, fps_inicial=self.camera.fps_alvo)
        while not self.stop_evt.is_set():
            if self.pause_evt.is_set(): time.sleep(0.05); continue
            frame, t_captura, pos_ms = grab.ultimo_novo(timeout=1.0)   # t_captura = instante em que o frame ficou disponível no software
            if frame is None: self.saidas.estado_seguro("WARN"); grab.reconectar(); continue
            t0 = time.perf_counter(); self.idade_frame_ms = (t0 - t_captura) * 1000
            r = model.track(frame, persist=True, tracker=str(TRACKER_YAML), conf=self.cfg.conf_tracker,   # 0,10
                            iou=0.5, imgsz=self.imgsz, half=self.gpu, device=self.device, verbose=False)[0]
            t_inf = time.perf_counter()
            pecas = pt.atualizar(r, frame, t_captura, t_inf, conf_operacao=self.conf_operacao.value, fps=self.fps())
            for peca in pecas:                              # peças fechadas neste frame
                peca.t_decisao = time.perf_counter()
                evento = peca.para_evento(uuid4(), crop=recortar(frame, peca.bbox))
                self.regras.avaliar(evento)                 # enfileira sinais (t_sinal preenchido pelo dispatcher)
                self.saida.put(("evento", evento))
            if self.sampler: self.sampler.observar(frame, r, pecas)   # S
            anotado = desenhar(frame, r, self.classes, conf_min=self.conf_operacao.value, hud=pt.snapshot())
            self.hub.publicar(jpeg=cv2.imencode(".jpg", anotado, [cv2.IMWRITE_JPEG_QUALITY, 75])[1].tobytes(),
                              dados=pt.snapshot(fps=self.fps(), idade=self.idade_frame_ms, lat=self.latencias.p50_p95()))
        model.predictor.trackers[0].reset(); grab.parar(); self.saidas.estado_seguro("OK"); self.hub.fechar()
```

**PieceTracker (contagem/dedupe):** estado por `track_id` `{primeiro_ts, ultimo_ts, frames, votos: Counter, confs_por_classe, conf_max_nc, conf_max_geral, bbox, t_captura_confirmacao, estado}`; a cada frame atualiza tracks vistos e **expira sempre** (mesmo sem detecção) tracks com `ts − ultimo_ts > t_esquece_ms`. **Confirmação por tempo ou frames, o que vier primeiro** (`t_confirmacao_ms=200` ou `frames_confirmacao=5`): a 27 FPS dá no mesmo; a 6 FPS em CPU a peça não fica > 1 s "rastreando". Veredito: `fracao_nc = frames em classes eh_defeito / frames`; `nao_conforme = fracao_nc ≥ fracao_nc_min and conf_max_nc ≥ conf_operacao`, onde **`conf_max_nc` = máximo de conf entre detecções de classes `eh_defeito`** (uma peça "Normal 0,90 em 3 frames + Defeito 0,30 em 2 frames" **não** vira NC só porque `conf_max_geral` = 0,90); **`classe_final`**: se NC, a classe `eh_defeito` majoritária (desempate pela maior conf média); senão, voto majoritário geral. Track que expira antes de confirmar → `indeterminada` (contada, sem sinal). **Um evento por track** garantido por um conjunto LRU de `track_id` já fechados (mantidos por ≥ `track_buffer / fps` s): se o ByteTrack reassociar o mesmo id depois de o PieceTracker fechar a peça, a atualização é ignorada. Ao mudar de dispositivo/FPS, `track_buffer` é recalculado (≈ 1 s de frames). Re-entrada (peça sai e volta) gera novo track — mitigada pelo rig (peça passa uma vez); documentada como limitação e medida com as fixtures.

**Latência (duas métricas por evento):** `latencia_frame_ms = (t_sinal − t_captura_confirmacao) × 1000` ("custo por frame": inferência + decisão + sinal) e **`latencia_decisao_ms = (t_sinal − primeiro_ts) × 1000`** ("tempo de resposta": do primeiro frame em que a peça foi vista até o sinal — inclui a acumulação dos frames de confirmação; é a que o HUD, o dashboard, `linhas.meta_latencia_ms` e a monografia usam). Sem sinal, `t_decisao` substitui `t_sinal`. Definição no glossário e no relatório: *"latência medida a partir da disponibilização do frame no software; exclui exposição, transferência USB e fila do driver (≈ +1 período de frame)"*. Para um número ponta a ponta, medir uma vez com LED/relógio filmado na cena e registrar em `docs/monografia/latencia.md`. `deque(maxlen=100)` para p50/p95 no HUD; persistido em `eventos` e `logs_saida`.

**FrameSampler (S):** condições (§6.2); grava JPEG limpo em `inspecoes/<id>/amostras/` e enfileira `("imagem", {sha256, caixas_norm, sessao_inspecao_id})`; o `EventWriter` cria `imagens` + `anotacoes(origem=modelo)`. Os botões "Capturar"/"Marcar erro" (M²) usam o mesmo caminho manualmente.

**EventWriter (thread na API):** consome a fila; grava em lotes de até 50 ou a cada 500 ms; `INSERT OR IGNORE` por UUID (idempotente); deriva `eventos.turno` por `resolve_turno(linha, evento.ts)`; atualiza contadores de `sessoes_inspecao`; ao encerrar, calcula fps médio/min e p50/p95 finais.

**FrameHub:** último JPEG + JSON com `threading.Condition`; o gerador MJPEG assíncrono é acordado por `loop.call_soon_threadsafe(evento.set)`; WS envia JSON com limite de 15 msg/s; `lampada` com `ate = ts + 2 s`; máximo 3 clientes MJPEG.

**RuleEngine + OutputDispatcher:** para cada regra ativa (do projeto e da linha da sessão ou `linha_id` nulo): `classe_final ∈ classes_json and conf_max_nc ≥ conf_min and frames ≥ frames_min and ts − ultimo_disparo ≥ cooldown_ms` → enfileira `Sinal(regra, evento_uuid, executar_em = now + atraso_ms)`. Dispatcher (thread + `queue.PriorityQueue` por `executar_em`): executa com até 3 tentativas, carimba `t_sinal`, espera 2xx (webhook) ou ACK (serial, S), agenda `pulso_ms` para desligar, grava `logs_saida` via fila. Adaptadores implementam `AcaoSaida.executar(payload) -> ResultadoSinal(sucesso, ack, resposta)` e `estado_seguro(estado)`. Webhook: corpo `{evento_id, projeto, linha, camera, classe, conf, fracao_nc, ts, latencia_decisao_ms, crop_url}`, `X-Signature: sha256=<hmac>`, `X-Evento-Id`. Serial (S): conexão aberta uma vez por worker com handshake `PING`/`ACK` após 2 s; porta e baud em `params_json`.

**Playground:** imagem no processo web com cache de **1 modelo** (`threading.Lock`), `device=cpu` durante treino, warm-up ao carregar; pasta/vídeo em `app.workers.predict_folder` (S).

**Fixtures de contagem (teste automatizado):** 3 vídeos curtos gravados no rig (`tests/fixtures/contagem/`): `simples_10.mp4` (10 peças, 1 por vez, incluindo 2–3 peças que o modelo vê com conf 0,25–0,6), `reentrada_5.mp4` (peça sai e volta), `duplas_6.mp4` (2 peças simultâneas), com `verdade.json` `{pecas, nc}`. `test_contagem_fixtures.py` roda `PieceTracker` sobre o **modelo v2** e afirma `|contadas − esperadas| ≤ 1` e `nc == esperado`; calibra `t_confirmacao_ms`, `track_buffer`, `match_thresh`. `test_piece_tracker.py` (sem GPU) cobre: confirmação por tempo × frames, expiração sem detecção, indeterminada, fração NC 0,39 × 0,41, "Normal 55 % / DefA 25 % / DefB 20 %", duas classes de defeito, "Normal 0,90 × Defeito 0,30" (não é NC), reassociação de id fechado (LRU), sequência sintética a **8 FPS** (um evento por peça). `test_camera_worker_arquivo.py` (marcado `slow`, CPU): yolo11n sobre `simples_10.mp4` pela fonte `arquivo` → eventos gerados e `EventWriter` gravando. Métrica de contagem (precisão/recall de peças, duplicatas, perdas) entra na monografia.

---

## 12. Estrutura do repositório

```
C:/projetos/VisaoComp/
├── README.md                      # rodando localmente, Dia 0 (Python/driver), go/no-go CUDA, roteiro da banca, plano B, backup
├── .gitignore                     # storage/, .venv/, node_modules/, *.pt (exceto LFS), *.onnx, *.db, *.cache, .env, backend/weights/, backend/yolo11n.pt
├── .gitattributes                 # docs/runs_oficiais/**/best.pt filter=lfs
├── .env.example
├── run_dev.ps1  run_demo.ps1  reset_demo.ps1  backup.ps1
├── .github/workflows/ci.yml       # ruff + pytest (unit + api, torch cpu) + gen_openapi + npm run build + vitest
├── docs/
│   ├── arquitetura.md  roteiro_banca.md (demo 6 min + estendida)  rig_demo.md (portátil, lista de materiais, montagem em 5 min)
│   ├── campanha_captura.md  decisoes.md (ADRs: pins, classes, Python, driver, editor×LS, cortes)  burndown.md
│   ├── monografia/ (metricas_v2.md com sha256 dos pesos, comparacao.csv, generalizacao_sessoes.md, latencia.md, contagem.md, usabilidade.md, limitacoes.md)
│   ├── runs_oficiais/ (v1-oficial-s0, v2-oficial-s{0,1,2}, v1-cross: best.pt via LFS + results.csv + PNGs + args.yaml, ~40 MB cada)
│   └── colab/Train_YOLO_Models_template.ipynb (sem a célula de split; S)
├── scripts/
│   ├── emitir_licenca.py          # gera par Ed25519 (fornecedor) e emite .lic
│   ├── importar_legado.py         # Modelo_Tubos + my_model_tubos.pt (+ train3 dos géis, S) → seed
│   ├── gravar_fixtures.py         # grava vídeos de contagem no rig
│   ├── gen_openapi.py             # importa app.main:app e grava openapi.json (sem servidor; usado pela CI)
│   ├── backup.py                  # sqlite3 .backup() em Python + robocopy storage/ e docs/runs_oficiais/
│   └── baixar_yolo_detect.py      # baixa utils/yolo_detect.py do repositório do Edje e aplica o patch do --thresh
├── arduino/sinal_nc/sinal_nc.ino  # S
├── backend/
│   ├── requirements.txt  requirements-gpu.txt  requirements-ci.txt  alembic.ini  alembic/versions/  pyproject.toml (ruff, pytest)
│   ├── weights/                   # yolo11n.pt yolo11s.pt yolo11m.pt (gitignored, baixados por setup.ps1; cwd do worker)
│   ├── tests/
│   │   ├── unit/ test_split.py test_yolo_parser.py test_piece_tracker.py test_regras.py test_licenca.py test_ticket.py test_turno.py test_rigor.py test_bytetrack_yaml.py test_mapeamento_classes.py
│   │   ├── api/  test_auth.py test_projetos.py test_imagens.py test_datasets.py test_treinos_scheduler.py (worker simulado + teste Windows de os.replace) test_inspecoes.py test_rotas_estaticas.py test_jobs.py
│   │   ├── slow/ test_contagem_fixtures.py test_camera_worker_arquivo.py
│   │   └── fixtures/ mini_dataset/ (12 imagens) contagem/ (3 vídeos + verdade.json) epochs_sintetico.jsonl
│   └── app/
│       ├── main.py  config.py (YOLO_CONFIG_DIR + settings sync=False antes de importar ultralytics)  db.py
│       ├── models/   empresa.py usuario.py linha.py camera.py projeto.py imagem.py dataset.py treino.py modelo.py job.py inspecao.py evento.py saida.py auditoria.py
│       ├── schemas/  (Pydantic por domínio)
│       ├── api/      auth.py sistema.py empresa.py usuarios.py linhas.py cameras.py projetos.py classes.py sessoes.py imagens.py anotacoes.py datasets.py treinos.py modelos.py avaliacoes.py playground.py jobs.py inspecoes.py eventos.py exportacoes.py regras.py dashboard.py relatorios.py
│       ├── core/     security.py rbac.py licenca.py tickets.py storage.py gpu.py (mem_get_info, cache de modelos) auditoria.py ratelimit.py
│       ├── services/ imagens.py anotacoes.py split.py materializar.py rigor.py training_scheduler.py artefatos.py modelos.py pacote.py dashboard.py relatorios.py turnos.py retencao.py event_writer.py
│       ├── inference/ grabber.py camera_worker.py fontes.py frame_hub.py piece_tracker.py frame_sampler.py desenho.py regras.py saidas.py latencia.py
│       ├── tracking/bytetrack_linha.yaml   # cópia integral do bytetrack.yaml do Ultralytics com valores alterados
│       ├── workers/  train.py evaluate.py predict_folder.py export.py
│       └── seed.py                # python -m app.seed --demo [--sem-geis]
├── frontend/
│   ├── package.json vite.config.ts tailwind.config.js tsconfig.json vitest.config.ts
│   └── src/
│       ├── main.tsx App.tsx router.tsx
│       ├── api/ client.ts openapi.d.ts hooks/ (por domínio)
│       ├── components/ (Layout, Sidebar, TarefasPanel, KpiCard, ImageGrid, ProgressBar, MetricChart, Lampada, RigorPanel, ChecklistProjeto (S))
│       ├── features/ auth/ projetos/ dataset/ rotular/ datasets/ treinos/ modelos/ playground/ inspecao/ kiosk/ dashboard/ historico/ relatorios/ configuracoes/
│       └── styles/index.css
└── storage/ (runtime, gitignored)
    ├── app.db
    ├── .ultralytics/
    └── demo/tubos/{originals,images,thumbs,labels,datasets,runs,models,inspecoes}  demo/videos/  (demo/geis/ se --sem-geis não for usado)
```

---

## 13. Setup do ambiente — comandos exatos

**Dia 0 (antes do `git init`) — higiene de segurança e base do ambiente (responsável: Felipe; ~2 h):**
1. Rotacionar a senha do banco Supabase usado pelo DETEKTA (painel do Supabase → Database → Reset password) e revogar chaves de API antigas.
2. `Remove-Item -Recurse -Force C:\projetos\DETEKTA_PY\build, C:\projetos\DETEKTA_PY\dist` (binários com a credencial embutida). Nunca copiar `core/cloud.py` para o repositório novo.
3. **Instalar o Python 3.11.9 x64 do python.org em `C:\Python311`** ("Add to PATH") e **desabilitar os App Execution Aliases** de `python.exe`/`python3.exe` (Configurações → Aplicativos → Configurações avançadas de aplicativos → Aliases de execução). O build da Microsoft Store (atual) tem virtualização de sistema de arquivos, não roda em contexto de serviço/Task Scheduler com outro usuário e tem histórico com wheels grandes (torch cu126 ≈ 2,5 GB); descobrir isso depois custa a venv inteira. Registrar o caminho absoluto `C:\Python311\python.exe` nos scripts `.ps1`.
4. **Atualizar o driver NVIDIA** (Game Ready ou Studio; qualquer ≥ 560 serve, os atuais são ≥ 580). É a ação mais barata e elimina o ramo de fallback cu124 por compatibilidade de versão menor (driver 555.99 = CUDA 12.5).
5. `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` (o Windows 11 Home vem `Restricted` e bloqueia `Activate.ps1`).
6. Confirmar que `C:\projetos\VisaoComp` está vazio; só então `git init` + `git lfs install`.

**Backend:**
```powershell
cd C:\projetos\VisaoComp\backend
C:\Python311\python.exe -m venv .venv; .\.venv\Scripts\Activate.ps1
python -c "import sys; print(sys.executable)"     # deve apontar para backend\.venv, criada a partir de C:\Python311
python -m pip install --upgrade pip
pip install -r requirements-gpu.txt                # torch/torchvision cu126
pip install -r requirements.txt
python -c "import torch; print(torch.__version__, torch.version.cuda, torch.cuda.is_available(), torch.cuda.get_device_name(0)); print('VRAM livre/total GB', [round(x/1e9,2) for x in torch.cuda.mem_get_info()])"
# esperado: 2.7.1+cu126 12.6 True NVIDIA GeForce RTX 3060 Laptop GPU  ·  livre ≈ 5,2 de 6,4
```
Go/no-go (D+1, registrado em `docs/decisoes.md`) — **verificação**, não decisão (o driver já foi atualizado):
```powershell
$t = Get-Date; yolo detect train data=coco8.yaml model=yolo11n.pt epochs=1 imgsz=640 device=0; (Get-Date) - $t
# (não usar Measure-Command: ele engole a saída e a mensagem de erro do driver)
```
- Concluiu em < 3 min com `device=0` → **GO cu126**.
- Erro de driver (`cudaErrorCallRequiresNewerDriver` / "driver version is insufficient") só se o driver não pôde ser atualizado → `pip uninstall -y torch torchvision; pip install --index-url https://download.pytorch.org/whl/cu124 torch==2.6.0 torchvision==0.21.0` e repetir; rodar a mesma época em cu124 no mesmo dia e escolher o que passar.
- Nada funciona na GPU → o roteiro muda: treino ao vivo em CPU (yolo11n, 3 épocas) + run oficial no Colab importado. Decisão fechada em D+1.

Pesos e fontes offline:
```powershell
mkdir weights; foreach ($m in "yolo11n","yolo11s","yolo11m") { python -c "from ultralytics import YOLO; YOLO('$m.pt')"; Move-Item "$m.pt" weights\ }
$env:YOLO_CONFIG_DIR="C:\projetos\VisaoComp\storage\.ultralytics"
python -c "from ultralytics.utils.checks import check_font; check_font('Arial.ttf'); check_font('Arial.Unicode.ttf')"
python -c "from ultralytics import settings; settings.update(sync=False)"
python ..\scripts\baixar_yolo_detect.py            # yolo_detect.py original do Edje + patch do --thresh → app/services/pacote/
```
Banco e seed:
```powershell
Copy-Item ..\.env.example ..\.env   # editar SECRET_KEY, LICENSE_PUBLIC_KEY, WEBHOOK_SECRET, IMPORT_ROOTS
alembic upgrade head
python -m app.seed --demo --dataset C:/projetos/Modelo_Tubos/data --modelo C:/projetos/DETEKTA_PY/modelo_ia/my_model_tubos.pt --fotos-brutas C:/projetos/Fotos_Tubos_2 [--artefatos-geis C:/projetos/DETEKTA_PY/modelo_ia/train3]
python ..\scripts\emitir_licenca.py --gerar-chaves --saida ..\.keys\   # privada fica fora do repo
python ..\scripts\emitir_licenca.py --empresa demo --plano completo --dias 365
uvicorn app.main:app --port 8000
```
`.env.example`:
```
SECRET_KEY=troque-por-64-hex
DATABASE_URL=sqlite+pysqlite:///C:/projetos/VisaoComp/storage/app.db
STORAGE_ROOT=C:/projetos/VisaoComp/storage
YOLO_CONFIG_DIR=C:/projetos/VisaoComp/storage/.ultralytics
LICENSE_PUBLIC_KEY=<base64 da chave pública Ed25519>
WEBHOOK_SECRET=troque
LABEL_STUDIO_URL=http://localhost:8080
IMPORT_ROOTS=C:/projetos/Modelo_Tubos;C:/projetos/Fotos_Tubos_2
BACKUP_DIR=D:/backups/visaocomp
BIND_HOST=127.0.0.1
ACCESS_TOKEN_HOURS=8
```
(`ARDUINO_PORT` saiu: a porta serial é escolhida na UI e fica em `regras_saida.params_json`.)

**Frontend:**
```powershell
cd C:\projetos\VisaoComp\frontend
npm install
npm run gen:api     # python ../scripts/gen_openapi.py && openapi-typescript ../backend/openapi.json -o src/api/openapi.d.ts
npm run dev         # http://localhost:5173 com proxy /api → 8000
```
**Demo:** `run_demo.ps1` = `npm run build` → `uvicorn app.main:app --host $env:BIND_HOST --port 8000` (sem `--reload`) → checa CUDA e VRAM livre → **"Testar captura" obrigatório na câmera do rig** (lista câmeras por nome) → abre `http://localhost:8000`. `reset_demo.ps1` apaga `storage/app.db` e `storage/demo/*/inspecoes`, roda `alembic upgrade head` + seed + copia `docs/runs_oficiais/` para `runs/`. Excluir `storage/` do Defender (Configurações → Exclusões). Ensaio da banca inclui **"treino Rápido com Wi-Fi desligado"** (prova que não há download implícito de pesos/fontes).

---

## 14. Roadmap por fases/sprints

**Premissas re-baselinadas.** 1 dev, dias úteis de ~6 h focadas, TCC em paralelo (≈ 4 dias-dev por semana de calendário). A estimativa v1 (38 dias-dev) foi recontada por entregável e não fechava (F1, F3, F5 e F6 valiam 1,7–2×); o orçamento agora é **60 dias-dev + 5 de folga = 65 dias-dev ≈ 16 semanas de calendário** (semana 1 = 08/09/2026 → fim ≈ 23/12/2026). **Data da banca `B` a fixar na semana 1 (§21.3)** com code freeze em **B − 3 semanas**:

| Semanas de dev disponíveis até o freeze | Decisão (registrada em `docs/decisoes.md`) |
|---|---|
| ≥ 15 (banca a partir de meados de dezembro) | Plano completo (M¹ + M²), S se sobrar |
| 11–14 (banca no início de dezembro) | M¹ + M² parcial: cortar na ordem abaixo até caber |
| ≤ 10 (banca em novembro) | **Só M-núcleo** desde a F0 (≈ 40 dias-dev): editor via Label Studio, sem webcam do navegador, dashboard só por linha, sem playground, sem relatório imprimível (tabela markdown exportada substitui) |

Um segundo dev, se existir, pega desde a F0 o **front das telas de gestão (F6) e o editor (F3)** — contrato = schemas Pydantic + `openapi.d.ts` + seed + mocks de SSE/WS/MJPEG. O caminho crítico foi reordenado para chegar cedo ao que a banca vê: **fundações → coleta mínima → treino → rotulagem → avaliação/v2 → inspeção → gestão → banca**; o editor vem **depois** do treino porque o Label Studio já instalado cobre a rotulagem enquanto isso.

| Fase | Dias-dev | Entregáveis | Critérios de aceite |
|---|---|---|---|
| **F0 — Fundações** (semanas 1–2) | 5 | Dia 0 (rotação da credencial, limpeza de `build/dist`, Python do python.org, driver NVIDIA, ExecutionPolicy). Repo + estrutura + LFS; venv com torch cu126 e **go/no-go registrado**; FastAPI + SQLAlchemy + Alembic (`init`); auth JWT (access 8 h) + RBAC; licença Ed25519 mínima + `emitir_licenca.py`; `seed --demo` mínimo (empresa, usuários, linha, licença); React + Vite + Tailwind + router + layout + login; `run_dev.ps1`; CI com ruff/pytest/gen_openapi/build. **Tarefa de calendário: montar o rig portátil (1 dia)** | Login funciona; `GET /sistema/ambiente` mostra a RTX 3060 e a VRAM livre; licença inválida bloqueia login; `pytest tests/unit` verde no CI; rig fotografando |
| **F1 — Coleta mínima** (semanas 2–3) | 6 | CRUD projeto/classes/sessões; upload com originals/resize/exif/sha256/thumb/ZIP; import de pasta/ZIP com relatório e sessões por gap; galeria; painel de cobertura simples (M²); captura pela webcam (M², com `track.stop()` e "continuar sessão"). **Tarefa de calendário: campanha de captura no rig e no celular** (ver abaixo) | `Modelo_Tubos/data` importado (108 img, 245 caixas, **4 blocos**), 4 fotos brutas "sem rótulo"; sessões rig-A, rig-B, celular-C, celular-D existem como `sessoes_captura` |
| **F2 — Split e treino** (semanas 3–6) | 10 | Datasets materializados (hardlinks + labels copiados; aleatório/por sessão/prévia/recusa/rigor/`data.yaml` validado; `incluir_sem_rotulo`); scheduler em thread + worker (com `escrever()` tolerante, callbacks seguros, throttle, contador de batches, `melhor_epoca` do jsonl, `mem_get_info`, `expandable_segments`, cwd `weights/`) + importação; SSE; tela de treino; cancelar/forçar/otimizar; artefatos; histórico com grupos/seeds em tabela; `comando_equivalente`; `data.zip`; import `my_model.zip` (CSV → `melhor_epoca`); descarregar cache da API antes do treino; cronometrar o preset Rápido (navegador aberto) e testar com Wi-Fi desligado. **Marco: `v1-oficial` (1 seed obrigatória; seeds 1–2 de madrugada)**. **Checkpoint de burndown** ao fim da fase (`docs/burndown.md`: % do M-núcleo pronto; decisão de corte registrada) | Preset Rápido ao vivo < 3 min com progresso por batch; `v1-oficial-s0` concluído com `melhor_epoca > 0` e ficha completa; v0 importado listado; teste Windows de `os.replace` verde; treino offline funciona |
| **F3 — Rotulagem** (semanas 6–7) | 6 | Editor react-konva (escopo mínimo); `labels/*.txt`, `classes.txt`, `notes.json`; pré-anotação unitária com mapeamento por nome; export ZIP; fallback LS de mão única documentado; decisão editor × LS registrada no dia 6. **Tarefa de calendário: rotular as 160–240 fotos da campanha (reserva explícita de 5 h; com pré-anotação pelo v1)** | Fotos da campanha e 4 brutas rotuladas e revisadas; `.txt` idênticos em formato aos do LS; vitest do editor verde |
| **F4 — Avaliação, modelos e v2** (semanas 7–9) | 7 | `evaluate` em subprocesso; tela de avaliação (geral, por classe, matriz PNG, linha de IoU, `conf_sugerida` das classes de defeito, `contaminado`, rigor); latência CPU × GPU; predizer sobre partição + aba "Validação visual"; promover/ativar com `implantacoes`; comparação v0 × v1-sessão × v1a × v2 e **`v1-cross` (generalização entre sessões)**; pacote `my_model.zip` com `yolo_detect.py` original + patch + amostras; playground de imagem com warm-up; export ONNX (S). **Marco: dataset v2 (treino = 26/08 + rig-A + celular-C; val = rig-B; teste congelado = celular-D) → `v2-oficial` 3 seeds (de madrugada, ~1 h de GPU) + uma avaliação única no teste → `docs/runs_oficiais/` + backup externo + sha256 em `metricas_v2.md`**; `v2-loso` se a GPU estiver ociosa | Tabelas comparativas exportadas para `docs/monografia/`; v2 promovido e ativo; imagem anotada em < 1 s após warm-up; pacote roda `yolo_detect.py --source amostras` fora da plataforma; sha256 dos 3 `best.pt` registrados |
| **F5 — Inspeção ao vivo** (semanas 9–12) | 12 | CRUD linhas/câmeras + testar (`testada_em`) + upload de vídeo da fonte `arquivo`; `Grabber` + `CameraWorker` + `PieceTracker` (confirmação por tempo/frames, `conf_max_nc`, `classe_final`, LRU) + `FrameHub` + MJPEG assíncrono (ticket, 3 clientes) + WS; **dia 1: medir FPS/idade do frame/latências e registrar** (decidir `imgsz` 480 ou segundo processo); veredito com `fracao_nc_min`/`indeterminada`; duas latências e HUD p50/p95; eventos com recorte; Capturar/Marcar erro → dataset (M²); sessão (iniciar/pausar/encerrar/resumo); regras de saída lâmpada + webhook HMAC; "Disparar teste"; `bytetrack_linha.yaml` completo + teste; política de GPU por `mem_get_info`. **Fixtures gravadas no rig com o v2** (luminária ligada, cortinas fechadas). S nesta fase se sobrar: serial/Arduino com handshake, FrameSampler automático, quiosque | Fixtures: `simples_10` conta 10 ± 0 (incluindo as peças de baixa confiança), `reentrada_5` ≤ 1 duplicata, `duplas_6` 6 ± 1; sintético a 8 FPS gera um evento por peça; NC acende a lâmpada e chega ao webhook com `latencia_decisao_ms` < 500; FPS registrado em `docs/monografia/latencia.md`; sinal `OK` ao encerrar |
| **F6 — Gestão** (semanas 12–14) | 7 | Dashboard (KPIs por linha, Pareto, série, tempo de resposta vs meta, sinais, modelo ativo, "ocultar demo"; M²: turno por evento, período anterior, custo evitado estimado com seed nulo); histórico sessões/eventos; enviar ao dataset; CSV (`/exportacoes`); relatório de treino imprimível (M²); usuários; painel de tarefas; `DELETE` de treinos/datasets; backup (`scripts/backup.py` + `runs_oficiais`). **Teste de usabilidade com 3 leigos (Guilherme, Laura + 1; 2 se o prazo apertar)** com tarefa fixa e planilha de tempo/erros prontas → `docs/monografia/usabilidade.md`. S: relatório de sessão, auditoria, retenção, PIN | Evento aparece no dashboard em ≤ 5 s; CSV abre no Excel; relatório de treino imprime em PDF com todas as seções (incluindo latência CPU × GPU e "Limitações"); taxa de sucesso do teste de usabilidade registrada |
| **F7 — Estabilização e banca** (semanas 14–16, até o freeze) | 7 | Seed/reset idempotentes; `run_demo.ps1` com checagens; testes (unit + api + slow) verdes; README; vídeo do fluxo completo gravado **no rig** (40 s para os slides + versão longa do plano B); `docs/roteiro_banca.md` com **demo de 6 min e demo estendida**, ensaios cronometrados 2× cada; ensaio com Wi-Fi desligado; Defender; backup externo final; teste do rig na sala da banca no dia anterior, se possível | Demo de 6 min executada sem intervenção fora da UI, 2 vezes seguidas; plano B testado em cada passo |
| **Folga** | 5 | Absorve estouro de F2/F5 (as fases de maior incerteza) | — |
| **Pós-freeze** (B − 3 sem → B) | — | Correções; revisão do `treino.md` (ambiente = GPU local + Colab como reprodutibilidade; classes definidas com a justificativa de modelagem; split por sessão; generalização entre sessões; contagem e latência como métricas); alinhamento com Guilherme/Laura sobre o que entra como "produto"; slides; ensaios | Monografia e slides entregues no prazo da faculdade |

**Tarefas de calendário (não de código):**
- **Rig de demonstração portátil** (semanas 1–2, `docs/rig_demo.md`, 1 dia): base de tábua ~60×40 cm com webcam USB externa presa por braçadeira a ~40 cm da bancada, olhando de cima em ~45°, fundo fosco uniforme (papel-cartão cinza) colado na base, luminária LED fixa lateral presa à base, bandeja/trilho de papelão para a peça deslizar da esquerda para a direita (passa uma vez, não volta), 1280×720@30. Lista de materiais, checklist de montagem em 5 min e lista de transporte (câmera, luminária, fundo, trilho, tubos, tomada/cabos, Arduino se houver) no mesmo documento. Fixtures e vídeo do plano B gravados com a luminária ligada e cortinas fechadas para reduzir a dependência da luz da sala.
- **Campanha de captura** (semanas 2–4, durante F1/F2, **antes** de qualquer treino v2): **≥ 4 sessões novas de 40–60 fotos** cada — **rig-A** (webcam do rig, dia 1), **rig-B** (webcam do rig, outro dia/outra luz), **celular-C** (celular, bancada clara), **celular-D** (celular, outro dia, fundo escuro); tubos bons e defeituosos, oclusões parciais, 2 peças por foto. Pré-requisito: conseguir tubos físicos com e sem defeito (confirmar se ainda existem — §21). Meta: ≥ 270 imagens em 5 sessões distintas → **dataset v2** com treino = 26/08 + rig-A + celular-C, validação = rig-B, teste congelado = celular-D (registrado no `data.yaml` e no painel de rigor). O modelo da banca precisa ter visto o rig: o v1 (só iPhone 4032 px em bancada e luz diferentes) é o cenário clássico de queda por viés de captura do treino.md §4.1/§12.
- **Rotulagem da campanha** (F3, 5 h reservadas) e **runs oficiais** (v1: fim da F2; v2: fim da F4, ~1 h de GPU de madrugada + avaliação única no teste).
- **Code freeze**: B − 3 semanas. **Checkpoint de burndown**: fim da F2 e fim da F4.

**Ordem de corte (do primeiro a sair) quando o prazo apertar:** lint → gravação `.avi` (C) → galeria GT × predição e FP/FN → export ONNX → serial/Arduino → FrameSampler automático → quiosque/PIN → curvas sobrepostas (fica a tabela) → revisão humana de eventos → relatório de sessão → auditoria/retenção → checklist de onboarding → `colab.ipynb` → playground pasta/vídeo → custo evitado estimado e período anterior → playground de imagem → captura pela webcam (fica upload) → painel de cobertura (ficam os alertas no resumo) → editor react-konva (fica o Label Studio) → relatório de treino imprimível (fica a tabela markdown exportada) → dashboard por turno (fica por linha) → teste de usabilidade reduzido a 2 pessoas. **Nunca cortar:** campanha de captura, **v2 com teste congelado**, fixtures de contagem, duas latências, relatório/tabelas de treino para a monografia, lâmpada virtual + webhook, ticket de stream (pequeno e necessário para o `<img>`), licença mínima (½ dia).

---

## 15. Migração do legado

`scripts/importar_legado.py` (chamado pelo `seed --demo`):
1. **Empresa "Demo"** (slug `demo`, fuso `America/Sao_Paulo`), linha "Linha 1" com turnos `[{"nome":"1º","inicio":"06:00","fim":"14:00"},{"nome":"2º","inicio":"14:00","fim":"22:00"}]`, `meta_latencia_ms=300`, **`custo_unitario_nc=null`** (nenhum valor inventado; o apresentador digita ao vivo se quiser mostrar o card e explica de onde viria — E3 §5.2.2); usuários `admin@demo`, `supervisor@demo`, `operador@demo` (senhas definidas no seed, impressas no console, não versionadas); câmera "Webcam rig" (**usb, sem índice fixo** — escolhido em "Testar captura" pelo nome do dispositivo) e "Vídeo demo" (arquivo em `storage/demo/videos/`, loop); licença `.lic` de 365 dias.
2. **Projeto "Tubos"**: classes de `notes.json` (fonte da verdade, validado contra `classes.txt`): `0 Tubo Com Defeito` (`eh_defeito=true`, vermelho), `1 Tubo Normal` (verde). 108 imagens com original em `originals/` e versão de trabalho 1600 px, sha256, `nome_original` sem o prefixo LS, `capturado_em` do sufixo `YYYYMMDD_HHMMSS`; 245 anotações `origem=import`, `status=revisada`; **4 sessões** por gap > 3 min: `B1 17:58 (2)`, `B2 18:29 (2)`, `B3 18:37–18:45 (86)`, `B4 18:50–18:51 (18)` — **1 sessão distinta** por (dia, câmera, local); 4 fotos brutas de `Fotos_Tubos_2` (18:33–18:36) como `sem_rotulo` em sessão `B2b`. Após a campanha, o seed também importa rig-A, rig-B, celular-C e celular-D (export YOLO da própria plataforma guardado em `docs/campanha/`). Painel de cobertura mostra os alertas "sessões na mesma cena" para B1–B4.
3. **Datasets iniciais**: `v1 — por sessão` (treino B1+B2+B3 = 90 img, validação B4 = 18 img, sem teste; `limitacoes_json` registra "blocos da mesma cena/câmera/dia: split por sessão cosmético"), `v1a — aleatório 90/10 seed 0` (reproduz o Colab) e, após a campanha, **`v2 — por sessão`** (treino 26/08 + rig-A + celular-C; val rig-B; teste celular-D, congelado).
4. **Modelo v0**: `my_model_tubos.pt` → `models/v0/best.pt`, `origem=importado`, `names`, `train_args` lidos do checkpoint (yolo11s, 60, 640, 16, 8.3.186), `metricas_json=null`, `melhor_epoca=null` (o checkpoint traz `-1`), `treino` registro `status=importado, origem=colab` sem artefatos. Avaliação de sanidade em v1/val marcada `contaminado=true`.
5. **Projeto "Exemplo: géis (outro domínio)"** (S; omitido com `--sem-geis`): classes do `my_model.pt` (6 géis), sem imagens; treino `importado` com artefatos de `train3/` (`results.csv` → `treino_epocas` e `melhor_epoca`, `args.yaml`, PNGs), modelo v0 dos géis; câmera "Vídeo demo" apontando para `demo1.avi`; badge "demonstração de generalidade" no card e uma frase no roteiro ("mesmo software, outro produto — classes configuráveis"). Serve para a galeria de artefatos e para testar a inspeção sem câmera.
6. **Runs oficiais como resultados reais**: `v1-oficial` (≥ 1 seed, por sessão), `v1a-aleatorio` (1 seed), `v1-cross` (v1 avaliado nas sessões novas), `v2-oficial` (3 seeds) e, se houver, `v2-loso` entram no seed copiados pelo `reset_demo.ps1` de `docs/runs_oficiais/` (best.pt em **Git LFS**; alternativa: release do GitHub com `runs_oficiais.zip` baixado por `setup.ps1`); `backup.py` e uma cópia externa (Drive/`BACKUP_DIR`) logo após cada marco; sha256 de cada `best.pt` em `docs/monografia/metricas_v2.md` (proveniência). Comparação v0 (contaminado, não citável) × v1-sessão × v1a × **v1-cross** × **v2** (teste congelado) documenta vazamento e viés de captura; **v2 é o número final da monografia e o modelo da banca**.
7. **Dados operacionais do `banco.sqlite`**: não migrados (empresas/usuários de teste; item removido do seed). O dashboard nasce com as 3 sessões de inspeção gravadas no rig durante F5 (`origem=demo`, ocultáveis pelo filtro).
8. **Credencial vazada**: já tratada no Dia 0 (§13); o README registra "credencial rotacionada em <data>, binários apagados, plataforma nova só usa `.env`".

---

## 16. Segurança

- **Auth**: argon2 (pwdlib), JWT HS256 access de 8 h (refresh 7 dias rotativo com hash em `refresh_tokens` é S), logout revoga no cliente; PIN de operador com hash e token de 8 h escopo `operador` (S); rate limit `5/min` em login/PIN (M²); bloqueio de usuário/empresa inativos.
- **RBAC + tenant**: `require_roles`, filtro por `empresa_id` em todas as queries — inclusive `jobs` (`empresa_id`, `projeto_id`, `criado_por`) — com teste automatizado que tenta acessar recurso de outra empresa → 404; `modelo_id` em `POST /inspecoes` restrito a admin/supervisor em `modo=teste`.
- **Licença mínima**: JWT EdDSA (Ed25519) verificado com chave pública do `.env`; privada só em `.keys/` do fornecedor (fora do repo); carência offline de 7 dias; **sem lista de revogação** (revogação = `exp` curto + reemissão, documentado); limites de câmeras/projetos são S.
- **Streams e downloads**: ticket HMAC de 60 s (`?t=`) com escopo; WS com token de 5 min; nunca o access token na URL; MJPEG só em `127.0.0.1` por padrão (`BIND_HOST` configurável para a LAN da fábrica, com aviso) e no máximo 3 clientes por inspeção.
- **Uploads e fontes**: extensões permitidas (`jpg jpeg png bmp zip`; `heic` com `pillow-heif`, S), tamanho máximo 50 MB por arquivo / 2 GB por ZIP, ZIP com proteção contra path traversal e zip bomb (limite de entradas e razão de compressão), imagens reabertas pelo Pillow (descarta EXIF), `import` de pasta local restrito a caminhos sob `IMPORT_ROOTS` do `.env`; **`cameras.fonte` do tipo `arquivo` só aceita vídeos em `storage/<empresa>/videos/`** (upload por `POST /cameras/{id}/video`, extensão validada) — nunca caminho arbitrário do host.
- **Webhook**: `X-Signature` HMAC-SHA256 do corpo, `X-Evento-Id`, timeout 3 s, URLs `http(s)` apenas; segredo em `.env`, nunca em `params_json`.
- **Serial (S)**: porta e baud em `params_json` (não sensível), escolhidos na UI; estado seguro ao encerrar/falhar.
- **Rede da fábrica**: on-premise; câmeras RTSP em VLAN separada (documentado); sem portas abertas para a internet; TLS via proxy reverso (Caddy) documentado como opção pós-MVP.
- **Segredos**: só `.env` (gitignored) + `.env.example`; `SECRET_KEY` ≥ 32 bytes; CI falha se `detect-secrets` encontrar chave.
- **Auditoria** (S) das ações sensíveis; **backup** por `scripts/backup.py` (SQLite online backup + `robocopy` de `storage/` e `docs/runs_oficiais/`), agendamento no Task Scheduler (S) apontando para `C:\Python311`/`.venv` explícitos; restauração testada em F7.
- **Privacidade**: por padrão só recortes de NC são guardados; frames completos opcionais; retenção configurável (job S); exportações CSV pseudonimizam o operador (`operador_id`) quando `config_json.pseudonimizar_export=true`.

---

## 17. Testes e qualidade

- **Unitários (sem GPU, CI com torch CPU)**: `test_split.py` (aleatório determinístico por seed; por sessão garante classe na validação; recusa com 1 sessão distinta; hash estável; `incluir_sem_rotulo=false` exclui `sem_rotulo` e mantém `sem_objetos`; materialização com hardlink e fallback de cópia), `test_yolo_parser.py` (txt válidos/inválidos, conversão px↔normalizado com 6 casas, round-trip), `test_piece_tracker.py` (§11: confirmação por tempo × frames, expiração, indeterminada, fração NC 0,39 vs 0,41, `conf_max_nc` × `conf_max_geral`, multi-classe de defeito, LRU de ids fechados, 8 FPS), `test_bytetrack_yaml.py` (carrega o YAML com `check_yaml` e instancia `BYTETracker`), `test_mapeamento_classes.py` (por nome, case-insensitive, classes desconhecidas ignoradas), `test_regras.py` (condições sobre `classe_final`/`conf_max_nc`, cooldown, atraso, pulso, estado seguro, `linha_id`), `test_licenca.py` (assinatura válida/forjada/expirada/carência — sem revogação), `test_ticket.py`, `test_turno.py` (turno cruzando meia-noite; turno por evento numa sessão que cruza a troca), `test_rigor.py` (textos de limitação, "sessões na mesma cena").
- **API (TestClient + SQLite em memória)**: auth/rate limit; isolamento por empresa (inclusive `jobs`); projetos/classes (remap ao remover); upload/import com o `mini_dataset` de 12 imagens; datasets/`data.yaml` validado com `check_det_dataset`; `POST /treinos` recusa hash divergente e VRAM insuficiente (mock de `mem_get_info`); scheduler com worker simulado (escreve `progress.json`/`epochs.jsonl` com linha `final_eval`/`done.json` falsos → verifica importação, estados e `melhor_epoca > 0`); **teste Windows-only de `os.replace` com leitor aberto** (`pytest.mark.skipif(os.name != "nt")`); watchdog com PID reutilizado (`create_time` diferente); `test_rotas_estaticas.py` (`/treinos/comparacao`, `/exportacoes/*.csv` não caem em 422); `test_inspecoes.py` (operador não escolhe `modelo_id`; `conf_tracker ≤ conf_operacao`).
- **Lentos (com modelo, rodados localmente antes do freeze; `slow`)**: `test_contagem_fixtures.py` (3 vídeos do rig × modelo v2 → tolerâncias de §11), `test_camera_worker_arquivo.py` (yolo11n em CPU sobre `simples_10.mp4` → eventos + `EventWriter`).
- **Front (vitest)**: conversão px↔normalizado do editor; mapeamento de classes no `CapturarModal`/pré-anotação; `track.stop()` chamado no unmount.
- **Smoke e2e manual** do roteiro da banca (checklist em `docs/roteiro_banca.md`: demo de 6 min e estendida, Wi-Fi desligado, câmera testada), ensaiado 2× cronometrado.
- **Teste de usabilidade** (F6): 3 pessoas leigas (Guilherme, Laura + 1), tarefa fixa, tempo, erros, sucesso sem ajuda (< 15 min); resultados em `docs/monografia/usabilidade.md`.
- **Qualidade de código**: ruff (lint + format), tipos Pydantic, `openapi.d.ts` gerado por `scripts/gen_openapi.py` (falha de build se a API mudar), CI GitHub Actions com `requirements-ci.txt` (`ruff`, `pytest tests/unit tests/api`, `python scripts/gen_openapi.py`, `npm run gen:api`, `npm run build`, `npx vitest run`).

---

## 18. Deploy/empacotamento

- **MVP/banca (local com GPU)**: `run_demo.ps1` → build do front servido pelo uvicorn em `http://localhost:8000` (mesma origem, sem CORS), sem `--reload`. Opcional: serviço Windows com NSSM (`nssm install VisaoCompAPI "C:\projetos\VisaoComp\backend\.venv\Scripts\python.exe" "-m uvicorn app.main:app --host %BIND_HOST% --port 8000"`, com `BIND_HOST` lido do `.env`; exige a venv do python.org, não a da Store) para o mini-PC da fábrica. PyInstaller descartado (3–5 GB, frágil — lição do DETEKTA).
- **LAN da fábrica**: `BIND_HOST=0.0.0.0`, Caddy com TLS interno (`mkcert`) se a UI for acessada de outro PC (também habilita `getUserMedia` fora de `localhost`).
- **Nuvem (Railway/Netlify)**: fora do MVP. Arquitetura futura: Netlify serve a UI de gestão; Railway roda a API de gestão/licenças com Postgres (o modelo de dados já usa tipos portáveis e `JSON`); treino e inferência permanecem no nó local (Railway não tem GPU), sincronizando eventos por HTTPS de saída; Cloudflare Tunnel para ver o vídeo remotamente. `docker-compose.yml` (api + postgres + caddy) pode acompanhar o repositório para Linux sem ser usado no Windows.
- **Backup**: `backup.ps1` → `python scripts/backup.py` (`sqlite3.connect(src).backup(sqlite3.connect(dst))` + `robocopy storage\ BACKUP_DIR\storage` sem `/MIR` + `robocopy docs\runs_oficiais\ BACKUP_DIR\runs_oficiais`), diário (manual no MVP; Task Scheduler S); restauração = copiar de volta e `alembic upgrade head`.

---

## 19. Riscos e mitigação

| Risco | Impacto | Mitigação |
|---|---|---|
| Escopo M não cabe no prazo real (estimativa v1 era 1,7× otimista) | Chegar ao freeze com inspeção/gestão pela metade | Re-baseline em 65 dias-dev; dois níveis M¹/M²; tabela de decisão por semanas disponíveis na semana 1; checkpoints de burndown ao fim de F2 e F4; ordem de corte; caminho crítico com treino e inspeção antes do editor |
| Modelo da banca treinado só com fotos de iPhone (bancada e luz diferentes do rig) | Detecção fraca ao vivo, fixtures falham | Rig montado nas semanas 1–2; campanha com ≥ 4 sessões (2 no rig); **v2** (inclui rig-A) é o modelo da banca e das fixtures; v1 só aparece na figura de generalização |
| `os.replace` do `progress.json` falha no Windows com leitor aberto (`WinError 5`) e aborta o treino | "treino falhou" aleatório, inclusive na banca | `escrever()` com retry e exceção engolida; todos os callbacks em `try/except`; throttle de 0,5 s; leitor com `read_bytes()` + retry; teste Windows-only |
| VRAM de 6 GB compartilhada (desktop 0,9 GB + API + inspeção + treino) | OOM no treino ou na API | `mem_get_info()` antes de treinar/inspecionar/sugerir; presets com VRAM mínima; Preciso = yolo11m b4; sem batch fracionário; cache de 1 modelo descarregado antes do treino; `expandable_segments`; VRAM livre no card Ambiente |
| torch cu126 não reconhece a GPU | Treino inviável | Driver atualizado no Dia 0; go/no-go em D+1 como verificação; fallback cu124 testado no mesmo dia; decisão no README |
| Treino ao vivo demora/falha na banca | Passo do roteiro quebra | Preset Rápido cronometrado em F2 (`plots=False`, `cache=ram`, `close_mosaic=2`, yolo11n 8 ép.) e disparado no primeiro slide; run oficial pré-executado como conteúdo principal; inspeção só depois do Rápido; CPU 3 épocas como último recurso |
| Dataset de tubos é 1 sessão real; blocos por gap são cosméticos | mAP contaminado na monografia | Campanha de captura agendada (semanas 2–4); v2 com validação/teste em sessões novas é o número final; v1 reportado com a limitação explícita; figura de generalização entre sessões |
| Validação pequena → variância alta | Comparações inconclusivas | 3 seeds do v2 (média ± desvio, de madrugada); n ao lado de cada métrica; `v2-loso` se houver GPU ociosa |
| v0 × v1 contaminado por construção | Número inflado citado | `contaminado=true` visível; v0 nunca citado como resultado |
| `conf` alto no `track()` quebra o ByteTrack | Contagem pior que o DETEKTA | `conf_tracker=0,10` = `track_low_thresh`; `new_track_thresh 0,25`; decisão por `conf_operacao`/`fracao_nc`; invariante `conf_tracker ≤ conf_operacao`; fixtures com peças de baixa confiança |
| YAML do tracker incompleto derruba o worker no primeiro frame | Inspeção não sobe | Cópia integral do `bytetrack.yaml` + teste unitário que instancia o `BYTETracker` |
| FPS dentro do uvicorn abaixo do esperado (GIL) | Latência/FPS aquém do prometido | Medir no dia 1 da F5; grabber com último frame; `imgsz` 480 ou segundo processo; números da monografia só depois de medidos |
| Peça segurada na mão sai e volta → 2 tracks | Dupla contagem na banca | Rig com trilho (passa uma vez), `track_buffer` por FPS, LRU de ids fechados, fixture `reentrada_5`, limitação documentada |
| Câmera USB no Windows (MSMF lento, ocupada pelo Chrome após a captura, índice muda) | Inspeção não sobe | `CAP_DSHOW` + `MJPG` + enumeração por nome; `track.stop()` no modal; fechar Teams/Zoom/LS; "Testar captura" obrigatório no `run_demo.ps1`; fonte `arquivo` com vídeo do rig como plano B |
| `database is locked` | Erros na demo | API único escritor; workers só escrevem arquivos; `EventWriter` em lote; WAL + `busy_timeout=5000`; scheduler em thread |
| `--reload` mata subprocessos / PID reutilizado | Treino "falhou" ou "executando" eterno | `run_demo.ps1` sem reload; `CREATE_NEW_PROCESS_GROUP`; watchdog por `Popen.poll()` + `create_time`; órfãos visíveis no card Ambiente |
| Editor react-konva estoura 6 dias | Atrasa F4 | Escopo mínimo fechado; fallback Label Studio (instalado) de mão única já é M¹; editor vem depois do treino no caminho crítico |
| Python da Microsoft Store | Venv frágil, serviço/Task Scheduler não roda | Python do python.org em `C:\Python311` no Dia 0; caminho absoluto nos scripts |
| Tubos físicos com defeito não existem mais | Sem campanha nem rig | Confirmar na semana 1 (§21); alternativa: novo objeto capturado com a própria plataforma (classes configuráveis) e decisão registrada no treino.md |
| Arduino não chega / porta muda | Sem sinal físico | Serial é S; lâmpada virtual + webhook cumprem o requisito de sinal da E2; porta configurável na UI; handshake após reset por DTR |
| Perder o disco antes da banca | Perder o resultado da monografia | `docs/runs_oficiais/` em LFS + `backup.py` + cópia externa após cada marco; sha256 dos pesos registrados |
| Antivírus em `storage/` | IO lento | Exclusão no Defender; hardlinks em vez de cópias de imagens; `*.cache` excluído |
| Demo de 15 min com 11 passos ao vivo | Cada passo é um ponto de falha | Demo de 6 min como padrão; coleta/rotulagem em vídeo de 40 s; demo estendida só se pedirem; plano B por passo |
| Escopo cresce | Estouro de prazo | §22 fixa o que não entra; ordem de corte; code freeze B − 3 semanas; cada PR referencia o passo do roteiro |
| Prazo real desconhecido | Cronograma retórico | Fixar a data e escolher o nível (M¹/M²) na semana 1 (§21) |
| Demo falha por qualquer motivo | Nota | Vídeo do fluxo completo gravado no rig + seed com sessões/eventos do rig |

---

## 20. Alinhamento com a metodologia do TCC (treino.md)

Evidências que a plataforma gera para a monografia (salvas em `docs/monografia/`):

| Seção do treino.md | Evidência gerada | Onde |
|---|---|---|
| §1 Definição do problema | Decisão de modelagem das classes (defeito como atributo da peça × defeito como objeto localizado) registrada; experimento opcional comparando as duas no mesmo split | `docs/decisoes.md`, treino.md §1 |
| §3 Ambiente | Card "Ambiente" (GPU, VRAM, versões) + `comando_equivalente` + `data.zip` como caminho de reprodutibilidade — **o texto precisa ser reescrito**: treino local na RTX 3060 dentro da plataforma; Colab como fallback/reprodutibilidade | `GET /sistema/ambiente`, ficha do experimento |
| §4.1 Coleta | Tabela de sessões (data, câmera, local, iluminação, n imagens) e painel de cobertura; campanha de captura documentada (5 sessões distintas) | `docs/campanha_captura.md`, resumo do projeto |
| §4.2 Anotação | Estatísticas de caixas por classe, tempo médio por imagem, pré-anotação com mapeamento por nome; export YOLO idêntico ao LS | painel de cobertura, `export.zip` |
| §5 Split | Prévia sessão → partição, `limitacoes_json`, **figura "generalização entre sessões"** (v1 avaliado na própria sessão × nas sessões novas) como evidência de vazamento/viés de captura; v1-sessão × v1a como nota de rodapé | tela Datasets, relatório de treino, `generalizacao_sessoes.md` |
| §6 data.yaml | `data.yaml` gerado e validado (`check_det_dataset`) sobre a versão materializada (imutável) | detalhe do dataset |
| §7–8 Transfer learning e hiperparâmetros | `args.yaml`, augmentation registrada (`train_batch*.jpg`), presets (incl. `close_mosaic`), `comando_equivalente` | ficha do experimento |
| §9 Métricas | Curvas por época (losses, P, R, mAP50, mAP50-95), matriz de confusão, curvas PR/F1, `melhor_epoca` (do jsonl), média ± desvio de 3 seeds do v2, n de validação e de teste; linha de IoU (NMS 0,7 / métrica 0,5 e 0,5:0,95) | tela de treino/avaliação, `metricas_v2.md`, `comparacao.csv` |
| §9.2 Limiar como decisão de aplicação | `conf_sugerida` (argmax F1 das classes de defeito) vs `conf_operacao` escolhida; limiar do tracker × limiar de decisão explicados na tela | tela de avaliação e de inspeção |
| §10 Análise de erros | Predição sobre a partição (galeria) + aba "Validação visual" (`val_batch*_labels/pred.jpg`) como versão mínima; "Capturar/Marcar erro" fechando o ciclo "coletar dados dirigidos ao modo de falha"; FP/FN por IoU (S) | avaliação, histórico |
| §11 Implantação | FPS, idade do frame e **tempo de resposta** p50/p95 medidos no hardware alvo (definição explícita do que a medida inclui); tabela de latência CPU × GPU; pacote `my_model.zip` rodando fora da plataforma; métrica de contagem (fixtures) | HUD, dashboard, `latencia.md`, `contagem.md` |
| §12 Limitações | Painel de rigor gerado automaticamente (n pequeno, 1 sessão real no v1, teste único do v2, contaminação do v0, desbalanceamento, re-entrada de peças, latência pós-captura) | `limitacoes.md`, relatório de treino |
| Trabalhos futuros | k-fold (o `v2-loso` já é um leave-one-session-out), teste independente em campo, quantização — lista do §22 | — |

### 20.1 Quadro de resultados esperados (metas e n)

| Resultado | Meta | n / condição | Fonte |
|---|---|---|---|
| mAP50 / mAP50-95 do v2 no **teste congelado** (celular-D) | mAP50 ≥ 0,80; mAP50-95 reportado com média ± desvio de 3 seeds | ~50 imagens / ~110 instâncias (a preencher) | `metricas_v2.md` |
| Generalização entre sessões (v1) | Queda mensurável de (a) split aleatório da própria sessão para (b) sessões novas — evidência de viés de captura | 4 sessões novas | `generalizacao_sessoes.md` |
| Contagem por peça nas 3 fixtures | `simples_10` 10 ± 0; `reentrada_5` ≤ 1 duplicata; `duplas_6` 6 ± 1; precisão/recall de peças ≥ 0,9 | 21 peças gravadas no rig | `contagem.md` |
| Tempo de resposta (`latencia_decisao_ms`) | p50 < 300 ms (meta da linha), p95 < 500 ms na GPU; CPU reportada | ≥ 100 eventos no rig | `latencia.md` |
| FPS da inspeção dentro do uvicorn | ≥ 15 FPS a 640 na GPU (ou ≥ 15 a 480) | medido no dia 1 da F5 | `latencia.md` |
| Latência por imagem CPU × GPU (`model.val`) | tabela ms/img | 30 imagens | tela de avaliação |
| Duração do preset Rápido | < 3 min com progresso ao vivo | ~250 imagens, yolo11n, 8 épocas | README |
| Teste de usabilidade | 3/3 concluem a tarefa em < 15 min sem ajuda | 3 leigos | `usabilidade.md` |

**Contribuição (parágrafo para a introdução/conclusão).** Além de reproduzir o fluxo do vídeo num produto, a plataforma **fecha o ciclo do treino.md §10 dentro do próprio sistema**: erro observado em linha → "Marcar erro/Capturar" (ou `FrameSampler`) → rotular → nova versão de dataset (imutável, por sessão) → re-treinar → avaliar com rigor explícito → re-implantar com proveniência (`implantacoes`) — que é exatamente o que a E2 §3.1 chama de plataforma de gestão low-code/no-code para um cliente autônomo. As contribuições metodológicas são a materialização imutável do split por sessão, a figura de generalização entre sessões e a medição de contagem e tempo de resposta por peça (não por frame) no hardware alvo.

Figuras/tabelas previstas: arquitetura (mermaid), ER, sequência da peça, tabela de sessões, prévia do split, curvas de treino (3 seeds do v2), matriz de confusão v2, tabela comparativa v0 × v1-sessão × v1a × v1-cross × v2, tabela de latência/FPS (GPU e CPU), tabela de contagem nas fixtures, resultado do teste de usabilidade, capturas das telas, quadro de resultados (§20.1).

---

## 21. Decisões pendentes / perguntas ao usuário

1. **Classes definitivas do TCC**: manter "Tubo Com Defeito / Tubo Normal" (dataset fraco, mas existe) ou escolher um objeto novo capturado inteiramente com a plataforma? Recomendação: **tubos**, desde que existam peças físicas para a campanha; senão, objeto novo (o software não muda; o seed muda). Decidir antes da F1 e preencher "[DESCREVER AQUI AS CLASSES]" no treino.md, com a justificativa da modelagem (atributo da peça × defeito localizado — §6.1).
2. **Ainda existem tubos físicos com e sem defeito (Amanco)?** Quantos? Define a campanha (≥ 4 sessões) e o rig.
3. **Data da banca** (dia/mês) e prazo de entrega da monografia → fixa o code freeze (B − 3 semanas) e **o nível de escopo pela tabela de §14** (≥ 15 semanas: completo; 11–14: M¹ + parte de M²; ≤ 10: só M-núcleo). Hoje é 05/09/2026; bancas de 2º semestre costumam cair em novembro/início de dezembro — cenário mais provável é o intermediário.
4. **Câmera da linha/demo**: webcam USB externa (recomendada, para o rig portátil) ou celular? Há orçamento para Arduino + LED (~R$ 60)? (serial é S; a demo funciona sem ele).
5. **Cliente piloto**: existe alguma PME/contato para gravar um vídeo real ou fornecer peças? Muda a seção "validação em ambiente real".
6. **Segundo desenvolvedor**: haverá? Define a divisão backend × front (telas de gestão e editor) a partir da F0.
7. **Nome do produto/plataforma** (DETEKTA continua?) para telas, README e monografia.
8. **Autores do plano de negócios (Guilherme/Laura)**: o que eles esperam ver como "produto" na monografia de engenharia? Alinhar antes da F6 (dashboard/licença) e **convidá-los para o teste de usabilidade** (F6).
9. **Confirmação da rotação da credencial do Supabase** (Dia 0) — quem tem acesso ao painel?
10. **Idioma do código**: identificadores em pt-BR (como neste plano) ou inglês? Recomendação: domínio em pt-BR, infraestrutura em inglês.
11. **Sala da banca**: é possível testar o rig na sala no dia anterior (tomada, luz ambiente, mesa)?

---

## 22. Fora de escopo e trabalhos futuros

**Fora do MVP:** Postgres, Redis/Celery, Docker, deploy em nuvem (Railway/Netlify), Cloudflare Tunnel, TLS, NSSM (documentado, não configurado), PyInstaller; console do fornecedor, criação de empresas pela UI ("Gerenciar Empresas" do DETEKTA), impersonação, validação online e revogação de licença, inventário de módulos de hardware; MQTT, Modbus TCP, OPC UA, GPIO; múltiplas câmeras simultâneas, agente edge (Pi/Jetson), TensorRT/TFLite/NCNN, WebRTC, webcam do navegador como fonte de inferência, linha/zona de contagem (`ObjectCounter`), buffer offline de eventos; Label Studio embutido/SDK (o fallback é de mão única, via export/import), extração de frames de vídeo, deduplicação por similaridade, anonimização de pessoas, k-fold automático (o `v2-loso` é manual, por `grupo_experimento`); drift, alertas por e-mail, cronograma de produção (o "Cronograma" do DETEKTA), PDF no servidor, Excel, API pública para ERP/MES; LGPD formal além da retenção mínima; migração dos dados operacionais do DETEKTA; i18n, PWA, app mobile.

**Trabalhos futuros (para a monografia):** piloto com cliente real (E3 §5.3.3) validando iluminação, vibração e velocidade de linha; k-fold por sessão sistemático e teste independente em campo; medição ponta a ponta da latência (LED filmado) e quantização/benchmark de formatos (ONNX/OpenVINO/NCNN/TensorRT) no hardware alvo; modelagem alternativa "tubo + defeito localizado" e `imgsz=1280` com os originais guardados; extração de `app/inference/` para o processo `visao-station` com buffer offline e hot-reload de modelo; canais industriais (Modbus/OPC UA) e estado seguro certificado; monitoramento de drift a partir da taxa de rejeição na revisão humana; console multiempresa do fornecedor com licenças online e revogação; teste de usabilidade ampliado com operadores reais.
