"""Gera o site estatico: a vitrine e a pagina de resultados.

Por que existe. O Felipe queria analise e relatorio na nuvem. Mover o banco para
la parecia o caminho, mas custa caro no lugar errado: a inspecao grava cada peca
direto no banco, entao com o banco remoto uma queda de internet no meio de uma
sessao perde eventos - e o §14 manda ensaiar a banca com o Wi-Fi DESLIGADO.
Alem disso as imagens ficam no disco local de qualquer jeito, entao um painel na
nuvem mostraria numero sem a evidencia que o gerou.

Este script resolve o que ele queria de fato: os NUMEROS vao para a nuvem, o
sistema nao. Ele le o banco local (somente leitura), monta duas paginas HTML
estaticas e as grava em `site/`. A Netlify publica a pasta.

A diferenca honesta e que o resultado e uma FOTOGRAFIA, com data e hora de
geracao carimbadas, e nao um painel ao vivo. Para banca e para mostrar a
professor, e o que se quer.

    python scripts/publicar_site.py
    python scripts/publicar_site.py --incluir-demo   # inclui sessoes de demonstracao
"""

from __future__ import annotations

import html
import json
import sys
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "backend"))

from sqlalchemy import func, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.db import SessionLocal  # noqa: E402
from app.models.dataset import Dataset  # noqa: E402
from app.models.imagem import Anotacao, Imagem  # noqa: E402
from app.models.inspecao import Evento, OrigemInspecao, SessaoInspecao  # noqa: E402
from app.models.modelo import Avaliacao, Modelo  # noqa: E402
from app.models.projeto import Projeto  # noqa: E402
from app.models.sessao import SessaoCaptura  # noqa: E402
from app.models.treino import Treino  # noqa: E402

SAIDA = RAIZ / "site"


def esc(v: object) -> str:
    return html.escape(str(v))


# ------------------------------------------------------------------ coleta


def coletar(bd: Session, incluir_demo: bool) -> dict:
    """Le tudo o que as paginas mostram. Somente leitura, sem commit."""
    projetos = list(bd.scalars(select(Projeto).order_by(Projeto.id)).all())

    filtros = []
    if not incluir_demo:
        filtros.append(SessaoInspecao.origem != OrigemInspecao.demo)
    sessoes = list(bd.scalars(select(SessaoInspecao).where(*filtros)).all())
    ids = [s.id for s in sessoes]

    pareto: dict[str, int] = {}
    if ids:
        pareto = {
            nome or "sem classe": n
            for nome, n in bd.execute(
                select(Evento.classe_nome, func.count(Evento.uuid))
                .where(Evento.sessao_id.in_(ids), Evento.nao_conforme.is_(True))
                .group_by(Evento.classe_nome)
                .order_by(func.count(Evento.uuid).desc())
            ).all()
        }

    total_pecas = sum(s.total_pecas for s in sessoes)
    total_nc = sum(s.total_nc for s in sessoes)
    latencias = [s.latencia_decisao_p95_ms for s in sessoes if s.latencia_decisao_p95_ms]
    fps = [s.fps_min for s in sessoes if s.fps_min]

    por_projeto = []
    for p in projetos:
        imagens = bd.scalar(select(func.count(Imagem.id)).where(Imagem.projeto_id == p.id)) or 0
        caixas = (
            bd.scalar(
                select(func.count(Anotacao.id))
                .join(Imagem, Imagem.id == Anotacao.imagem_id)
                .where(Imagem.projeto_id == p.id)
            )
            or 0
        )
        capturas = list(
            bd.scalars(select(SessaoCaptura).where(SessaoCaptura.projeto_id == p.id)).all()
        )
        cenas = len({c.chave_cena for c in capturas}) if capturas else 0
        por_classe = Counter(
            nome
            for (nome,) in bd.execute(
                select(Evento.classe_nome).where(Evento.sessao_id.in_(ids or [-1]))
            ).all()
            if nome
        )
        por_projeto.append(
            {
                "nome": p.nome,
                "classes": [
                    {"nome": c.nome, "cor": c.cor, "eh_defeito": c.eh_defeito} for c in p.classes
                ],
                "imagens": imagens,
                "caixas": caixas,
                "sessoes_captura": len(capturas),
                "cenas": cenas,
                "eventos_por_classe": dict(por_classe),
            }
        )

    modelos = list(bd.scalars(select(Modelo).order_by(Modelo.id.desc())).all())
    avaliacoes = list(bd.scalars(select(Avaliacao).order_by(Avaliacao.id.desc())).all())
    treinos = list(bd.scalars(select(Treino).order_by(Treino.id.desc())).all())
    datasets = list(bd.scalars(select(Dataset).order_by(Dataset.id.desc())).all())

    return {
        "gerado_em": datetime.now(UTC).astimezone(),
        "incluir_demo": incluir_demo,
        "projetos": por_projeto,
        "inspecao": {
            "sessoes": len(sessoes),
            "pecas": total_pecas,
            "nc": total_nc,
            "taxa_nc": round(100 * total_nc / total_pecas, 2) if total_pecas else 0.0,
            "indeterminadas": sum(s.total_indeterminadas for s in sessoes),
            "sinais": sum(s.sinais_emitidos for s in sessoes),
            "sinais_falhos": sum(s.sinais_falhos for s in sessoes),
            "latencia_p95_pior": max(latencias) if latencias else None,
            "fps_min": min(fps) if fps else None,
            "pareto": pareto,
        },
        "modelos": [
            {
                "nome": m.nome,
                "versao": m.versao,
                "origem": m.origem.value,
                "metricas": m.metricas_json,
            }
            for m in modelos
        ],
        "avaliacoes": [
            {
                # Avaliacoes antigas vem como enum; as gravadas pelo worker, como texto.
                "particao": getattr(a.particao, "value", a.particao),
                "metricas": a.metricas_json,
                "por_classe": a.por_classe_json,
                "contaminado": a.contaminado,
                "conf_sugerida": a.conf_sugerida,
                "rigor": a.rigor_json,
            }
            for a in avaliacoes
        ],
        "treinos": [
            {
                "nome": t.nome,
                "status": t.status.value,
                "epochs": t.epochs,
                "melhor_epoca": t.melhor_epoca,
                "tempo_s": t.tempo_total_s,
                "comando": t.comando_equivalente,
            }
            for t in treinos
        ],
        "datasets": [
            {"nome": d.nome, "hash": d.hash_conteudo[:12], "limitacoes": d.limitacoes_json}
            for d in datasets
        ],
    }


