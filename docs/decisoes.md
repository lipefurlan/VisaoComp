# Decisoes de arquitetura e escopo (ADRs)

Registro curto de cada decisao que muda o rumo do projeto. Referencia sempre a secao
correspondente do `PLANO.md`.

---

## ADR-001 - Escopo: apenas M-nucleo, desde a F0
**Data:** 05/09/2026 · **Status:** aceita · **Plano:** §3.3, §14

**Contexto.** A entrega da monografia esta prevista para o fim de outubro/2026 e a banca
para novembro. O orcamento do §14 (65 dias-dev) supoe 1 dev humano a ~6 h/dia; o tempo de
atencao disponivel do Felipe e de aproximadamente 3 semanas, porque a prioridade dele no
periodo e outro projeto (Cerchia). O tempo irredutivelmente humano deste TCC (Dia 0, rig,
campanha de captura, rotulagem, ensaios) soma ~5 dias e nao pode ser delegado.

**Decisao.** Adotar a faixa "<= 10 semanas" da tabela do §14: **somente M-nucleo**
(~40 dias-dev de escopo), desde a F0. Fica de fora, sem renegociacao:
- editor react-konva (a rotulagem usa o Label Studio 1.20 ja instalado, fallback de mao unica);
- captura de fotos pela webcam do navegador (fica o upload/import);
- dashboard por turno (fica por linha);
- playground de imagem;
- relatorio de treino imprimivel (fica a tabela markdown exportada);
- painel de cobertura (ficam os alertas no resumo).

**Nao cortado** (§14, "nunca cortar"): campanha de captura, v2 com teste congelado,
fixtures de contagem, as duas latencias, tabelas de treino para a monografia, lampada
virtual + webhook, ticket de stream, licenca minima.

**Consequencia.** Qualquer pedido de item S ou M-banca durante a execucao vira nova ADR.

---

## ADR-002 - Ordem de execucao: fatia vertical fina antes do polimento
**Data:** 05/09/2026 · **Status:** aceita · **Plano:** §14

**Contexto.** A F5 (inspecao ao vivo) vale 12 dos ~40 dias-dev do M-nucleo, e o item de
maior incerteza tecnica (§19) e e o centro da demo da banca. Na ordem original F0->F7 ela
so fica pronta na semana 12; um estouro ali deixaria a demo sem centro.

**Decisao.** Construir primeiro uma **fatia vertical fina** ponta a ponta, usando o dataset
legado ja existente e uma fonte de video do tipo `arquivo` (sem depender do rig):
importar `Modelo_Tubos/data` -> treinar -> avaliar -> inspecionar sobre video ->
evento com evidencia -> lampada virtual + webhook -> dashboard por linha.
So depois vem rig, campanha, v2, fixtures e polimento, melhorando algo que ja funciona.

**Consequencia.** Isso reordena as fases, nao muda a arquitetura do §5/§10/§11. Os criterios
de aceite de cada fase do §14 continuam valendo; mudam de ordem, nao de conteudo.

---

## ADR-003 - Versoes pinadas para o TCC
**Data:** 05/09/2026 · **Status:** aceita · **Plano:** §5.3

`ultralytics==8.3.168` (validado com `my_model_tubos.pt`), `torch==2.7.1+cu126` /
`torchvision==0.22.1+cu126`. Fallback `2.6.0+cu124` / `0.21.0+cu124` somente se o driver
NVIDIA nao puder ser atualizado para >= 560 (go/no-go em D+1, registrado abaixo).
Reprodutibilidade da monografia depende desses pinos: nao subir sem nova ADR.

---

## ADR-004 - Idioma dos identificadores
**Data:** 05/09/2026 · **Status:** aceita · **Plano:** §21.10

Dominio em pt-BR (`projetos`, `sessoes_captura`, `eventos`, `regras_saida`), infraestrutura
em ingles (`repository`, `scheduler`, `worker`, `client`). UI e documentacao em pt-BR.

---

