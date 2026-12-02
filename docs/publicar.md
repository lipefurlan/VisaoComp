# Publicar o site e liberar acesso para a equipe

Caminho escolhido: **vitrine estática permanente + túnel só quando precisar**
(caminho A da `docs/hospedagem.md`).

Duas coisas diferentes, e vale não confundir:

| | Endereço | Quando fica no ar | Para quê |
|---|---|---|---|
| **Vitrine** | `detecta.felipefurlan.com.br` | **sempre**, mesmo com seu notebook desligado | professores, GitHub, quem quiser conhecer o projeto |
| **Plataforma** | endereço do túnel, sorteado a cada abertura | **só enquanto você deixar aberto** | seus amigos trabalharem, e a demo do celular na banca |

A vitrine é uma página. A plataforma é o seu computador. Elas se ligam por um
link: a vitrine aponta para o projeto, e a tela do celular tem um "Conhecer o
projeto" que volta para a vitrine.

---

## Parte 1 — A vitrine (uma vez só, ~20 min)

### 1.1 Eu escrevo a página

Falta você me dar o sinal. Ela leva: o que o sistema faz, as telas, os números
medidos, o link do repositório, e — quando o túnel estiver aberto — um aviso de
"demonstração ao vivo disponível agora".

### 1.2 Você conecta o repositório na Netlify

No painel da Netlify: **Add new site → Import an existing project → GitHub →
`lipefurlan/VisaoComp`**.

Nas configurações de build, aponte para a pasta da vitrine (eu digo o caminho
exato quando ela existir).

> **Você não me passa senha nenhuma.** Conectando o GitHub, a Netlify publica
> sozinha a cada commit. Nenhum segredo muda de mão.

### 1.3 Você cria o subdomínio

No site recém-criado: **Domain management → Production domains → Add domain
alias** → `detecta.felipefurlan.com.br`.

Como o `felipefurlan.com.br` já usa Netlify DNS, ela cria o registro sozinha —
você não precisa mexer em CNAME nem em nada.

### 1.4 Eu ligo o botão de volta

Com o endereço no ar, eu preencho `SITE_PUBLICO` no `.env` e a tela do celular
passa a ter a saída para a vitrine.

---

## Parte 2 — Antes de abrir qualquer túnel (obrigatório)

### 2.1 Trocar as senhas do seed

Enquanto o túnel está aberto, **a tela de login está na internet**.

O seed não tem mais senha fixa no código: ele lê `SENHA_DEMO_ADMIN`,
`SENHA_DEMO_SUPERVISOR` e `SENHA_DEMO_OPERADOR` do `.env` ou, se estiverem
vazias, sorteia uma senha forte e mostra no terminal uma única vez. Se o banco foi
criado antes dessa mudança, ele ainda pode ter as senhas antigas do seed — troque:

Na plataforma: **Configurações → Usuários**, clique no seu usuário e troque a
senha. Faça o mesmo com `supervisor@demo.com.br` e `operador@demo.com.br`, ou
desative os dois.

> A tela recusa deixar a empresa sem nenhum administrador ativo. Isso é de
> propósito: sem admin, ninguém entra nas configurações e não há tela para
> desfazer.

### 2.2 Criar uma conta para cada amigo

**Configurações → Usuários → Novo usuário.** Perfil **supervisor** para quem vai
enviar fotos e rotular — o perfil operador não envia foto.

Uma conta por pessoa, não uma compartilhada: o sistema registra quem fez o quê,
e conta compartilhada apaga essa informação.

---

## Parte 3 — Abrir o túnel (5 min, toda vez)

### 3.1 Instalar o `cloudflared` (uma vez)

Baixe o `.exe` de 64 bits em
`https://github.com/cloudflare/cloudflared/releases/latest` e deixe numa pasta
fixa. Não precisa de conta na Cloudflare.

### 3.2 Subir a plataforma

```powershell
.\run_demo.ps1
```

### 3.3 Abrir o túnel, em OUTRO terminal

```powershell
cloudflared tunnel --url http://localhost:8000
```

Ele imprime uma linha com um endereço `https://algo-aleatorio.trycloudflare.com`.
**Esse endereço vale só enquanto essa janela estiver aberta.** Fechou, morreu.

### 3.4 Gerar o convite

Na plataforma: **Playground → Testar pelo celular**. Cole o endereço do túnel no
campo "Endereço público", escolha a validade e clique em **Gerar convite**.

Aparece um QR code. Quem apontar a câmera nele entra direto na tela do celular —
**sem senha**, e o convite abre só a função de apontar a câmera. Ele não dá
acesso a imagens, treinos, painel nem histórico.

### 3.4b QR fixo do slide (banca)