# ------------------------------------------------------------------ HTML

CSS = """
:root{--canvas:#faf9f7;--superficie:#fff;--tinta:#14120f;--tinta-fraca:#5c5852;
--tinta-tenue:#8d8882;--filete:#e9e6e1;--filete-forte:#d3cfc8;--acento:#2874aa;
--acento-leve:#eef4f8;--acento-borda:#c3d8e7;--alerta:#a3261f;--alerta-leve:#fbebe9;
--alerta-borda:#f0cdc9}
*{box-sizing:border-box}
body{margin:0;background:var(--canvas);color:var(--tinta);
font-family:"Segoe UI",-apple-system,system-ui,sans-serif;font-size:15px;line-height:1.55}
.env{max-width:56rem;margin:0 auto;padding:3rem 1.5rem 5rem}
header{border-bottom:1px solid var(--filete);padding-bottom:1.5rem;margin-bottom:2.5rem}
.marca{font-size:1.15rem;font-weight:600;letter-spacing:-.01em}
.marca span{color:var(--acento)}
h1{font-size:2.1rem;line-height:1.15;letter-spacing:-.02em;margin:2rem 0 .6rem;font-weight:600}
h2{font-size:1.2rem;margin:2.5rem 0 .8rem;font-weight:600}
h3{font-size:.78rem;text-transform:uppercase;letter-spacing:.07em;color:var(--tinta-tenue);
margin:0 0 .7rem;font-weight:600}
p{margin:0 0 .9rem;max-width:44rem}
.sub{color:var(--tinta-fraca);font-size:1.05rem;max-width:40rem}
a{color:var(--acento)}
.cartao{background:var(--superficie);border:1px solid var(--filete);border-radius:4px;
padding:1.25rem;margin-bottom:1rem}
.grade{display:grid;gap:1rem;grid-template-columns:repeat(auto-fit,minmax(11rem,1fr))}
.kpi{font-family:ui-monospace,Consolas,monospace;font-size:1.75rem;margin:.2rem 0 0}
.kpi.alerta{color:var(--alerta)}
.rot{font-size:.78rem;color:var(--tinta-tenue)}
table{width:100%;border-collapse:collapse;font-size:.86rem;margin:.5rem 0 0}
th{text-align:left;font-size:.72rem;text-transform:uppercase;letter-spacing:.05em;
color:var(--tinta-tenue);border-bottom:1px solid var(--filete-forte);padding:.4rem .6rem .4rem 0}
td{padding:.5rem .6rem .5rem 0;border-bottom:1px solid var(--filete);vertical-align:top}
tr:last-child td{border-bottom:0}
.mono{font-family:ui-monospace,Consolas,monospace}
.aviso{background:var(--alerta-leve);border:1px solid var(--alerta-borda);color:var(--alerta);
padding:.8rem 1rem;border-radius:4px;font-size:.9rem;margin:0 0 1rem}
.nota{background:var(--acento-leve);border:1px solid var(--acento-borda);color:#1d5480;
padding:.8rem 1rem;border-radius:4px;font-size:.9rem;margin:0 0 1rem}
.barra{height:6px;background:var(--filete);border-radius:3px;overflow:hidden;margin-top:.25rem}
.barra>div{height:100%;background:var(--alerta)}
.tela{margin:0 0 1.5rem;border:1px solid var(--filete);border-radius:4px;overflow:hidden;
background:var(--superficie)}
.tela img{display:block;width:100%;height:auto;border-bottom:1px solid var(--filete)}
.tela figcaption{padding:.7rem .9rem;font-size:.85rem;color:var(--tinta-fraca)}
.tela figcaption b{color:var(--tinta)}
.chip{display:inline-block;font-size:.75rem;padding:.15rem .5rem;border-radius:3px;
border:1px solid var(--filete-forte);color:var(--tinta-fraca);margin:0 .3rem .3rem 0}
footer{margin-top:4rem;padding-top:1.5rem;border-top:1px solid var(--filete);
font-size:.8rem;color:var(--tinta-tenue)}
@media(prefers-color-scheme:dark){
:root{--canvas:#14120f;--superficie:#1c1a17;--tinta:#f5f3ef;--tinta-fraca:#b8b2a9;
--tinta-tenue:#8d8882;--filete:#2c2926;--filete-forte:#413d38;--acento:#6aa8d8;
--acento-leve:#1a2733;--acento-borda:#2f4a5f;--alerta:#e08b83;--alerta-leve:#2b1a18;
--alerta-borda:#4a2a26}}
"""


