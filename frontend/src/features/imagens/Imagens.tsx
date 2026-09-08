import { useState } from "react";

import { ErroApi } from "@/api/client";
import { PainelEnvio } from "@/features/imagens/Enviar";
import {
  type StatusImagem,
  urlArquivo,
  usarImagens,
  usarImportar,
  usarProjeto,
  usarProjetos,
  usarSessoes,
} from "@/features/imagens/api";
import { usarProjetoAtivo } from "@/features/imagens/selecao";

const ROTULO_STATUS: Record<StatusImagem, string> = {
  sem_rotulo: "sem rótulo",
  rascunho: "rascunho",
  revisada: "revisada",
};

export function Imagens() {
  const { data: projetos, isPending: carregandoProjetos } = usarProjetos();
  // O hook vem SEMPRE, nunca dentro de `??`: `a ?? b()` so avalia `b()` quando
  // `a` e nulo, e chamada condicional de hook quebra a ordem deles no React.
  const padrao = usarProjetoAtivo();
  const [projetoId, setProjetoId] = useState<number>();
  const idAtivo = projetoId ?? padrao;

  const { data: projeto } = usarProjeto(idAtivo);
  const { data: sessoes } = usarSessoes(idAtivo);
  const [sessaoId, setSessaoId] = useState<number>();
  const [status, setStatus] = useState<StatusImagem>();
  const [pagina, setPagina] = useState(1);
  const { data: pagina_, isPending } = usarImagens(idAtivo, { sessaoId, status, pagina });

  if (carregandoProjetos) {
    return <p className="px-8 py-10 text-sm text-tinta-tenue">Carregando…</p>;
  }

  if (!projetos?.length) {
    return (
      <div className="px-8 py-10">
        <h1 className="text-xl font-semibold text-tinta">Imagens</h1>
        <p className="mt-4 max-w-lg text-sm text-tinta-fraca">
          Nenhum projeto ainda. Um projeto agrupa as classes, as imagens, os datasets e os
          modelos de uma linha de inspeção.
        </p>
      </div>
    );
  }

  function trocarFiltro(acao: () => void) {
    acao();
    setPagina(1);
  }

  const totalPaginas = pagina_ ? Math.max(1, Math.ceil(pagina_.total / pagina_.por_pagina)) : 1;

  return (
    <div className="px-8 py-10">
      <div className="flex flex-wrap items-baseline justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold text-tinta">Imagens</h1>
          <p className="mt-1 text-sm text-tinta-fraca">
            {projeto
              ? `${projeto.total_imagens} imagens em ${projeto.total_sessoes} sessões de captura`
              : "\u00a0"}
          </p>
        </div>

        {projetos.length > 1 && (
          <select
            value={idAtivo}
            onChange={(e) => trocarFiltro(() => setProjetoId(Number(e.target.value)))}
            className="rounded border border-filete-forte bg-superficie-2 px-2.5 py-1.5 text-sm"
          >
            {projetos.map((p) => (
              <option key={p.id} value={p.id}>
                {p.nome}
              </option>
            ))}
          </select>
        )}
      </div>

      {projeto && projeto.classes.length > 0 && (
        <div className="mt-4 flex flex-wrap gap-2">
          {projeto.classes.map((c) => (
            <span
              key={c.id}
              className="flex items-center gap-1.5 rounded border border-filete bg-superficie px-2.5 py-1 text-xs text-tinta-fraca"
            >
              <span
                className="h-2.5 w-2.5 rounded"
                style={{ background: c.cor }}
                aria-hidden
              />
              {c.nome}
              {c.eh_defeito && <span className="text-tinta-tenue">· defeito</span>}
            </span>
          ))}
        </div>
      )}

      <div className="mt-5 flex flex-wrap gap-2">
        <Filtro
          rotulo="Sessão"
          valor={sessaoId === undefined ? "" : String(sessaoId)}
          aoMudar={(v) => trocarFiltro(() => setSessaoId(v ? Number(v) : undefined))}
          opcoes={[
            { valor: "", texto: "todas as sessões" },
            ...(sessoes ?? []).map((s) => ({
              valor: String(s.id),
              texto: `${s.nome} · ${s.total_imagens}`,
            })),
          ]}
        />
        <Filtro
          rotulo="Status"
          valor={status ?? ""}
          aoMudar={(v) => trocarFiltro(() => setStatus((v || undefined) as StatusImagem))}
          opcoes={[
            { valor: "", texto: "todos os status" },
            { valor: "revisada", texto: "revisada" },
            { valor: "rascunho", texto: "rascunho" },
            { valor: "sem_rotulo", texto: "sem rótulo" },
          ]}
        />
      </div>

      <PainelEnvio projetoId={idAtivo} />

      <PainelImportacao projetoId={idAtivo} />

      {isPending && <p className="mt-6 text-sm text-tinta-tenue">Carregando imagens…</p>}

      {pagina_ && pagina_.itens.length === 0 && (
        <p className="mt-6 text-sm text-tinta-tenue">Nenhuma imagem com esses filtros.</p>
      )}

      {pagina_ && pagina_.itens.length > 0 && (
        <>
          <ul className="mt-6 grid grid-cols-[repeat(auto-fill,minmax(150px,1fr))] gap-3">
            {pagina_.itens.map((imagem) => (
              <li
                key={imagem.id}
                className="overflow-hidden rounded border border-filete bg-superficie"
              >
                <img
                  src={urlArquivo(imagem.thumb, pagina_.ticket)}
                  alt={imagem.nome_original}
                  loading="lazy"
                  width={imagem.largura}
                  height={imagem.altura}
                  className="aspect-square w-full bg-canvas object-cover"
                />
                <div className="px-2 py-1.5">
                  <p className="truncate text-[11px] text-tinta-fraca" title={imagem.nome_original}>
                    {imagem.nome_original}
                  </p>
                  <p className="mt-0.5 flex items-center gap-1.5 text-[11px] text-tinta-tenue">
                    {/* Sem rótulo é ausência, não urgência: `--falta` (§ADR-005). */}
                    <span className={imagem.status === "sem_rotulo" ? "text-falta" : undefined}>
                      {ROTULO_STATUS[imagem.status]}
                    </span>
                    {imagem.total_caixas > 0 && <span>· {imagem.total_caixas} caixas</span>}
                    {imagem.sem_objetos && <span>· sem objetos</span>}
                  </p>
                </div>
              </li>
            ))}
          </ul>

          {totalPaginas > 1 && (
            <div className="mt-6 flex items-center gap-3 text-sm">
              <button
                onClick={() => setPagina((p) => p - 1)}
                disabled={pagina <= 1}
                className="rounded border border-filete-forte px-3 py-1.5 text-tinta-fraca disabled:opacity-40"
              >
                Anterior
              </button>
              <span className="text-tinta-tenue">
                página {pagina} de {totalPaginas} · {pagina_.total} imagens
              </span>
              <button
                onClick={() => setPagina((p) => p + 1)}
                disabled={pagina >= totalPaginas}
                className="rounded border border-filete-forte px-3 py-1.5 text-tinta-fraca disabled:opacity-40"
              >
                Próxima
              </button>
            </div>
          )}
        </>
      )}
    </div>
  );
}

