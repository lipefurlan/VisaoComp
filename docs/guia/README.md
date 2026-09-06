# Guia impresso da equipe de captura

O PDF entregue aos amigos do Felipe: `docs/Guia_da_equipe_VisaoComp.pdf`.

Ele e GERADO, nao editado a mao. Para mudar o texto, edite `conteudo_guia.py` e
rode:

```powershell
python docs\guia\conteudo_guia.py guia.json
python docs\guia\gerar_guia.py guia.json guia.html
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --headless=new --disable-gpu `
  --no-pdf-header-footer --print-to-pdf="docs\Guia_da_equipe_VisaoComp.pdf" "file:///$PWD/guia.html"
```

## O guia serve para qualquer objeto

O texto nao cita "tubo" em lugar nenhum - fala em "peca". O que muda com o
objeto e o TIPO DE TAREFA, e isso e um parametro:

| Perfil | Quando usar | Como gerar |
|---|---|---|
| `defeito` (padrao) | as classes sao "boa" e "com defeito" | `python conteudo_guia.py guia.json` |
| `variedade` | as classes sao tipos: sabor, modelo, cor | `python conteudo_guia.py guia.json --variedade` |

Os dois perfis vivem no topo do `conteudo_guia.py` como dicionarios de
vocabulario, e o texto usa marcadores `{chave}`. Ha uma checagem que recusa
gerar se sobrar marcador sem correspondencia - o risco real e erro de digitacao
(`{condicos}` por `{condicoes}`), que sairia impresso no PDF entregue a equipe.

A plataforma trata os dois casos igual: classes sao do projeto, e qualquer uma
pode ser marcada como nao conforme. Se NENHUMA for marcada, a contagem e a
classificacao continuam funcionando, mas a lampada nunca acende, o webhook nunca
dispara e a taxa de NC fica em zero - metade do produto fica muda. Para uma
demonstracao de classificacao pura, vale marcar uma classe como "a que nao
deveria estar aqui" (SKU trocado na linha), que e um problema industrial real e
mantem o sinaleiro vivo.

## De onde vem cada numero

Nenhum numero do guia foi escrito de memoria:

| Numero | Fonte |
|---|---|
| 270 fotos, 3 cenas, 4 sessoes de 40-60 | `backend/app/api/projetos.py` (metas do resumo) |
| classe abaixo de 15% das caixas gera alerta | mesmo arquivo |
| 3 minutos separam sessoes | `backend/app/services/importacao.py` |
| teclas do editor (1-9, setas, Delete, N, Esc, Ctrl+S) | `frontend/src/features/rotular/Rotular.tsx` |
| 10 / 5 / 6 pecas nas fixtures | `PLANO.md` §14 |
| meta de 500 ms e os 3064 ms medidos | `docs/burndown.md` (F5) |

## Revisao

O texto passou por um pre-mortem com um agente por capitulo mais um critico de
completude: 109 achados, 60 de gravidade alta. Foram aplicadas 31 correcoes,
incluindo tres erros factuais meus:

1. **"o site RECUSA se tudo vier da mesma cena"** - falso. Ele so recusa com
   MENOS DE 2 cenas, e o projeto precisa de 3. Duas cenas passam e mesmo assim
   estragam o resultado. O guia agora diz que quem garante as cenas e a equipe.
2. **"o site salva sozinho"** - a marcacao e gravada ao navegar com a seta ou
   com Ctrl+S, nao por tempo. A ultima foto de cada bloco voltaria em branco.
3. **"pule a foto" / "apague a foto"** - o editor nao tem pular nem apagar foto.
   A seta SALVA. A instrucao original gravaria foto com peca como foto vazia,
   que e o pior erro possivel de rotulagem.

Achados nao aplicados ficam registrados em `docs/decisoes.md`.