def pagina(titulo: str, corpo: str, gerado: datetime) -> str:
    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(titulo)}</title><style>{CSS}</style></head><body><div class="env">
<header><div class="marca">Visão<span>Comp</span></div></header>
{corpo}
<footer>
Gerado em {gerado:%d/%m/%Y às %H:%M}. Esta página é uma fotografia dos dados —
ela não consulta o sistema ao vivo.<br>
Código aberto em <a href="https://github.com/lipefurlan/VisaoComp">github.com/lipefurlan/VisaoComp</a>.
</footer></div></body></html>
"""


def _chips(classes: list[dict]) -> str:
    """Fora da f-string: o Python 3.11 nao aceita aspas do mesmo tipo aninhadas
    dentro dela (isso so vale da 3.12 em diante)."""
    return "".join(f'<span class="chip">{esc(c["nome"])}</span>' for c in classes) or "—"


def _linha_projeto(x: dict) -> str:
    return (
        f"<tr><td>{esc(x['nome'])}</td><td>{_chips(x['classes'])}</td>"
        f'<td class="mono">{x["imagens"]}</td><td class="mono">{x["caixas"]}</td>'
        f'<td class="mono">{x["sessoes_captura"]}</td></tr>'
    )


def _linha_treino(t: dict) -> str:
    tempo = f"{t['tempo_s']:.0f} s" if t["tempo_s"] else "—"
    return (
        f"<tr><td>{esc(t['nome'])}</td><td>{esc(t['status'])}</td>"
        f'<td class="mono">{t["epochs"]}</td>'
        f'<td class="mono">{t["melhor_epoca"] or "—"}</td>'
        f'<td class="mono">{tempo}</td></tr>'
    )


TELAS = [
    ("inspecao", "Inspeção ao vivo", "Contagem por peça, sinaleiro e o tempo de resposta medido."),
    (
        "dashboard",
        "Dashboard",
        "Taxa de não conformidade, Pareto por classe e latência contra a meta.",
    ),
    ("rotular", "Rotular", "Editor de caixas com atalhos de teclado e salvamento ao navegar."),
    ("treinos", "Treinos", "Progresso por época e o comando yolo equivalente registrado."),
    ("modelos", "Modelos", "Métricas por classe, com selo quando o número está contaminado."),
    (
        "configuracoes",
        "Configurações",
        "Projeto, classes, câmeras, linhas, regras, usuários e licença.",
    ),
]


def _galeria() -> str:
    """So entra tela cujo PNG existe: pagina prometendo imagem quebrada e pior
    que pagina sem imagem."""
    itens = []
    for arq, titulo, texto in TELAS:
        if not (SAIDA / "telas" / f"{arq}.png").exists():
            continue
        itens.append(
            f'<figure class="tela"><img src="telas/{arq}.png" alt="Tela {esc(titulo)}" '
            f'loading="lazy"><figcaption><b>{esc(titulo)}</b><br>{esc(texto)}</figcaption>'
            f"</figure>"
        )
    return "".join(itens) or "<p>Capturas não geradas ainda.</p>"


def vitrine(d: dict) -> str:
    p = d["projetos"]
    galeria = _galeria()
    # O botao so existe quando ha tunel aberto. Vitrine prometendo "entrar" e
    # entregando erro e pior que vitrine sem botao.
    convite = (
        f'<div class="nota" style="margin-top:1.5rem"><b>A plataforma está no ar agora.</b> '
        f'<a href="{esc(d["tunel"])}">Abrir</a> — ou aponte a câmera no QR code da '
        f"apresentação para criar seu acesso. O endereço vale enquanto a demonstração "
        f"estiver acontecendo.</div>"
        if d.get("tunel")
        else ""
    )
    total_img = sum(x["imagens"] for x in p)
    total_cx = sum(x["caixas"] for x in p)
    dominios = ", ".join(x["nome"] for x in p) or "—"

    return f"""