O convite acima morre em minutos e o endereço do túnel muda a cada abertura, então
ele não serve para imprimir. Para o slide existe um QR que não muda:
`https://detecta.felipefurlan.com.br/banca` (o PNG está em `docs/banca/img/qr_banca.png`,
e a tela do Playground também baixa um).

No dia, com o túnel aberto:

1. Aponte o link fixo para o túnel do dia:

   ```powershell
   python scripts/publicar_site.py --tunel https://algo-aleatorio.trycloudflare.com
   ```

   Depois faça o commit e o push da pasta `site/`, para a Netlify publicar.
2. Na plataforma: **Playground → QR fixo da apresentação → Abrir demonstração**
   (1, 2 ou 4 h), com o projeto da demonstração selecionado.

Quem escanear cai num convite novo daquele projeto. Fora da janela, ou depois de
**Encerrar agora**, o QR mostra "demonstração encerrada" e não emite nada. Sem túnel,
`/banca` leva à vitrine.

### 3.5 Fechar o túnel quando terminar

`Ctrl+C` na janela do `cloudflared`. Enquanto ela estiver aberta, a plataforma
está na internet.

---

## Parte 4 — O que mandar para os seus amigos

### Para trabalharem (fotos e rotulagem)

Eles precisam do túnel aberto **e** de uma conta. Combine um horário: você abre,
avisa no grupo, eles trabalham, você fecha.

Mande:

1. **O PDF** `docs/Guia_da_equipe_VisaoComp.pdf` — 29 páginas, com as fichas
   para preencher na bancada.
2. **O endereço do túnel do dia** e o usuário/senha de cada um.
3. **As duas coisas que só você preenche no guia antes de imprimir:** a lista de
   classes (`tecla 1 = ...`) e o endereço do site.

> Alternativa que evita tudo isso: eles rotulam **no seu computador**, em
> horários combinados. A rotulagem são ~5 horas no total; dá para fazer em duas
> tardes sem túnel nenhum.

### Para só verem o projeto

Manda a vitrine: `detecta.felipefurlan.com.br`. Sempre no ar, não depende de
nada seu estar ligado.

---

## Na banca

1. Rig montado, plataforma rodando, **inspeção ao vivo projetada** — é ela que
   tem a contagem por peça e o sinaleiro.
2. Túnel aberto minutos antes, QR na tela.
3. Os professores apontam o **próprio celular** para as peças e veem a
   classificação na mão deles.
4. Túnel fechado assim que terminar.

> **O túnel é bônus, nunca o caminho principal.** Ele depende da rede da
> faculdade. Se cair, a inspeção no rig continua funcionando e a apresentação
> segue — e é por isso que o §14 manda ensaiar com o Wi-Fi desligado.

O celular do professor substituiu o LED do Arduino: a tela mostra o nome da
classe em cada caixa e acende o aviso vermelho quando detecta uma peça não
conforme. O sinaleiro fica na mão de quem está avaliando, o que é melhor
demonstração que uma lâmpada em cima da mesa.

---

## Apêndice — a vitrine é gerada, não escrita à mão

```powershell
python scripts\publicar_site.py
git add site && git commit -m "resultados atualizados" && git push
```

A Netlify publica sozinha a cada push. O script lê o banco local **somente para
leitura** e grava duas páginas em `site/`:

| Página | O que tem |
|---|---|
| `/` | o que o sistema faz, os projetos com suas classes, e onde ele roda |
| `/resultados` | peças, não conformidade, Pareto, tempo de resposta, treinos e limitações declaradas |
| `/resultados/dados.json` | os mesmos números em JSON, para quem quiser conferir a conta |

Por padrão as sessões de demonstração ficam de fora. Para incluí-las:
`python scripts\publicar_site.py --incluir-demo`.

**É uma fotografia, com data e hora carimbadas no rodapé — não um painel ao
vivo.** Republique quando os números mudarem.

### Por que não é um painel ao vivo

Painel ao vivo exigiria o banco na nuvem. Isso quebra duas coisas de uma vez: a
inspeção grava cada peça direto no banco, então uma queda de internet no meio de
uma sessão perderia eventos — e o roteiro da banca manda ensaiar com o **Wi-Fi
desligado**. Além disso as imagens ficam no disco local de qualquer jeito, então
o painel mostraria número sem a evidência que o gerou.

Os números vão para a nuvem. O sistema não.

### Sobre registros de DNS

Você não precisa criar CNAME nem TXT. Esse trabalho existe quando o DNS mora num
lugar e o site em outro — que é o caso do Railway, e provavelmente o que você
lembra de ter feito. Aqui o `felipefurlan.com.br` já usa Netlify DNS, então
adicionar o alias no painel faz a Netlify criar o registro sozinha.
