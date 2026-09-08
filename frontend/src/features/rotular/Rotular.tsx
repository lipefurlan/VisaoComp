import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { ErroApi } from "@/api/client";
import { Alerta, Pagina, Vazio } from "@/components/ui";
import { urlArquivo, usarImagens, usarProjeto, usarProjetos } from "@/features/imagens/api";
import { Editor, type Caixa } from "@/features/rotular/Editor";
import { usarAnotacoes, usarSalvarAnotacoes } from "@/features/rotular/api";
import { usarProjetoAtivo } from "@/features/imagens/selecao";

export function Rotular() {
  const { data: projetos } = usarProjetos();
  const projetoId = usarProjetoAtivo();
  const { data: projeto } = usarProjeto(projetoId);
  const { data: pagina } = usarImagens(projetoId, { pagina: 1 });

  const imagens = useMemo(() => pagina?.itens ?? [], [pagina]);
  const [indice, setIndice] = useState(0);
  const atual = imagens[indice];

  const { data: anotacoes } = usarAnotacoes(atual?.id);
  const salvar = usarSalvarAnotacoes();

  const [caixas, setCaixas] = useState<Caixa[]>([]);
  const [semObjetos, setSemObjetos] = useState(false);
  const [selecionada, setSelecionada] = useState<string | null>(null);
  const [classeAtiva, setClasseAtiva] = useState<number>();
  const [sujo, setSujo] = useState(false);
  const areaRef = useRef<HTMLDivElement>(null);
  const [largura, setLargura] = useState(720);

  const classes = projeto?.classes ?? [];
  const ativa = classeAtiva ?? classes[0]?.id;

  // Estado da imagem que acabou de carregar. `sujo` volta a false porque isto
  // e o estado do servidor, nao uma edicao do usuario.
  useEffect(() => {
    if (!anotacoes) return;
    setCaixas(
      anotacoes.caixas.map((c, n) => ({
        chave: `bd-${c.id ?? n}`,
        classe_id: c.classe_id,
        x1: c.x1,
        y1: c.y1,
        x2: c.x2,
        y2: c.y2,
      })),
    );
    setSemObjetos(anotacoes.sem_objetos);
    setSelecionada(null);
    setSujo(false);
  }, [anotacoes]);

  useEffect(() => {
    const medir = () => setLargura(areaRef.current?.clientWidth ?? 720);
    medir();
    window.addEventListener("resize", medir);
    return () => window.removeEventListener("resize", medir);
  }, []);

  const gravar = useCallback(() => {
    if (!atual) return;
    salvar.mutate({
      imagemId: atual.id,
      caixas: caixas.map(({ classe_id, x1, y1, x2, y2 }) => ({ classe_id, x1, y1, x2, y2 })),
      sem_objetos: semObjetos && caixas.length === 0,
    });
    setSujo(false);
  }, [atual, caixas, semObjetos, salvar]);

  const irPara = useCallback(
    (proximo: number) => {
      if (proximo < 0 || proximo >= imagens.length) return;
      // Auto-salva ao navegar: perder rotulo por trocar de imagem sem querer e
      // o jeito mais rapido de fazer alguem desistir da ferramenta.
      if (sujo) gravar();
      setIndice(proximo);
    },
    [imagens.length, sujo, gravar],
  );

  const alterar = useCallback((novas: Caixa[]) => {
    setCaixas(novas);
    setSemObjetos(false);
    setSujo(true);
  }, []);

  useEffect(() => {
    function aoTeclar(evento: KeyboardEvent) {
      const alvo = evento.target as HTMLElement;
      if (alvo.tagName === "INPUT" || alvo.tagName === "SELECT" || alvo.isContentEditable) return;

      if ((evento.ctrlKey || evento.metaKey) && evento.key.toLowerCase() === "s") {
        evento.preventDefault();
        gravar();
        return;
      }
      if (evento.key === "ArrowRight") return irPara(indice + 1);
      if (evento.key === "ArrowLeft") return irPara(indice - 1);
      if (evento.key === "Escape") return setSelecionada(null);
      if (evento.key === "Delete" || evento.key === "Backspace") {
        if (!selecionada) return;
        evento.preventDefault();
        alterar(caixas.filter((c) => c.chave !== selecionada));
        setSelecionada(null);
        return;
      }
      if (evento.key.toLowerCase() === "n") {
        setCaixas([]);
        setSemObjetos(true);
        setSujo(true);
        return;
      }
      const numero = Number(evento.key);
      if (numero >= 1 && numero <= 9 && classes[numero - 1]) {
        const id = classes[numero - 1].id;
        setClasseAtiva(id);
        if (selecionada) {
          alterar(caixas.map((c) => (c.chave === selecionada ? { ...c, classe_id: id } : c)));
        }
      }
    }
    window.addEventListener("keydown", aoTeclar);
    return () => window.removeEventListener("keydown", aoTeclar);
  }, [indice, selecionada, caixas, classes, irPara, gravar, alterar]);

  if (!projetos?.length || !imagens.length) {
    return (
      <Pagina titulo="Rotular">
        <Vazio>
          Importe imagens em “Imagens” antes de rotular. Cada caixa desenhada aqui vira uma linha
          no arquivo YOLO que o treino consome.
        </Vazio>
      </Pagina>
    );
  }

  if (!classes.length) {
    return (
      <Pagina titulo="Rotular">
        <Vazio>
          Este projeto ainda não tem classes. Elas nascem do <code>classes.txt</code> na
          importação, ou podem ser criadas pela API.
        </Vazio>
      </Pagina>
    );
  }

  return (
    <Pagina
      titulo="Rotular"
      descricao={`${indice + 1} de ${imagens.length} · ${atual?.nome_original ?? ""}`}
    >
      <div className="mt-6 grid gap-4 lg:grid-cols-[minmax(0,1fr)_220px]">
        <div ref={areaRef} className="min-w-0">
          {atual && pagina && anotacoes && (
            <Editor
              src={urlArquivo(atual.arquivo, pagina.ticket)}
              largura={anotacoes.largura}
              altura={anotacoes.altura}
              classes={classes}
              caixas={caixas}
              classeAtiva={ativa ?? classes[0].id}
              selecionada={selecionada}
              aoSelecionar={setSelecionada}
              aoMudarCaixas={alterar}
              larguraDisponivel={largura}
            />
          )}

          <div className="mt-3 flex flex-wrap items-center gap-3">
            <button
              onClick={() => irPara(indice - 1)}
              disabled={indice === 0}
              className="rounded border border-filete-forte px-3 py-1.5 text-sm text-tinta-fraca disabled:opacity-40"
            >
              ← Anterior
            </button>
            <button
              onClick={() => irPara(indice + 1)}
              disabled={indice >= imagens.length - 1}
              className="rounded border border-filete-forte px-3 py-1.5 text-sm text-tinta-fraca disabled:opacity-40"
            >
              Próxima →
            </button>
            <button
              onClick={gravar}
              disabled={salvar.isPending}
              className="rounded bg-acento px-4 py-1.5 text-sm font-medium text-canvas disabled:opacity-40"
            >
              {salvar.isPending ? "Salvando…" : "Salvar"}
            </button>
            {sujo && <span className="text-xs text-tinta-tenue">alterações não salvas</span>}
          </div>

          {salvar.error && (
            <div className="mt-3">
              <Alerta>
                {salvar.error instanceof ErroApi ? salvar.error.message : "Falha ao salvar."}
              </Alerta>
            </div>
          )}
        </div>

        <aside className="space-y-4">
          <div className="rounded border border-filete bg-superficie p-3">
            <p className="text-[11px] font-medium uppercase tracking-wide text-tinta-tenue">
              Classes
            </p>
            <ul className="mt-2 space-y-1">
              {classes.map((c, n) => (
                <li key={c.id}>
                  <button
                    onClick={() => {
                      setClasseAtiva(c.id);
                      if (selecionada) {
                        alterar(
                          caixas.map((k) =>
                            k.chave === selecionada ? { ...k, classe_id: c.id } : k,
                          ),
                        );
                      }
                    }}
                    className={`flex w-full items-center gap-2 rounded px-2 py-1.5 text-left text-xs ${
                      ativa === c.id ? "bg-acento-leve text-acento" : "text-tinta-fraca"
                    }`}
                  >
                    <span
                      className="h-2.5 w-2.5 shrink-0 rounded"
                      style={{ background: c.cor }}
                      aria-hidden
                    />
                    <span className="flex-1 truncate">{c.nome}</span>
                    <span className="text-tinta-tenue">{n + 1}</span>
                  </button>
                </li>
              ))}
            </ul>
          </div>

          <label className="flex items-start gap-2 rounded border border-filete bg-superficie p-3 text-xs text-tinta-fraca">
            <input
              type="checkbox"
              checked={semObjetos}
              onChange={(e) => {
                setSemObjetos(e.target.checked);
                if (e.target.checked) setCaixas([]);
                setSujo(true);
              }}
              className="mt-0.5"
            />
            <span>
              Sem objetos
              <span className="mt-0.5 block text-tinta-tenue">
                Negativo explícito: alguém olhou e não há peça. Diferente de “sem rótulo”, que é
                não ter olhado ainda.
              </span>
            </span>
          </label>

          <div className="rounded border border-filete bg-superficie p-3">
            <p className="text-[11px] font-medium uppercase tracking-wide text-tinta-tenue">
              Atalhos
            </p>
            <dl className="mt-2 space-y-1 text-[11px] text-tinta-fraca">
              {[
                ["arrastar", "desenhar caixa"],
                ["1…9", "classe da seleção"],
                ["Delete", "apagar seleção"],
                ["← →", "navegar (salva)"],
                ["N", "sem objetos"],
                ["Ctrl+S", "salvar"],
                ["Esc", "desselecionar"],
              ].map(([tecla, acao]) => (
                <div key={tecla} className="flex justify-between gap-3">
                  <dt className="font-mono text-tinta-tenue">{tecla}</dt>
                  <dd>{acao}</dd>
                </div>
              ))}
            </dl>
          </div>

          <p className="text-[11px] text-tinta-tenue">
            {caixas.length} caixa{caixas.length === 1 ? "" : "s"} nesta imagem
          </p>
        </aside>
      </div>
    </Pagina>
  );
}