<h1>Inspeção de qualidade por visão computacional</h1>
<p class="sub">Uma plataforma onde você define o que quer detectar, fotografa, marca as
peças, treina o modelo e inspeciona ao vivo — tudo pela tela, sem escrever código.</p>

<h2>O que ela faz</h2>
<div class="grade">
  <div class="cartao"><h3>Coleta</h3><p>Envio de fotos pelo navegador, sessões de captura
  e um guia que impede a base de nascer torta.</p></div>
  <div class="cartao"><h3>Rotulagem</h3><p>Editor de caixas com atalhos de teclado e
  salvamento automático ao navegar.</p></div>
  <div class="cartao"><h3>Treino</h3><p>YOLO11 em subprocesso, com progresso por época e o
  comando equivalente registrado.</p></div>
  <div class="cartao"><h3>Avaliação</h3><p>Métricas por classe, matriz de confusão, e recusa
  de apresentar número medido em foto que o modelo já viu.</p></div>
  <div class="cartao"><h3>Inspeção</h3><p>Contagem por peça, sinaleiro e webhook, com dois
  tempos de resposta medidos.</p></div>
  <div class="cartao"><h3>Gestão</h3><p>Painel de não conformidade, histórico e exportação
  que abre no Excel.</p></div>
</div>

{convite}

<h2>As telas</h2>
<p>Capturas do sistema rodando, com os dados que estão no banco. Não são maquete:
saem da instalação real a cada publicação.</p>
{galeria}

<h2>Não é um detector de uma coisa só</h2>
<p>As classes são do projeto, definidas por quem usa. O mesmo sistema serve para achar
defeito numa peça, separar variedades de um produto ou reconhecer um objeto diferente —
sem tocar no código. Os projetos abaixo existem no banco e usam domínios distintos.</p>
<div class="cartao">
  <h3>Projetos</h3>
  <table><thead><tr><th>Projeto</th><th>Classes</th><th>Fotos</th><th>Caixas</th>
  <th>Sessões</th></tr></thead><tbody>
  {"".join(_linha_projeto(x) for x in p) or '<tr><td colspan="5">Nenhum projeto ainda.</td></tr>'}
  </tbody></table>
</div>

<h2>Onde o sistema roda</h2>
<p>O modelo roda numa placa de vídeo local, a câmera é USB e o banco é um arquivo em disco.
Nada de inferência acontece na nuvem — não por escolha estética, mas porque treino precisa
de GPU e inspeção precisa da câmera. Esta página é a única parte hospedada.</p>

