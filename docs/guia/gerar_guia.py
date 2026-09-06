"""Monta o guia impresso da equipe a partir do JSON dos capitulos.

Saida: HTML pronto para o `--print-to-pdf` do Chrome. Paleta identica a da
plataforma (frontend/src/estilo/tokens.css) para o papel e a tela se lerem
como a mesma casa.
"""

from __future__ import annotations

import html
import json
import sys
from pathlib import Path

CSS = """
@page { size: A4; margin: 16mm 15mm 15mm 15mm; }

:root {
  --canvas: #faf9f7;
  --superficie: #ffffff;
  --tinta: #14120f;
  --tinta-fraca: #5c5852;
  --tinta-tenue: #8d8882;
  --filete: #e9e6e1;
  --filete-forte: #d3cfc8;
  --acento: #2874aa;
  --acento-leve: #eef4f8;
  --acento-borda: #c3d8e7;
  --alerta: #a3261f;
  --alerta-leve: #fbebe9;
  --alerta-borda: #f0cdc9;
}

* { box-sizing: border-box; }

body {
  margin: 0;
  background: #fff;
  color: var(--tinta);
  font-family: "Segoe UI", -apple-system, system-ui, sans-serif;
  font-size: 10.2pt;
  line-height: 1.5;
  -webkit-print-color-adjust: exact;
  print-color-adjust: exact;
}

/* ---------------------------------------------------------------- capa */

.capa {
  page-break-after: always;
  display: flex;
  flex-direction: column;
  min-height: 250mm;
}

.marca { font-size: 17pt; font-weight: 600; letter-spacing: -0.01em; }
.marca span { color: var(--acento); }

.capa h1 {
  margin: 46mm 0 0;
  font-size: 30pt;
  line-height: 1.1;
  font-weight: 600;
  letter-spacing: -0.02em;
  max-width: 15cm;
}

.capa .sub {
  margin-top: 5mm;
  font-size: 12pt;
  color: var(--tinta-fraca);
  max-width: 13cm;
  line-height: 1.45;
}

.capa .rodape {
  margin-top: auto;
  border-top: 1px solid var(--filete);
  padding-top: 4mm;
  font-size: 8.6pt;
  color: var(--tinta-tenue);
}

.capa .rodape b { color: var(--tinta-fraca); font-weight: 600; }

/* ---------------------------------------------------------------- sumario */

.sumario { page-break-after: always; }

.sumario ol { margin: 6mm 0 0; padding: 0; list-style: none; counter-reset: cap; }

.sumario li {
  counter-increment: cap;
  display: flex;
  gap: 4mm;
  padding: 2.6mm 0;
  border-bottom: 1px solid var(--filete);
  align-items: baseline;
}

.sumario li::before {
  content: counter(cap);
  font-variant-numeric: tabular-nums;
  color: var(--acento);
  font-weight: 600;
  min-width: 6mm;
}

.sumario .t { font-weight: 600; }
.sumario .d { color: var(--tinta-tenue); font-size: 9pt; display: block; font-weight: 400; }

/* ---------------------------------------------------------------- capitulo */

.cap { page-break-before: always; }

.corrente {
  font-size: 7.6pt;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--tinta-tenue);
  border-bottom: 1px solid var(--filete);
  padding-bottom: 2mm;
  margin-bottom: 6mm;
}

.cap h2 {
  margin: 0;
  font-size: 19pt;
  font-weight: 600;
  letter-spacing: -0.015em;
  line-height: 1.15;
}

.cap .sub {
  margin: 2mm 0 7mm;
  color: var(--tinta-fraca);
  font-size: 10.6pt;
  line-height: 1.45;
}

h3 {
  margin: 7mm 0 2.5mm;
  font-size: 11pt;
  font-weight: 600;
  page-break-after: avoid;
}

p { margin: 0 0 3mm; }

ul, ol { margin: 0 0 3.5mm; padding-left: 5.5mm; }
li { margin-bottom: 1.6mm; }

ol.passos { counter-reset: passo; list-style: none; padding-left: 0; }

ol.passos > li {
  counter-increment: passo;
  position: relative;
  padding-left: 8mm;
  margin-bottom: 2.6mm;
}

ol.passos > li::before {
  content: counter(passo);
  position: absolute;
  left: 0;
  top: 0.2mm;
  width: 5.2mm;
  height: 5.2mm;
  border-radius: 50%;
  background: var(--acento-leve);
  border: 1px solid var(--acento-borda);
  color: var(--acento);
  font-size: 7.6pt;
  font-weight: 600;
  display: flex;
  align-items: center;
  justify-content: center;
}

/* ---------------------------------------------------------------- tabela */

table {
  width: 100%;
  border-collapse: collapse;
  margin: 0 0 4mm;
  font-size: 8.9pt;
  page-break-inside: avoid;
}

th {
  text-align: left;
  font-weight: 600;
  font-size: 7.8pt;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--tinta-tenue);
  border-bottom: 1px solid var(--filete-forte);
  padding: 1.8mm 2.5mm 1.8mm 0;
  vertical-align: bottom;
}

td {
  padding: 2mm 2.5mm 2mm 0;
  border-bottom: 1px solid var(--filete);
  vertical-align: top;
  line-height: 1.4;
}

tr:last-child td { border-bottom: 0; }

/* ---------------------------------------------------------------- caixas */

.checklist { list-style: none; padding-left: 0; }

.checklist li {
  padding-left: 7mm;
  position: relative;
  margin-bottom: 2.2mm;
}

.checklist li::before {
  content: "";
  position: absolute;
  left: 0;
  top: 0.9mm;
  width: 3.6mm;
  height: 3.6mm;
  border: 1.2px solid var(--filete-forte);
  border-radius: 0.7mm;
}

.aviso, .nota {
  padding: 3mm 3.5mm;
  margin: 0 0 4mm;
  border-radius: 1mm;
  page-break-inside: avoid;
  font-size: 9.5pt;
  line-height: 1.45;
}

.aviso {
  background: var(--alerta-leve);
  border: 1px solid var(--alerta-borda);
  color: var(--alerta);
}

.nota {
  background: var(--acento-leve);
  border: 1px solid var(--acento-borda);
  color: #1d5480;
}

.aviso b, .nota b { font-weight: 600; }

.rot {
  font-size: 7.4pt;
  text-transform: uppercase;
  letter-spacing: 0.07em;
  font-weight: 600;
  display: block;
  margin-bottom: 1.4mm;
  opacity: 0.85;
}

/* ---------------------------------------------------------------- anexos */

.anexo { page-break-before: always; }

.ficha {
  border: 1px solid var(--filete-forte);
  border-radius: 1.5mm;
  padding: 4mm;
  margin-bottom: 5mm;
  page-break-inside: avoid;
}

.ficha h3 { margin-top: 0; }

.linha-preencher {
  display: flex;
  gap: 3mm;
  margin-bottom: 3mm;
  font-size: 9pt;
  align-items: baseline;
}

.linha-preencher .r { color: var(--tinta-tenue); white-space: nowrap; }
.linha-preencher .v { flex: 1; border-bottom: 1px dotted var(--filete-forte); min-height: 4.5mm; }

table.preencher td { height: 7mm; border-bottom: 1px solid var(--filete); }
table.preencher td.vazia { background: #fdfdfc; }

code {
  font-family: Consolas, "Cascadia Mono", monospace;
  font-size: 9pt;
  background: var(--canvas);
  border: 1px solid var(--filete);
  border-radius: 0.8mm;
  padding: 0.3mm 1.2mm;
}
"""