## ADR-005 - Design: a familia visual da Cerchia, recolorida para azul
**Data:** 05/09/2026 · **Status:** aceita · **Plano:** §9

**Contexto.** O Felipe ja mantem um design system proprio no `ds-bundle` do projeto
WHATS-IA (marca Cerchia): `tokens/cores.css`, `tokens/paleta-pessoas.css` e as guidelines
de cor e marca. Ele pediu que o VisaoComp use a mesma paleta e o mesmo padrao, em branco e
azul. O DS e deliberadamente so a familia - cor e marca sao fixas; tipografia, espacamento,
densidade, raio e sombra ficam livres.

**Decisao.** Adotar o DS integralmente, com os mesmos NOMES de token (`--canvas`, `--tinta`,
`--filete`, `--acento`, `--alerta`, `--falta`, `--dinheiro`), em `frontend/src/estilo/tokens.css`.
A regra que governa tudo vem junto, sem mudanca: **cor e semantica, nunca decoracao**, com
excecoes nomeadas. Nenhum hex literal em componente: toda cor sai de token.

Mudancas em relacao a Cerchia, todas registradas no cabecalho do proprio `tokens.css`:

1. **Acento azul `#2874aa`** no lugar do laranja `#d4622a`. Neutros quentes intactos.
2. **Tons derivados mantem a proporcao medida no laranja** (`-leve` = 8% de tinta,
   `-borda` = 28%), para o acento novo ter o mesmo peso visual nos fundos e bordas.
3. **O degrau de luminancia entre acento e alerta encolheu, de proposito.** Na Cerchia o
   alerta precisa ser 2,47x mais escuro que o acento porque laranja e vermelho sao hues
   vizinhos. Azul e vermelho sao opostos: a hue faz a separacao. Medido, a troca melhora
   dois numeros do original:

   | | Cerchia | VisaoComp |
   |---|---|---|
   | texto branco sobre o acento (botao principal) | 3,76:1 (abaixo de AA) | **5,04:1** (AA) |
   | acento x alerta apos simular deuteranopia | 1,75:1 | **2,09:1** |

   O alerta continua mais escuro que o acento, entao a NC segue pesando mais que a marca.
4. **A paleta de pessoas nao foi trazida.** Na Cerchia ela da ritmo a uma lista de
   profissionais; aqui essa lista nao existe, e token de cor sem uso convida a decoracao.

**Conforme x nao conforme.** Decidido com o Felipe: **conforme nao tem cor**. Na tabela de
eventos, no dashboard e no HUD, a peca aprovada e o silencio da tela; so a NC acende, em
`--alerta`; a indeterminada fica em `--tinta-tenue`. Isso serve a varredura de tres segundos
do operador e respeita a proibicao "verde e dinheiro, e so".

**Segunda excecao nomeada: a lampada virtual.** Os tokens `--lampada-ok` (verde de
sinaleiro), `--lampada-nc` e `--lampada-apagada` existem e podem aparecer **apenas** no
componente `Lampada`. Ela ganha o direito por nao ser um widget: e a replica de um andon de
linha, objeto que o operador ja le no chao de fabrica sem pensar. Fora dela, verde volta a
ser dinheiro. `--dinheiro` fica definido e sem uso enquanto o "custo evitado estimado" (M2)
estiver cortado pela ADR-001.

**Marca.** O VisaoComp nao carrega a logo da Cerchia: usa wordmark textual ate o nome do
produto ser fechado (pendencia §21.7).

**Terceiro caso, descoberto na F1: a cor das classes.** `classes.cor` guarda um hex escolhido
pelo usuario (paleta Tableau 10 como padrao) e aparece como hex literal na UI - no chip da
classe e, na F3, nas caixas do editor. Isso NAO viola a regra: e o mesmo direito da paleta de
pessoas da Cerchia. A cor da classe e **dado**, nao decisao de desenho; e deterministica por
classe; e existe para que o chip na galeria, a caixa no editor e a legenda da matriz de
confusao concordem. Se divergissem, o usuario veria a caixa azul na imagem e "Tubo Com
Defeito" em outra cor na legenda, e nao ligaria uma coisa a outra.