<div class="nota">
Hoje: <b>{total_img}</b> fotos e <b>{total_cx}</b> caixas marcadas em
<b>{len(p)}</b> projeto(s) — {esc(dominios)}.
Números completos em <a href="resultados/">resultados</a>.
</div>
"""


def resultados(d: dict) -> str:
    i = d["inspecao"]
    maior = max(i["pareto"].values()) if i["pareto"] else 1

    def bloco_pareto() -> str:
        if not i["pareto"]:
            return "<p>Nenhuma não conformidade registrada no período.</p>"
        return "".join(
            f'<div style="margin-bottom:.6rem"><div style="display:flex;'
            f'justify-content:space-between;font-size:.85rem">'
            f"<span>{esc(n)}</span><span class=mono>{v}</span></div>"
            f'<div class=barra><div style="width:{100 * v / maior:.0f}%"></div></div></div>'
            for n, v in i["pareto"].items()
        )

    latencia = f"{i['latencia_p95_pior'] / 1000:.1f} s" if i["latencia_p95_pior"] else "—"
    aviso_latencia = ""
    if i["latencia_p95_pior"] and i["latencia_p95_pior"] > 500:
        aviso_latencia = (
            '<div class="aviso"><b>Acima da meta de 500 ms.</b> Esta medida vai do primeiro '
            "quadro em que a peça aparece até o sinal sair, então inclui o tempo que ela ficou "
            "em cena. O valor atual vem de vídeo de bancada, onde a peça fica parada — precisa "
            "ser medido no rig antes de virar número de monografia.</div>"
        )

    aval = ""
    if d["avaliacoes"]:
        linhas = []
        for a in d["avaliacoes"][:5]:
            m = a["metricas"] or {}
            selo = (
                ' <span class=chip style="color:var(--alerta);border-color:var(--alerta-borda)">'
                "número contaminado</span>"
                if a["contaminado"]
                else ""
            )
            linhas.append(
                f"<tr><td>{esc(a['particao'])}{selo}</td>"
                f"<td class=mono>{esc(round(m.get('mAP50', 0), 4)) if m else '—'}</td>"
                f"<td class=mono>{esc(round(m.get('mAP50-95', 0), 4)) if m else '—'}</td>"
                f"<td class=mono>{esc(a['conf_sugerida'] or '—')}</td></tr>"
            )
        aval = (
            "<div class=cartao><h3>Avaliações</h3><table><thead><tr><th>Partição</th>"
            "<th>mAP50</th><th>mAP50-95</th><th>conf. sugerida</th></tr></thead><tbody>"
            + "".join(linhas)
            + "</tbody></table><p style='font-size:.8rem;color:var(--tinta-tenue);"
            "margin-top:.7rem'>O selo de contaminação aparece quando a métrica foi medida em "
            "fotos que o modelo viu treinando. O sistema marca em vez de esconder.</p></div>"
        )

    limitacoes = ""
    todas = [lim for ds in d["datasets"] for lim in ds["limitacoes"]]
    if todas:
        limitacoes = (
            "<div class=cartao><h3>Limitações declaradas</h3><ul>"
            + "".join(f"<li>{esc(x)}</li>" for x in dict.fromkeys(todas))
            + "</ul></div>"
        )

    nota_demo = (
        "Inclui sessões de demonstração."
        if d["incluir_demo"]
        else "Sessões de demonstração ficam de fora."
    )
    vazio_treinos = '<tr><td colspan="5">Nenhum treino ainda.</td></tr>'
    linhas_treino = "".join(_linha_treino(t) for t in d["treinos"][:8]) or vazio_treinos

    return f"""
<h1>Resultados</h1>
<p class="sub">Os números que o sistema produziu, exportados do banco.
{nota_demo}</p>

<h2>Inspeção</h2>
<div class="grade">
  <div class="cartao"><span class=rot>peças inspecionadas</span>
    <p class="kpi">{i["pecas"]}</p></div>
  <div class="cartao"><span class=rot>não conformes</span>
    <p class="kpi {"alerta" if i["nc"] else ""}">{i["nc"]}</p></div>
  <div class="cartao"><span class=rot>taxa de NC</span>
    <p class="kpi">{i["taxa_nc"]:.2f}%</p></div>
  <div class="cartao"><span class=rot>sessões</span>
    <p class="kpi">{i["sessoes"]}</p></div>
</div>

<div class="grade" style="margin-top:1rem">
  <div class="cartao"><h3>Pareto por classe</h3>{bloco_pareto()}</div>
  <div class="cartao"><h3>Desempenho</h3>
    <table><tbody>
    <tr><td>tempo de resposta (p95)</td><td class=mono>{latencia}</td></tr>
    <tr><td>FPS mínimo</td><td class=mono>{i["fps_min"] or "—"}</td></tr>
    <tr><td>sinais emitidos</td><td class=mono>{i["sinais"]}</td></tr>
    <tr><td>sinais que falharam</td><td class=mono>{i["sinais_falhos"]}</td></tr>
    <tr><td>indeterminadas</td><td class=mono>{i["indeterminadas"]}</td></tr>
    </tbody></table></div>