def esc(texto: str) -> str:
    """Escapa o texto e converte `assim` em <code>assim</code>.

    Uma crase solta (numero impar de crases) fica literal: o ultimo pedaco nunca
    vira codigo, senao um acento perdido no texto abriria uma tag que nao fecha.
    """
    partes = html.escape(texto or "").split("`")
    if len(partes) < 3:
        return partes[0] if len(partes) == 1 else "`".join(partes)
    fechados = len(partes) - 1 - (len(partes) - 1) % 2
    montado = partes[0]
    for i, parte in enumerate(partes[1:], start=1):
        if i <= fechados and i % 2 == 1:
            montado += f"<code>{parte}</code>"
        elif i <= fechados:
            montado += parte
        else:
            montado += "`" + parte
    return montado


def bloco_html(b: dict) -> str:
    tipo = b.get("tipo", "paragrafo")
    titulo = b.get("titulo") or ""
    cabeca = f"<h3>{esc(titulo)}</h3>" if titulo else ""
    itens = b.get("itens") or []

    if tipo == "paragrafo":
        return cabeca + f"<p>{esc(b.get('texto', ''))}</p>"

    if tipo == "lista":
        li = "".join(f"<li>{esc(i)}</li>" for i in itens)
        return cabeca + f"<ul>{li}</ul>"

    if tipo == "passos":
        li = "".join(f"<li>{esc(i)}</li>" for i in itens)
        return cabeca + f'<ol class="passos">{li}</ol>'

    if tipo == "checklist":
        li = "".join(f"<li>{esc(i)}</li>" for i in itens)
        return cabeca + f'<ul class="checklist">{li}</ul>'

    if tipo == "tabela":
        colunas = b.get("colunas") or []
        linhas = b.get("linhas") or []
        th = "".join(f"<th>{esc(c)}</th>" for c in colunas)
        tr = "".join(
            "<tr>" + "".join(f"<td>{esc(str(c))}</td>" for c in linha) + "</tr>"
            for linha in linhas
        )
        return cabeca + f"<table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table>"

    if tipo in ("aviso", "nota"):
        rot = f'<span class="rot">{esc(titulo)}</span>' if titulo else ""
        return f'<div class="{tipo}">{rot}{esc(b.get("texto", ""))}</div>'

    return cabeca + f"<p>{esc(b.get('texto', ''))}</p>"


