# Hospedagem — opções para a banca e para produção

Pesquisa feita em 06/09/2026 contra a documentação oficial de cada fornecedor, com uma
rodada de refutação por cima (135 checagens, 34 encontraram erro ou omissão nas
afirmações e foram corrigidas aqui). Onde a doc oficial é silenciosa, está escrito que é
silenciosa — não foi preenchido com suposição.

---

## O que precisa ficar claro antes da tabela

**O VisãoComp não é um site que se hospeda.** É um processo `uvicorn` que serve a API e o
build React juntos, e que precisa de três coisas presas na máquina: a **GPU** (o modelo
roda nela), a **câmera USB** (a inspeção lê dela) e o **SQLite** (o banco é um arquivo em
disco). Nenhuma das três viaja para a nuvem.

Então "colocar no ar" aqui nunca significa mover a plataforma. Significa **abrir um caminho
de fora para dentro da máquina do Felipe**. É por isso que a tabela abaixo fala de túnel, e
não de hospedagem no sentido comum.

**Três tipos de tráfego, com exigências diferentes:**

| Tráfego | O que é | Exigência |
|---|---|---|
| Páginas e telas | HTML, CSS, JS | Nada de especial |
| Tela do celular | um JPEG por vez, resposta em JSON | Precisa de **HTTPS** (senão o navegador não libera a câmera) e de resposta em < 1 s |
| Inspeção ao vivo | vídeo MJPEG + HUD por SSE | Precisa de **conexão longa aberta**, de minutos a horas |

A terceira linha é a que elimina quase todas as opções.

---

## Tabela das opções

| Opção | Custo real | Domínio próprio | Aguenta o vídeo ao vivo? | Serve para |
|---|---|---|---|---|
| **Página estática na Netlify** | US$ 0 | **sim**, o subdomínio é alias do site | não se aplica (não tem app) | **produção**, como vitrine permanente |
| **Cloudflare quick tunnel** (`--url`) | US$ 0 | não, URL sorteada a cada execução | **não** — não suporta SSE, e tem teto de 200 requisições simultâneas | **banca**, só a tela do celular |
| **Cloudflare Tunnel nomeado**, movendo o DNS para a Cloudflare | US$ 0 | sim | sim | banca e produção, ao custo de sair do Netlify DNS |
| **Cloudflare Tunnel** mantendo o DNS na Netlify | **US$ 250/mês** (exige plano Business) | sim | sim | ninguém. É 50× o Railway |
| **ngrok** com domínio próprio | US$ 20/mês + consumo | **sim, por CNAME**, sem mexer nos nameservers | sim | produção, se aceitar pagar |
| **Railway** como ponta pública + túnel reverso | cabe nos US$ 5 que você já paga | sim | **não** — corta a requisição HTTP em 15 min | banca, e mesmo assim com ressalva |
| **Tailscale Funnel** | US$ 0 | **não** — só `*.ts.net` | não documentado | atalho entre você e seus amigos |
| **Proxy da Netlify** (`_redirects` → túnel) | US$ 0 | sim | **não** — corta em 26 s e não passa SSE | só a tela do celular |
| **VPS próprio** (Oracle Always Free, Hetzner) + frp | US$ 0 a 30 | sim | sim | produção de verdade, 3 a 6 h de trabalho |

---

## Por que cada uma cai

### Netlify — não hospeda o backend, e o proxy corta em 26 s

A Netlify serve arquivo estático e funções serverless em TypeScript, JavaScript e Go.
**Não roda Python** e não mantém processo de pé; o próprio guia de suporte deles responde
que não se roda web server nem banco lá.

Ela até faz proxy para um host externo (`/api/* https://destino/:splat 200`), e isso vale
no plano gratuito. Mas a documentação declara um limite duro: **a requisição encerra em 26
segundos**. Um funcionário da Netlify já respondeu no fórum oficial que **SSE não funciona**
por esse caminho, e a equipe diz explicitamente que **WebSocket não é proxiado**.

O vídeo MJPEG e o HUD da inspeção são exatamente conexões longas. Morrem os dois.

Para a tela do celular, que manda um JPEG e recebe um JSON, 26 segundos sobram — essa parte
funcionaria.

> **Atenção ao consumo.** Contas novas (criadas depois de 04/09/2025) usam créditos: 300 por
> mês, com corte **duro**. 1 GB de banda custa 20 créditos e um deploy de produção custa 15.
> Isso dá mais ou menos 15 GB de tráfego por mês. Uma página estática nunca chega perto.
> Frames de vídeo passando por proxy chegam rápido, e aí o site é suspenso até o mês virar.

### Cloudflare — grátis de verdade, mas só se o DNS for deles

O túnel em si não custa nada e o `cloudflared` é código aberto. O problema é onde mora o DNS.

Para `detecta.felipefurlan.com.br` funcionar num túnel nomeado, esse nome **precisa ser um
registro dentro de uma zona Cloudflare da mesma conta**. Um CNAME criado no painel da
Netlify não resolve o alvo do túnel.

As duas saídas que preservariam o Netlify DNS estão fechadas:

- **Setup parcial por CNAME** — a documentação diz, literalmente, que só existe nos planos
  **Business ou Enterprise**. Business é **US$ 250/mês**, ou US$ 2.400/ano.
- **Delegar só o subdomínio por registros NS** — Enterprise, preço sob consulta.