interface FiltroProps {
  rotulo: string;
  valor: string;
  aoMudar: (v: string) => void;
  opcoes: { valor: string; texto: string }[];
}

function Filtro({ rotulo, valor, aoMudar, opcoes }: FiltroProps) {
  return (
    <label className="flex items-center gap-2 text-xs text-tinta-tenue">
      {rotulo}
      <select
        value={valor}
        onChange={(e) => aoMudar(e.target.value)}
        className="rounded border border-filete-forte bg-superficie-2 px-2.5 py-1.5 text-sm text-tinta"
      >
        {opcoes.map((o) => (
          <option key={o.valor} value={o.valor}>
            {o.texto}
          </option>
        ))}
      </select>
    </label>
  );
}

function PainelImportacao({ projetoId }: { projetoId: number | undefined }) {
  const [aberto, setAberto] = useState(false);
  const [caminho, setCaminho] = useState("");
  const importar = usarImportar(projetoId);

  if (!aberto) {
    return (
      <button
        onClick={() => setAberto(true)}
        className="mt-4 text-sm text-acento hover:underline"
      >
        Importar pasta ou ZIP do Label Studio
      </button>
    );
  }

  return (
    <div className="mt-4 max-w-2xl rounded border border-filete bg-superficie p-4">
      <p className="text-sm font-medium text-tinta">Importar export YOLO</p>
      <p className="mt-1 text-xs text-tinta-fraca">
        Pasta com <code className="font-mono">images/</code>,{" "}
        <code className="font-mono">labels/</code> e{" "}
        <code className="font-mono">classes.txt</code>, ou um <code className="font-mono">.zip</code>{" "}
        com essa estrutura. As sessões de captura são inferidas pelo horário no nome do arquivo.
        Só caminhos autorizados em <code className="font-mono">IMPORT_ROOTS</code> são aceitos.
      </p>

      <div className="mt-3 flex gap-2">
        <input
          value={caminho}
          onChange={(e) => setCaminho(e.target.value)}
          placeholder="C:/projetos/Modelo_Tubos/data"
          className="min-w-0 flex-1 rounded border border-filete-forte bg-superficie-2 px-3 py-2 font-mono text-xs text-tinta placeholder:text-tinta-tenue"
        />
        <button
          onClick={() => importar.mutate({ caminho })}
          disabled={!caminho || importar.isPending}
          className="rounded bg-acento px-4 py-2 text-sm font-medium text-canvas disabled:opacity-40"
        >
          {importar.isPending ? "Importando…" : "Importar"}
        </button>
      </div>

      {importar.error && (
        <p
          role="alert"
          className="mt-3 rounded border border-alerta-borda bg-alerta-leve px-3 py-2 text-sm text-alerta"
        >
          {importar.error instanceof ErroApi ? importar.error.message : "Falha na importação."}
        </p>
      )}

      {importar.data && <Relatorio dados={importar.data} />}
    </div>
  );
}

