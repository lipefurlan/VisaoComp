# Roteiro da banca

Dois roteiros ensaiados: a **demo de 6 minutos** (padrão) e a **estendida** (se a banca
pedir). Cada passo tem um plano B, e o plano B é testado no ensaio, não improvisado na hora.

**Ensaie duas vezes, cronometrado.** O objetivo do ensaio não é decorar a fala — é descobrir
qual passo quebra.

---

## Antes de sair de casa

- [ ] `git pull` e `npm run build` feitos; `storage/` com backup em disco externo
- [ ] `reset_demo.ps1` rodado: banco limpo, seed aplicado, runs oficiais no lugar
- [ ] **Testar captura** na câmera do rig pela tela de Inspeção (grava `testada_em`)
- [ ] Um ensaio completo **com o Wi-Fi desligado** — prova que não há download implícito
- [ ] `storage/` excluído do Windows Defender (senão ele varre cada JPEG gravado)
- [ ] Bateria do notebook carregada + carregador na mochila
- [ ] Rig na mochila: câmera, luminária, fundo, trilho, peças boas e ruins, extensão

**Levar impresso:** esta página e a tabela de métricas do v2. Se o notebook falhar,
a apresentação continua com papel.

---

## Demo de 6 minutos

### 0:00 — Dispare o treino no primeiro slide

Abra **Treinos**, escolha o dataset oficial, preset **Rápido**, e clique em Treinar antes
de começar a falar. Ele leva ~25 s a 3 min e termina durante a introdução.

> Isso não é truque de palco: é a prova de que treinar é uma ação de tela, não um script.

**Plano B:** se a GPU estiver ocupada, o preset aparece marcado "não cabe na VRAM livre" e o
botão fica travado. Nesse caso pule para o run já concluído no histórico e diga que ele foi
gerado da mesma forma.

### 0:30 — O problema (slides)

PME de plásticos, inspeção visual humana, cansaço no fim do turno. O vídeo de 40 s da coleta
e da rotulagem entra aqui.

### 1:30 — Inspeção ao vivo

Vá em **Inspeção**, câmera do rig, **Iniciar**. Passe as peças pelo trilho, uma por vez,
incluindo duas com defeito.

Aponte para a tela enquanto fala:

- a **contagem** sobe uma vez por peça — não por frame, e não por nome de classe;
- a **lâmpada** acende quando a peça é não conforme;
- o **tempo de resposta** em milissegundos, do primeiro frame até o sinal;
- o **webhook** recebeu o aviso (mostre o endpoint de teste, se houver projetor sobrando).

**Plano B:** se a câmera não abrir, troque para a fonte "arquivo de vídeo", que já está
cadastrada com uma gravação do próprio rig. A tela é a mesma.

### 3:00 — O que sustenta o número

Vá em **Modelos** e abra a avaliação do v2.

Mostre o selo **"número contaminado — não citar"** quando existir, e diga por quê: o sistema
compara os `sha256` das imagens e recusa apresentar como resultado uma métrica medida em
fotos que o modelo já viu treinando.

Depois abra **Datasets** e mostre as **limitações declaradas** da versão. Esse é o ponto que
diferencia o trabalho: a plataforma não só mede, ela recusa medir errado.

### 4:30 — Gestão

**Dashboard**: taxa de não conformidade, Pareto por classe, tempo de resposta contra a meta
da linha. **Histórico**: a sessão que acabou de rodar já está lá. Exporte o CSV e abra no
Excel.

Diga que sessões de demonstração ficam marcadas e **saem dos números por padrão** — o
sistema anterior misturava dado simulado com real.

### 5:30 — O treino terminou

Volte em **Treinos**: o run disparado no primeiro slide está concluído, com as métricas por
época e o comando `yolo` equivalente.

---

## Demo estendida (se a banca pedir)

1. **Guia de captura** — mostre as metas com o estado real do projeto ao lado.
2. **Imagens** — importe uma pasta; fotos repetidas são ignoradas por `sha256`.
3. **Rotular** — desenhe duas caixas, `1`/`2` para a classe, seta para navegar (salva
   sozinho).
4. **Datasets** — rode a **prévia** do split por sessão. Se houver só uma cena, ele
   **recusa** e explica por quê. Esse "não" é o argumento.
5. **Playground** — jogue uma foto e veja a detecção.
6. **Celular** — passe o link do túnel para a banca apontar o próprio aparelho (ver abaixo).

---

## Modo celular (bônus — só com internet)

Em outro terminal:

```powershell
cloudflared tunnel --url http://localhost:8000
```

Ele imprime uma URL `https://...trycloudflare.com`. Abra `/celular` nela pelo aparelho.

**Por que o túnel e não a rede local:** o navegador só libera a câmera em HTTPS ou
`localhost`. Pelo IP da rede o celular recusa, e não há configuração que mude isso.

**Isto é bônus e depende da rede da faculdade.** Se cair, a inspeção no rig continua
funcionando e a apresentação segue sem prejuízo. Nunca comece por aqui.

**Feche o túnel assim que terminar** — enquanto ele estiver aberto, a plataforma está na
internet.

---

## O que dizer sobre a latência

O tempo de resposta mede **do primeiro frame em que a peça aparece até o sinal sair**.
Inclui o tempo em que a peça ficou em cena, porque é isso que responde à pergunta do
supervisor: "quanto tempo depois da peça passar eu fico sabendo?".

Se perguntarem por que não é menor: o número tem três partes — permanência da peça em cena,
espera de expiração do rastreio (`t_esquece_ms`, que é escolha de projeto) e o despacho do
sinal. A plataforma grava as três separadas justamente para essa conversa.

**Não invente um número menor.** Mostre a decomposição.

---

## Perguntas prováveis, e respostas honestas

**"Qual a acurácia?"**
Aponte a tabela do v2 e diga em qual partição foi medida. Se a partição de teste ainda não
existir, diga isso — e mostre que o sistema marca métricas contaminadas em vez de escondê-las.

**"Funciona com qualquer peça?"**
Funciona com o que foi fotografado. Mostre o Guia de captura: as metas de cenas distintas
existem porque um modelo treinado numa cena só não generaliza.

**"E se a internet cair?"**
Roda inteiro offline. O ensaio é feito com o Wi-Fi desligado de propósito.

**"Por que não usaram a nuvem?"**
Treino precisa de GPU e a inspeção precisa da câmera, ambas locais. A arquitetura híbrida
está documentada em `docs/decisoes.md` (ADR-007).

**"Quantas fotos foram usadas?"**
O número está na tela de Datasets, junto das limitações declaradas. Não arredonde.
