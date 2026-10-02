# O que falta — decisões, código e o site

Atualizado em 06/09/2026. Cada linha diz **de quem é** a próxima ação, porque a
maior parte do que trava não é código.

---

## 1. Decisões suas

Nenhuma delas eu posso tomar no seu lugar. As três primeiras travam trabalho de
outras pessoas.

| # | Decisão | O que trava | Por que só você decide |
|---|---|---|---|
| **D1** | **Qual objeto e quais classes** | a campanha inteira, o guia, o rig | Seus amigos precisam do número de cada classe impresso antes da primeira caixa. Sem isso eles chutam, e a base sai com rótulo trocado — erro invisível que só aparece na nota final |
| **D2** | **Alguma classe é "a que não deveria estar aqui"?** | a lâmpada, o webhook, a taxa de NC, o Pareto | Sem nenhuma classe marcada, a contagem e a classificação funcionam, mas o sinaleiro fica apagado a demonstração inteira. Some a metade mais visual da banca |
| **D3** | **Data da banca** | o cronograma inteiro | O freeze é 3 semanas antes e a última sessão de fotos precisa cair 10 dias antes. Hoje assumo a semana mais cedo de novembro — o pior caso |
| ~~D4~~ | ~~O endereço na internet~~ | — | **decidido: caminho A** (vitrine estática + túnel na hora). Passo a passo em `docs/publicar.md` |
| **D5** | **Nome do produto** (§21.7) | telas, README, monografia | Hoje o sistema se chama "VisãoComp" em todo lugar. Se for mudar, quanto antes melhor |
| ~~D6~~ | ~~Arduino~~ | — | **decidido: não fazer.** O celular do professor virou o sinaleiro — mostra a classe e acende o aviso de não conformidade. O Arduino perdeu a função |
| D7 | Cliente piloto para vídeo real | validação em ambiente real | Item de tese, não de código |

**Já respondidas nesta rodada:** existem peças físicas de sobra (§21.2), o
idioma do código está fechado (§21.10, ADR-004), e não há segundo desenvolvedor
(§21.6).

---

## 2. Código que falta

Nada aqui bloqueia a banca. Ordem de valor, do maior para o menor.

| O que | Estado | Por que importa | Esforço |
|---|---|---|---|
| **Pacote `my_model.zip`** | não existe | É a prova de portabilidade: o modelo roda fora da plataforma, com `yolo_detect.py`, sem nada instalado. Responde "e se o seu sistema sumir?" | ~1 dia |
| **Tabela de treino exportada** | não existe | O §14 lista as tabelas de treino como "nunca cortar" — são elas que viram figura na monografia. O relatório imprimível foi cortado, mas o substituto não foi feito | ~1 dia |
| **Criar regra de saída pela tela** | parcial | Dá para editar e testar regra, não para criar. Depois do `reset_demo.ps1` não sobra nenhuma, e aí a lâmpada não tem o que disparar | ~0,5 dia |
| **Seed criar o projeto de demonstração** | não existe | `reset_demo.ps1` apaga o banco e o seed não cria projeto. Rodando o reset na véspera, a plataforma amanhece vazia | ~0,5 dia |
| Reconexão automática do RTSP | parcial | A URL passa direto para o OpenCV e funciona; falta o backoff de 1 a 5 s do §11 se a câmera cair | ~0,5 dia |
| Latência CPU × GPU na avaliação | não existe | Uma linha da tabela da monografia | ~0,5 dia |
| Export ONNX, predizer em lote | não existe | Cortados pela ADR-001, e continuam cortados | — |

**Verificação que ficou pela metade:** a revisão adversarial do código morreu no
limite de sessão — segurança, invariantes, Windows e ciência **nunca foram
verificados**. Não verificado não é o mesmo que limpo.

---

## 3. O que falta para o site

O endereço `detecta.felipefurlan.com.br` depende de **D4**. Os três caminhos:

| Caminho | Custo | O que você ganha | O que custa |
|---|---|---|---|
| **A. Página estática só** | R$ 0 | Endereço sempre no ar, independente do seu notebook. A demo ao vivo usa túnel temporário com QR | A URL da demo é sorteada na hora — resolvido pelo QR |
| **B. Túnel nomeado da Cloudflare** | R$ 0 | O mesmo endereço serve a vitrine E a plataforma ao vivo | Mover o DNS inteiro para a Cloudflare e recriar os registros do site que já está no ar |
| **C. ngrok com domínio próprio** | US$ 20/mês | Igual ao B, sem mexer no DNS | US$ 20/mês |

**Minha recomendação continua sendo o A**, por um motivo específico: no B e no C,
quando o seu notebook está desligado — que é quase sempre — o endereço do TCC
mostra um site quebrado. Uma vitrine que sempre funciona é melhor cartão de
visita que um app que só abre quando você está em casa.

### Passos, depois que você escolher

| # | Passo | Quem faz |
|---|---|---|
| 1 | Escrever a página (o que é o projeto, as telas, os números, link do GitHub) | eu |
| 2 | Conectar o repositório na Netlify | você — não me passe segredo nenhum; conectando o GitHub, ela publica sozinha |
| 3 | Adicionar `detecta` como alias de domínio no site | você, no painel |
| 4 | Preencher `SITE_PUBLICO` no `.env` para o botão de volta do celular funcionar | eu |
| ~~5~~ | ~~Trocar as senhas do seed~~ — **feito**: o seed não tem mais senha no código (lê `SENHA_DEMO_*` do `.env` ou sorteia) | — |
| 6 | Instalar o `cloudflared` na máquina e ensaiar a abertura do túnel | eu preparo, você roda |

> **Por que o passo 5 importava:** enquanto o túnel está aberto, a tela de login
> está na internet, e uma senha escrita num repositório público não é senha.

---

## 4. O que depende dos seus amigos

Isso não anda sem eles, e é o caminho crítico de verdade.

| # | Tarefa | Depende de |
|---|---|---|
| 1 | Montar o rig | D1 (o objeto muda o enquadramento e a luz) |
| 2 | Quatro sessões de fotos, em dias diferentes | rig pronto e D1 |
| 3 | Marcar as fotos | as sessões, e as classes de D1 impressas |
| 4 | Gravar os três vídeos de contagem | rig pronto |
| 5 | Ensaiar duas vezes | você ter treinado com as fotos novas |
| 6 | Medir a latência no rig | idem |

O guia está pronto em `docs/Guia_da_equipe_VisaoComp.pdf`, com fichas para
preencher na bancada. **Ele tem dois campos em branco que só você preenche antes
de imprimir:** as classes e o endereço do site.

---

## 5. Higiene pendente

| O que | Por quê |
|---|---|
| Apagar `C:\projetos\DETEKTA_PY\build` e `\dist` | 923 MB com a senha do Supabase recuperável de dentro do executável |
| Apagar o projeto Supabase antigo do DETEKTA | credencial abandonada |