def montar(dados: dict) -> str:
    capitulos = dados["capitulos"]
    # Cabecalho corrente de cada pagina. Vem dos dados porque este gerador
    # serve mais de um documento; deixar "Guia da equipe" fixo carimbava o
    # PDF de custos com o nome do outro.
    corrente = esc(dados.get("corrente") or dados["titulo"]) + " &middot; Visão<span></span>Comp"
    corrente = corrente.replace("<span></span>", "")

    sumario = "".join(
        f'<li><span><span class="t">{esc(c["titulo"])}</span>'
        f'<span class="d">{esc(c["subtitulo"])}</span></span></li>'
        for c in capitulos
    )

    corpo = ""
    for c in capitulos:
        blocos = "".join(bloco_html(b) for b in c["blocos"])
        corpo += (
            f'<section class="cap">'
            f'<div class="corrente">{corrente}</div>'
            f'<h2>{esc(c["titulo"])}</h2>'
            f'<p class="sub">{esc(c["subtitulo"])}</p>'
            f"{blocos}</section>"
        )

    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<title>{esc(dados["titulo"])} - VisãoComp</title>
<style>{CSS}</style></head><body>

<section class="capa">
  <div class="marca">Visão<span>Comp</span></div>
  <h1>{esc(dados["titulo"])}</h1>
  <p class="sub">{esc(dados["subtitulo"])}</p>
  <div class="rodape">{dados["rodape"]}</div>
</section>

<section class="sumario">
  <div class="corrente">{corrente}</div>
  <h2 style="margin:0;font-size:19pt;font-weight:600;">O que tem aqui dentro</h2>
  <ol>{sumario}</ol>
  {dados.get("apos_sumario", "")}
</section>

{corpo}
{dados.get("anexos", "")}
</body></html>
"""


if __name__ == "__main__":
    entrada = Path(sys.argv[1])
    saida = Path(sys.argv[2])
    saida.write_text(montar(json.loads(entrada.read_text(encoding="utf-8"))), encoding="utf-8")
    print(f"html gerado: {saida} ({saida.stat().st_size} bytes)")