---

## ADR-006 - Editor de caixas, playground e guia de captura reinstaurados
**Data:** 05/09/2026 · **Status:** aceita · **Plano:** §6.2, §6.3, §9 · **Revisa:** ADR-001

**Contexto.** A ADR-001 cortou o editor react-konva e o playground para caber no prazo. Com
a plataforma rodando, apareceram duas coisas que aquela decisao nao previa:

1. As fases F2, F3 e F4 tinham API completa e NENHUMA tela. O motor existia e o painel nao,
   entao na pratica so dava para usar a plataforma por script - foi assim que o primeiro
   modelo foi treinado, o que ja devia ter servido de aviso.
2. **A captura vai ser feita por outras pessoas**, nao pelo Felipe. Quem vai fotografar nao
   sabe o que e uma "sessao de captura" nem por que a luz precisa mudar entre elas. Sem essa
   orientacao dentro do produto, a campanha volta com 200 fotos da mesma cena - e o split
   por sessao recusa, exatamente como recusa hoje.

**Decisao.**

1. **Telas de F2-F4**: Datasets (previa do split antes de gravar), Treinos (presets com
   VRAM real, progresso, metricas por epoca, comando equivalente) e Modelos (promover,
   ativar, avaliar, com o selo de contaminado em destaque).
2. **Editor de caixas** (`features/rotular/`): desenhar por arraste, mover e redimensionar,
   `1..9` para classe, `Delete`, `←/→` com auto-salvamento, `N` para "sem objetos",
   `Ctrl+S`.
3. **Playground**: testar uma imagem solta contra o modelo ativo, sem criar dataset.
4. **Guia de captura dentro do produto**: quantas fotos, quantas sessoes, o que variar entre
   elas, o que evitar - com o estado real do projeto ao lado de cada meta.

**Por que a reversao se justifica.** O §3.2 lista "configurar sem codigo" como requisito do
plano de negocios e a persona central (§1) e o administrador de uma PME sem especialista em
IA. Mandar essa persona rotular numa segunda ferramenta enfraquece a tese que a monografia
defende. O calculo da ADR-001 estava correto para 6 dias-dev de um humano; o custo real aqui
foi de horas.

O guia de captura tem uma justificativa mais forte ainda: ele nao e ajuda, e controle de
qualidade do dado. O risco numero 2 do §19 e "modelo treinado so com fotos de uma cena"; o
guia e o unico ponto do sistema onde da para agir sobre isso ANTES de a foto ser tirada.

**O que a ADR-001 mantem cortado:** captura pela webcam do navegador, dashboard por turno,
relatorio de treino imprimivel e painel de cobertura (o guia de captura cobre parte do que
o painel faria).

---

## ADR-007 - Fase 8: modo demonstracao no celular, via tunel HTTPS
**Data:** 05/09/2026 · **Status:** aceita, a construir depois da F7 · **Plano:** §18, §22

**Contexto.** O Felipe pediu uma tela onde os professores apontem o celular para uma peca
e vejam a deteccao, na propria banca. O §22 lista "webcam do navegador como fonte de
inferencia" como fora do MVP, mas por outro motivo: la o descarte era sobre usa-la como
fonte de PRODUCAO, com WebRTC e streaming continuo. Para uma demonstracao de alguns
segundos, enviar um frame por vez por HTTP a 2-5 FPS resolve, e reaproveita o endpoint do
playground que ja existe.

**A restricao que decide o desenho.** `getUserMedia` so funciona em `localhost` ou HTTPS.
Um celular na mesma rede abrindo `http://192.168.x.x:8000` NAO recebe acesso a camera - e
regra do navegador, nao configuracao. Isso elimina o caminho obvio (BIND_HOST=0.0.0.0 na
LAN) e deixa tres opcoes:

| Opcao | Veredito |
|---|---|
| mkcert + Caddy com TLS local | exige instalar um certificado no celular DE CADA professor; impraticavel numa banca |
| Deploy da plataforma na nuvem | sem GPU no Railway; o modelo nao roda la |
| **Cloudflare Tunnel** | **escolhida** - URL HTTPS publica num comando, inferencia continua na RTX 3060 local |

**Decisao.** F8 = tela `/celular` (captura por `getUserMedia`, envio de frame JPEG a ~3 FPS
para o endpoint de predicao, caixas desenhadas sobre o video) + `cloudflared` documentado
no roteiro da banca.

**F8 e BONUS, nunca o caminho principal.** Depende de internet na sala, e o §14 manda
ensaiar com o Wi-Fi desligado exatamente porque a rede da faculdade e imprevisivel. Se a
rede cair, a inspecao no rig continua funcionando e a demonstracao segue. O roteiro precisa
deixar isso explicito para ninguem apostar a apresentacao numa URL temporaria.

**Consequencia de seguranca.** Um tunel expoe a plataforma inteira na internet enquanto
estiver aberto. Antes de abrir: licenca valida, senhas do seed trocadas, e o tunel fechado
assim que a banca terminar. Registrar no `roteiro_banca.md` como passo obrigatorio.

---

## ADR-008 - Convite curto para a tela do celular, em vez de login
**Data:** 05/09/2026 · **Status:** aceita, implementada · **Plano:** §16, §18 · **Sucede:** ADR-007

**Contexto.** A ADR-007 fechou a F8 mas deixou uma consequencia escrita e nao resolvida:
"um tunel expoe a plataforma inteira na internet enquanto estiver aberto". Ao revisar a
tela `/celular` para publica-la num dominio proprio, o buraco ficou concreto: ela le o
token do `localStorage`, entao um professor teria de DIGITAR usuario e senha no proprio
celular para ver a deteccao - e o endereco publico traria junto uma tela de login aberta
para qualquer um tentar.

**As opcoes.**

| Opcao | Veredito |
|---|---|
| Dar a senha do seed para a banca | a mesma credencial abre treino, dataset, dashboard e usuarios; e irrevogavel depois da banca |
| Usuario "visitante" com perfil so-leitura | continua sendo senha permanente, e o perfil mais fraco ainda le o acervo inteiro |
| Deixar `/celular` sem autenticacao nenhuma | a rota chama a GPU; qualquer varredura da internet vira carga na RTX 3060 |
| **Convite curto assinado** | **escolhida** |

**Decisao.** Reaproveitar o `tickets.py` que ja existe para as imagens da galeria (§16),
com escopo novo `celular:<projeto_id>`:

- `POST /projetos/{id}/playground/convite` - so admin ou supervisor - devolve o ticket e o
  caminho `/celular?p=<id>&c=<ticket>` ja montado, porque quem le isso e um QR code.
- O convite autoriza DUAS rotas: a predicao de um quadro e o contexto minimo para desenhar
  as caixas com as cores certas. Nenhuma outra rota o aceita, e ha teste afirmando isso.
- Validade padrao de 30 minutos, teto de 4 horas. Um convite de validade longa vira uma
  senha permanente por descuido.
- Quem recebe o convite nao emite outro: a validade nao se estende sozinha.

**Por que um segredo na URL e aceitavel aqui, sendo que o token de acesso nunca pode ir.**
E o mesmo argumento do `tickets.py`: o token de acesso vive 8 h e abre a plataforma
inteira; o convite vive minutos e abre uma funcao. Ele vaza pelo historico do navegador e
pelo log do servidor, e continua sendo pouco: no pior caso alguem manda fotos para a GPU
durante meia hora.

**Tres defeitos encontrados no caminho.**

1. **A predicao rodava dentro do laco de eventos.** O endpoint e `async def` e chamava
   `rede.predict` de forma bloqueante. Com um treino em curso a predicao cai para CPU e
   leva segundos - e durante esses segundos a API inteira congelava para todo mundo,
   incluindo o progresso do treino e o MJPEG da inspecao. Agora vai para o pool de threads.
   Isso ja era um defeito com um usuario; com varios celulares seria a demonstracao parando
   sozinha.