</div>
{aviso_latencia}

<h2>Modelos e treino</h2>
{aval}
<div class=cartao><h3>Treinos</h3><table><thead><tr><th>Run</th><th>Status</th>
<th>Épocas</th><th>Melhor</th><th>Tempo</th></tr></thead><tbody>
{linhas_treino}
</tbody></table></div>
{limitacoes}

<p style="margin-top:2rem"><a href="../">← voltar</a></p>
"""


def _tunel_do_argv() -> str:
    """`--tunel <url>`: o endereco publico do dia, para o botao da vitrine.

    O tunel sorteia um endereco novo a cada abertura, entao ele nao pode ser
    fixo no codigo. Sem o argumento, o botao simplesmente nao aparece - e a
    vitrine continua valendo sozinha, que e o ponto do caminho escolhido.
    """
    if "--tunel" not in sys.argv:
        return ""
    i = sys.argv.index("--tunel")
    url = sys.argv[i + 1].strip().rstrip("/") if i + 1 < len(sys.argv) else ""
    if url and not url.startswith("https://"):
        raise SystemExit("o tunel precisa ser https: o navegador so libera camera em HTTPS")
    return url


def _escrever_redirects(tunel: str) -> None:
    """Liga ou desliga o encaminhamento do dominio para a plataforma.

    COM tunel: quem abre `detecta.felipefurlan.com.br` cai na plataforma, com o
    menu e tudo. A vitrine continua alcancavel em `/sobre`.

    SEM tunel: so a regra do `/banca`, e o dominio mostra a vitrine. E isso que evita o
    endereco do TCC dar erro nos 99% do tempo em que a maquina esta desligada.

    E redirecionamento (302), nao proxy. A diferenca importa: no proxy a Netlify
    fica no meio e corta a resposta em 26 s, o que mataria o video da inspecao e
    o HUD por SSE. No redirecionamento o navegador passa a falar direto com o
    tunel, e a Netlify sai do caminho.

    302 e nao 301: o 301 fica gravado no navegador e continuaria mandando para
    um tunel morto depois que ele fechasse.

    `/banca` e o link impresso no QR do slide, entao ele existe SEMPRE: com
    tunel vai para a ponte (`/api/ponte`, que so emite convite com a
    demonstracao aberta); sem tunel cai na vitrine. Um QR de slide que da 404
    no dia seguinte a banca seria o pior dos dois mundos.
    """
    arquivo = SAIDA / "_redirects"
    if not tunel:
        regras = [
            "# Gerado por scripts/publicar_site.py (sem tunel). Nao editar a mao.",
            "/banca    /                302",
            "",
        ]
        arquivo.write_text("\n".join(regras), encoding="utf-8")
        return
    regras = [
        "# Gerado por scripts/publicar_site.py --tunel. Nao editar a mao.",
        f"/banca    {tunel}/api/ponte  302!",
        "/sobre    /index.html      200",
        f"/         {tunel}/         302!",
        f"/app/*    {tunel}/:splat   302!",
        "",
    ]
    arquivo.write_text("\n".join(regras), encoding="utf-8")


def main() -> None:
    incluir_demo = "--incluir-demo" in sys.argv
    tunel = _tunel_do_argv()
    with SessionLocal() as bd:
        dados = coletar(bd, incluir_demo)
    dados["tunel"] = tunel

    (SAIDA / "resultados").mkdir(parents=True, exist_ok=True)
    (SAIDA / "index.html").write_text(
        pagina("VisãoComp — inspeção por visão computacional", vitrine(dados), dados["gerado_em"]),
        encoding="utf-8",
    )
    (SAIDA / "resultados" / "index.html").write_text(
        pagina("VisãoComp — resultados", resultados(dados), dados["gerado_em"]),
        encoding="utf-8",
    )
    # O JSON fica junto: quem quiser conferir a conta nao depende de ler o HTML.
    (SAIDA / "resultados" / "dados.json").write_text(
        json.dumps(dados, ensure_ascii=False, indent=1, default=str), encoding="utf-8"
    )

    _escrever_redirects(dados.get("tunel", ""))

    print(f"site gerado em {SAIDA}")
    print(f"  projetos: {len(dados['projetos'])} | sessoes: {dados['inspecao']['sessoes']}")
    print(f"  pecas: {dados['inspecao']['pecas']} | nao conformes: {dados['inspecao']['nc']}")


if __name__ == "__main__":
    main()
