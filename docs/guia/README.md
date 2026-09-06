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