2. **Nao havia teto de predicoes simultaneas.** Sao 6 GB de VRAM disputados com a inspecao
   ao vivo. Ficou em 2 simultaneas com 2 s de espera; alem disso o servidor responde 429 e o
   celular pula o quadro, que e melhor que degradar todo mundo.

3. **A tela do celular nunca funcionou sem login, e a F8 foi dada por pronta.**
   O `App.tsx` mostra o formulario de login sempre que nao ha token - o roteador
   nem chega a rodar. Entao `/celular` respondia com a tela de senha, com ou sem
   convite. A F8 foi verificada conferindo que `/celular` devolve HTTP 200, e isso
   nao provava nada: um SPA devolve 200 em qualquer caminho, porque serve o mesmo
   `index.html`. A licao fica registrada: **codigo de tela so conta como verificado
   depois de alguem ver o que ele RENDERIZA**, num navegador sem sessao. A excecao
   agora e uma funcao propria (`features/auth/portaria.ts`), com teste afirmando que
   ela abre `/celular` e recusa `/`, `/dashboard`, `/imagens`, `/historico` e
   `/treinos` com o mesmo convite valido.

**O que isto NAO resolve.** O convite protege a rota do celular. As demais telas continuam
atras de login, e um tunel aberto continua expondo a tela de login a internet. A regra da
ADR-007 segue valendo: senhas do seed trocadas antes de abrir, e tunel fechado assim que a
banca terminar.

**Divida aceita conscientemente.** O `react-router` 6.x tem dois avisos moderados sem
correcao na linha 6 (a correcao exige subir para a 7, mudanca maior). Os dois sao
inalcancaveis aqui: o open redirect precisa de caminho controlado por terceiro em `<Link>`
ou `navigate`, e todas as rotas do projeto sao literais; o outro so vale para hidratacao
SSR, que este build nao faz. Reavaliar depois da banca, nao antes.

---

## ADR-009 - Por que o backend nao vai para o Railway
**Data:** 06/09/2026 · **Status:** aceita · **Plano:** §5, §13, §19 · **Origem:** pergunta do Felipe

**Contexto.** O Felipe perguntou por que nao usar aqui o mesmo arranjo que ele usa na
Cerchia: frontend estatico na Netlify, backend no Railway. A pergunta e boa e a resposta
precisa ser precisa, porque "por que nao usaram a nuvem?" esta na lista de perguntas
provaveis do `roteiro_banca.md`. Responder "porque e local" nao e resposta.

**O padrao nao esta errado.** Para um backend que recebe HTTP, conversa com o banco e
devolve JSON, Railway e exatamente a ferramenta certa. A diferenca esta no que ESTE backend
faz: **2.733 das ~9.000 linhas existem para dirigir uma GPU e uma camera** que estao na mesa.

| Modulo | Linhas | Por que nao sobe |
|---|---|---|
| `services/training_scheduler.py` | 560 | agenda treino na RTX 3060, mede VRAM livre por `mem_get_info` |
| `inference/camera_worker.py` | 459 | abre a webcam USB por DirectShow |
| `api/inspecoes.py` | 420 | stream MJPEG e HUD por SSE |
| `services/inspecao.py` | 415 | sessao de inspecao sobre a camera |
| `api/playground.py` | 291 | carrega o modelo na GPU |
| `workers/train.py` + `evaluate.py` | 393 | Ultralytics em subprocesso |

**O que foi verificado na documentacao oficial do Railway (06/09/2026):**

1. **Nao ha GPU em nenhum plano.** As tabelas de recursos listam vCPU, RAM, disco efemero e
   volume. Nem a pagina de precos nem a de escalonamento mencionam GPU ou CUDA. O unico
   registro publico e um pedido de recurso no forum deles, sem data nem compromisso.
2. **Nao ha acesso a USB.** Nenhuma pagina documenta device passthrough, `/dev/*` ou
   container privilegiado. O unico canal de entrada e rede.