function Relatorio({ dados }: { dados: ReturnType<typeof usarImportar>["data"] & object }) {
  return (
    <dl className="mt-3 space-y-1 rounded border border-filete bg-canvas px-3 py-2 text-xs">
      <Linha rotulo="Importadas" valor={dados.importadas} />
      <Linha rotulo="Caixas" valor={dados.caixas} />
      {Object.entries(dados.caixas_por_classe).map(([nome, n]) => (
        <Linha key={nome} rotulo={`  ${nome}`} valor={n} />
      ))}
      <Linha rotulo="Duplicadas (ignoradas)" valor={dados.duplicadas} />
      <Linha rotulo="Sem rótulo" valor={dados.sem_rotulo} />
      <Linha rotulo="Sessões criadas" valor={dados.sessoes_criadas.length} />
      {dados.txt_invalidos.length > 0 && (
        <p className="pt-1 text-alerta">
          {dados.txt_invalidos.length} rótulos inválidos: {dados.txt_invalidos.slice(0, 3).join("; ")}
        </p>
      )}
      {dados.ilegiveis.length > 0 && (
        <p className="text-alerta">{dados.ilegiveis.length} arquivos ilegíveis</p>
      )}
    </dl>
  );
}

function Linha({ rotulo, valor }: { rotulo: string; valor: number }) {
  return (
    <div className="flex justify-between gap-4">
      <dt className="whitespace-pre text-tinta-fraca">{rotulo}</dt>
      <dd className="font-mono text-tinta">{valor}</dd>
    </div>
  );
}