Sobra mover os nameservers de `felipefurlan.com.br` para a Cloudflare e recriar à mão todos
os registros atuais, inclusive os do site que já está no ar. É grátis e funciona. É também
uma janela de risco em cima de um site que hoje está de pé.

**O quick tunnel** (`cloudflared tunnel --url http://localhost:8000`) é outra coisa: não
precisa de conta nem de DNS, sai em um comando, e a URL é sorteada a cada execução. A
documentação diz que serve para teste e desenvolvimento. Ele **não suporta SSE** e tem teto
de 200 requisições simultâneas.

Para a tela do celular na banca, o quick tunnel basta — e a URL sorteada deixou de ser
problema desde que o painel gera o QR code a partir do endereço que você colar nele.

### ngrok — o único que aceita seu domínio sem mexer no DNS

Basta um CNAME no painel da Netlify apontando para o alvo `*.ngrok-cname.com`, e o ngrok
emite o certificado sozinho. Exige o plano **Pay-as-you-go, US$ 20/mês**, mais US$ 0,01 por
hora ativa do domínio e US$ 0,10/GB acima de 5 GB. Numa banca, algo entre US$ 22 e 25 no mês.

O plano gratuito **não serve**: não aceita domínio próprio, mostra uma página de aviso antes
de cada acesso, e a cota de 20.000 requisições por mês acaba em menos de 2 horas — a tela do
celular manda um quadro a cada 330 ms, o que dá cerca de 10.800 requisições por hora.

### Railway — 15 minutos, e o vídeo não é WebSocket

Você já paga US$ 5 lá, e um relay reverso caberia nesse valor. Mas o proxy do Railway
**fecha a requisição HTTP com 5 minutos sem tráfego, e no máximo 15 minutos mesmo
transferindo dados**. Só WebSocket é isento.

E aqui está o detalhe que decide: o VisãoComp usa **MJPEG e SSE, não WebSocket**. Os dois
seriam cortados. O HUD religa sozinho (é o comportamento do `EventSource`), mas a imagem do
vídeo congela e não volta.

Sua leitura está certa — 15 minutos dá para uma banca de 20 minutos, desde que alguém
recarregue a página no meio. Para produção não serve. E há o custo escondido: montar um
`frps` no Railway e um `frpc` como serviço no Windows é trabalho real, de 3 a 6 horas, para
economizar US$ 20/mês numa semana em que o tempo vale mais que isso.

### Tailscale Funnel — HTTPS de graça, mas o domínio não vem junto

Funciona, é gratuito no plano pessoal, e a URL é estável entre reinícios. Mas o Funnel só
aceita nomes do próprio domínio do tailnet: a URL fica parecida com
`https://visaocomp-note.tailXXXX.ts.net`.

Apontar `detecta.felipefurlan.com.br` para lá por CNAME até resolve o nome, mas **quebra o
certificado**, porque quem termina a conexão é a sua máquina, com um certificado emitido só
para o nome `.ts.net`. Todo o tráfego passa por relay, o que soma latência, e não há
autenticação nenhuma: quem tiver a URL entra.

Serve como atalho para seus amigos acessarem a plataforma de casa. Não serve como endereço
do TCC.

### VPS próprio — a única resposta completa

Uma máquina barata (a Oracle tem um plano permanentemente gratuito) rodando `frps` mais
Caddy com certificado automático, e `frpc` como serviço no Windows. Domínio próprio,
HTTPS válido, sem teto de tempo de conexão, sem corte de vídeo.

Custa de 3 a 6 horas de trabalho e vira mais uma coisa para manter de pé. É a resposta certa
se a plataforma virar produto. Não é a resposta certa nas vésperas de uma banca.

---

## Recomendação

**Para a banca**

`detecta.felipefurlan.com.br` → página estática na Netlify. Sempre no ar, não depende do
notebook estar ligado, custo zero. É o endereço que vai nos slides e no GitHub.

A demonstração ao vivo → `cloudflared tunnel --url http://localhost:8000`, aberto minutos
antes e **fechado assim que terminar**. Você cola o endereço no campo do painel, o QR
aparece na sua tela, o professor aponta a câmera do próprio celular. Nenhuma senha muda de
mão, e o convite expira em 30 minutos.

A inspeção ao vivo — o vídeo, a lâmpada, a contagem — roda **no seu notebook, projetada**.
Ela não passa por túnel nenhum, e é bom que não passe: nenhuma opção da tabela aguenta
MJPEG contínuo sem custo.

> **Antes de abrir qualquer túnel:** troque as senhas do seed. Enquanto o túnel está aberto,
> a tela de login está na internet. O convite protege a tela do celular; o resto continua
> atrás de senha, e senha `admin123` na internet não é senha.

**Para produção, se a plataforma virar produto**

VPS com frp, ou ngrok se você preferir pagar US$ 20/mês para não manter servidor. Cloudflare
Tunnel também resolve, desde que o domínio se mude para lá — decisão a tomar com calma,
depois da banca, não antes.

**O que eu não recomendo:** mover o DNS agora. O ganho é cosmético (a URL da demonstração
fica bonita) e o risco é concreto (derrubar o site que já está no ar, na semana da entrega).

---

## Sobre medir latência

O critério do plano é resposta abaixo de 500 ms. **Essa medição tem de ser feita na máquina,
com o rig montado — nunca através de um túnel.** Qualquer túnel manda o tráfego até um
servidor no exterior e de volta. Medindo por lá, você mede a internet, não o sistema, e o
número não pode ser citado na monografia.