3. **O corte de tempo e mais matizado do que parecia.** Requisicoes HTTP duram ate 15 min
   *enquanto houver dados trafegando*, e caem com 5 min sem trafego. WebSocket e isento.
   SSE nao e isento, mas o proprio Railway documenta a saida (heartbeat a cada menos de
   5 min, reconectar antes dos 15) - entao o HUD seria adaptavel. O MJPEG nao: e uma
   resposta unica e longa, e cada corte faz a imagem piscar.
4. **SQLite em volume e suportado e documentado** como caso de uso. O Hobby da 5 GB. Ou
   seja, o banco NAO e o obstaculo - a correcao aqui e minha: eu tinha listado o SQLite
   junto da GPU e da camera como se fosse igualmente impossivel, e nao e.

**Decisao.** O backend continua inteiro na maquina, como o §5 ja definia. O que muda e a
justificativa registrada: nao e "porque decidimos local", e sim que treino e inspecao
dependem de hardware que nao existe no destino.

**O que o Railway hospedaria bem, se um dia isto virar produto.** A camada de gestao
inteira: auth, projetos, classes, acervo, rotulagem, datasets, dashboard, historico,
exportacao, usuarios e licenca. A arquitetura correta seria essa metade na nuvem e um
agente local que puxa treinos e roda a inspecao - que e como produtos de MLOps se
organizam. Custa separar o backend em dois, trocar SQLite por Postgres e escrever o
agente: semanas. Fora de questao a tres semanas do freeze, e registrado aqui como o
caminho de evolucao.

**Consequencia para a banca.** A resposta a "por que nao usaram a nuvem?" passa a ser
verificavel: sem GPU nao ha treino (25 s na 3060 contra minutos em CPU) e sem USB nao ha
camera. Detalhes e fontes em `docs/hospedagem.md`.

---

## ADR-011 - Convite de acesso: o professor cria a propria conta
**Data:** 06/09/2026 · **Status:** aceita, implementada · **Plano:** §4, §16 · **Sucede:** ADR-008

**Contexto.** A ADR-008 resolveu a tela do celular com um convite que abre UMA
funcao. Na banca, porem, o Felipe quer que os professores entrem na plataforma
inteira - abram a inspecao, vejam a contagem e o sinaleiro ao vivo. O convite do
celular nao serve para isso, e as alternativas eram piores:

| Alternativa | Por que nao |
|---|---|
| Passar a senha do admin no telao | irrevogavel, abre tudo, e some o registro de quem fez o que |
| Cadastrar cada professor na hora | nao da tempo, e ninguem sabe o e-mail de ninguem |
| Deixar a plataforma sem login durante a banca | qualquer varredura da internet entra junto |

**Decisao.** Um convite assinado que deixa quem o recebe **criar a propria
conta** na empresa. QR no telao, cada um abre no proprio aparelho, escolhe nome
e senha, e cai direto na tela combinada.

Tres travas, e cada uma tem motivo:

1. **O perfil vem do convite, nunca do corpo do pedido.** O escopo assinado
   carrega `operador`, e e so isso que a rota cria. O schema nem tem campo
   `perfil` - mandar um no JSON e ignorado, com teste afirmando isso.
2. **Validade escolhida na hora, com teto de 8 h.** O tunel e publico: quem
   tiver o link entra, nao so quem esta na sala. Convite sem prazo e senha
   compartilhada com o mundo.
3. **`empresa_id` viaja na URL, mas entra no escopo assinado.** Mesmo desenho do
   convite do celular. Trocar o id na URL invalida a assinatura.

**Por que operador e nao supervisor.** O operador inspeciona e ve as proprias
sessoes. Nao apaga dataset, nao dispara treino, nao mexe em usuario. Se o link
vazar, o estrago possivel e pequeno - e um professor curioso nao consegue tomar
a GPU no meio da apresentacao disparando um treino.

**Um detalhe que virou trava.** O parametro `destino` (a tela em que a pessoa
cai) e um caminho, e `//outro.site` e uma URL absoluta disfarcada de caminho.
Sem validar, o convite viraria um redirecionamento aberto a partir de um
endereco que a banca confia. A rota recusa qualquer destino que nao comece com
`/` ou que comece com `//`.

**A licenca e conferida ANTES de criar a conta.** Sem ela o login seria recusado
logo em seguida, e a pessoa ficaria com uma conta inutil e um e-mail queimado -
o campo e UNIQUE global.

**Conferido pelo tunel, ponta a ponta:** conta criada (201, perfil operador),
token abre `/cameras`, e recusado com 403 em `/usuarios`, `/linhas` e em emitir
novos convites.

**O que isto NAO resolve.** Continua valendo a regra da ADR-007: trocar as
senhas do seed antes de abrir o tunel, e fechar o tunel ao terminar. O convite
protege quem entra por ele; nao protege a tela de login, que fica exposta
enquanto o tunel estiver aberto.

---

## Go/no-go CUDA (D+1)
**Status:** pendente - depende do Dia 0 (Python do python.org + driver >= 560).

Resultado do comando do §13 (`yolo detect train data=coco8.yaml model=yolo11n.pt epochs=1
imgsz=640 device=0`):

| Data | torch | CUDA | `is_available()` | Tempo da epoca | Decisao |
|---|---|---|---|---|---|
| 05/09/2026 | 2.7.1+cu126 | 12.6 | True (RTX 3060 Laptop, 6144 MiB) | **17 s** | **GO cu126** |

Ambiente confirmado: Python 3.11.9 do python.org em `C:\Python311`, driver NVIDIA
616.64, ultralytics 8.3.168, opencv 4.11.0, numpy 2.2.6.

**Dois achados do go/no-go, ambos com efeito no plano:**

1. **O comando do §13 falha no Windows sem `workers=0`.** Rodado como esta escrito
   no plano, ele morre com `RuntimeError: DataLoader worker exited unexpectedly` -
   spawn de DataLoader no Windows. Nao tem nada a ver com CUDA. O worker da
   plataforma ja usa `workers=0` (§10), entao o caminho de treino do produto nunca
   passou por isso; so o comando de verificacao manual passa. O README foi
   corrigido para incluir a flag.

2. **`expandable_segments:True` e no-op no Windows.** O torch avisa
   `expandable_segments not supported on this platform`. O §10 e o §19 contavam com
   essa variavel para reduzir fragmentacao de VRAM nos 6 GB compartilhados. Como
   ela nao vale aqui, o orcamento e mais apertado do que o plano supunha, e o gate
   por `mem_get_info()` antes de treinar/inspecionar deixa de ser defesa em
   profundidade e passa a ser a unica defesa. Mantida no ambiente do subprocesso
   (inofensiva, e vale se um dia rodar em Linux), mas nao se pode contar com ela.

---

## Pendencias abertas (§21)

| # | Pergunta | Bloqueia | Status |
|---|---|---|---|
| 21.1 | Classes definitivas (tubos ou objeto novo) | F1 | aberta |
| 21.2 | Existem tubos fisicos com e sem defeito? Quantos? | campanha de captura / v2 | **critica, aberta** |
| 21.3 | Data exata da banca e da entrega | code freeze | parcial: entrega ~fim de out/2026, banca em nov/2026 |
| 21.4 | Webcam USB para o rig? Orcamento para Arduino? | rig (F5) | aberta |
| 21.5 | Cliente piloto para video real | validacao em ambiente real | aberta |
| 21.6 | Segundo desenvolvedor | divisao de trabalho | nao (1 dev + Claude Code) |
| 21.7 | Nome do produto | telas, README, monografia | aberta |
| 21.8 | Expectativa de Guilherme/Laura sobre o "produto" | F6 | aberta |
| 21.9 | Quem rotaciona a credencial do Supabase | Dia 0 | aberta |
| 21.10 | Idioma do codigo | - | fechada (ADR-004) |
| 21.11 | Testar o rig na sala da banca | F7 | aberta |
