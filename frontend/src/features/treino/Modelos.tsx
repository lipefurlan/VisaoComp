import { useState } from "react";

import { ErroApi } from "@/api/client";
import { Alerta, Botao, Cartao, Pagina, Ressalvas, Rotulo, Vazio, pct } from "@/components/ui";
import { usarProjetos } from "@/features/imagens/api";
import {
  type Avaliacao,
  type Modelo,
  usarAtivar,
  usarAvaliacoes,
  usarAvaliar,
  usarDatasets,
  usarJob,
  usarModelos,
  usarPromover,
  usarTreinos,
  usarVisibilidadeModelo,
} from "@/features/treino/api";
import { usarProjetoAtivo } from "@/features/imagens/selecao";

export function Modelos() {
  const { data: projetos } = usarProjetos();
  const projetoId = usarProjetoAtivo();
  const [verOcultos, setVerOcultos] = useState(false);
  const { data: modelos, isPending } = usarModelos(projetoId, verOcultos);
  const { data: treinos } = usarTreinos(projetoId);
  const { data: datasets } = usarDatasets(projetoId);
  const { data: avaliacoes } = usarAvaliacoes(projetoId);
  const promover = usarPromover(projetoId);
  const ativar = usarAtivar(projetoId);
  const visibilidade = usarVisibilidadeModelo(projetoId);

  const promoviveis = (treinos ?? []).filter(
    (t) => t.status === "concluido" && !(modelos ?? []).some((m) => m.treino_id === t.id),
  );

  if (!projetos?.length) {
    return (
      <Pagina titulo="Modelos">
        <Vazio>Crie um projeto antes.</Vazio>
      </Pagina>
    );
  }

  return (
    <Pagina
      titulo="Modelos"
      descricao="Promover congela o best.pt de um treino como versão. Só um fica ativo por projeto."
    >
      {promoviveis.length > 0 && (
        <div className="mt-6 max-w-5xl">
          <Cartao>
            <Rotulo>Treinos prontos para promover</Rotulo>
            <ul className="mt-3 space-y-2">
              {promoviveis.map((t) => (
                <li key={t.id} className="flex flex-wrap items-center justify-between gap-3">
                  <div className="min-w-0">
                    <p className="truncate text-sm text-tinta">{t.nome}</p>
                    <p className="text-xs text-tinta-tenue">
                      mAP50 {pct(t.metricas_json["metrics/mAP50(B)"])} · melhor época{" "}
                      {t.melhor_epoca ?? "—"}
                    </p>
                  </div>
                  <Botao
                    variante="secundario"
                    onClick={() => promover.mutate({ treino_id: t.id, ativar: !modelos?.length })}
                    disabled={promover.isPending}
                  >
                    Promover
                  </Botao>
                </li>
              ))}
            </ul>
            {promover.error && (
              <div className="mt-3">
                <Alerta>
                  {promover.error instanceof ErroApi
                    ? promover.error.message
                    : "Falha ao promover."}
                </Alerta>
              </div>
            )}
          </Cartao>
        </div>
      )}

      <div className="mt-10 flex max-w-5xl items-center justify-between gap-3">
        <h2 className="text-sm font-medium text-tinta">Versões</h2>
        <label className="flex items-center gap-1.5 text-xs text-tinta-fraca">
          <input
            type="checkbox"
            checked={verOcultos}
            onChange={(e) => setVerOcultos(e.target.checked)}
          />
          Mostrar ocultos
        </label>
      </div>
      {isPending && <p className="mt-3 text-sm text-tinta-tenue">Carregando…</p>}
      {modelos && modelos.length === 0 && (
        <Vazio>
          Nenhum modelo ainda. Conclua um treino e promova o resultado — é o que fica disponível
          para a inspeção na linha.
          {!verOcultos && " Se você ocultou algum, marque “Mostrar ocultos”."}
        </Vazio>
      )}
      {modelos && modelos.length > 0 && (
        <ul className="mt-3 max-w-5xl space-y-3">
          {modelos.map((m) => (
            <li key={m.id}>
              <CartaoModelo
                modelo={m}
                projetoId={projetoId}
                datasets={datasets ?? []}
                avaliacoes={(avaliacoes ?? []).filter((a) => a.modelo_id === m.id)}
                aoAtivar={() => ativar.mutate({ id: m.id, motivo: "ativado pela tela de modelos" })}
                ativando={ativar.isPending}
                aoOcultar={() =>
                  visibilidade.mutate({ id: m.id, acao: m.oculto ? "reexibir" : "ocultar" })
                }
                mudandoVisibilidade={visibilidade.isPending}
              />
            </li>
          ))}
        </ul>
      )}
      {ativar.error && (
        <div className="mt-3 max-w-5xl">
          <Alerta>
            {ativar.error instanceof ErroApi ? ativar.error.message : "Falha ao ativar."}
          </Alerta>
        </div>
      )}
      {visibilidade.error && (
        <div className="mt-3 max-w-5xl">
          <Alerta>
            {visibilidade.error instanceof ErroApi
              ? visibilidade.error.message
              : "Falha ao ocultar."}
          </Alerta>
        </div>
      )}
    </Pagina>
  );
}

function CartaoModelo({
  modelo,
  projetoId,
  datasets,
  avaliacoes,
  aoAtivar,
  ativando,
  aoOcultar,
  mudandoVisibilidade,
}: {
  modelo: Modelo;
  projetoId: number | undefined;
  datasets: { id: number; nome: string; n_teste: number }[];
  avaliacoes: Avaliacao[];
  aoAtivar: () => void;
  ativando: boolean;
  aoOcultar: () => void;
  mudandoVisibilidade: boolean;
}) {
  // Ocultar o ativo deixa o projeto sem modelo: pede um segundo clique.
  const [confirmarOcultar, setConfirmarOcultar] = useState(false);
  const [datasetId, setDatasetId] = useState<number>();
  const [particao, setParticao] = useState("val");
  const [jobId, setJobId] = useState<number>();
  const avaliar = usarAvaliar(projetoId);
  const job = usarJob(projetoId, jobId);

  const alvo = datasetId ?? datasets[0]?.id;
  const temTeste = datasets.find((d) => d.id === alvo)?.n_teste ?? 0;

  return (
    <Cartao>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="flex items-center gap-2 font-medium text-tinta">
            {modelo.nome}
            {modelo.ativo && (
              // Ativo é identidade da configuração, não qualidade do modelo: acento.
              <span className="rounded border border-acento-borda bg-acento-leve px-1.5 py-0.5 text-[11px] font-medium text-acento">
                ativo
              </span>
            )}
            {modelo.oculto && (
              <span className="rounded border border-filete-forte px-1.5 py-0.5 text-[11px] font-medium text-tinta-tenue">
                oculto
              </span>
            )}
          </p>
          <p className="mt-1 font-mono text-xs text-tinta-tenue">
            sha256 {modelo.sha256.slice(0, 16)}… · {(modelo.tamanho_bytes / 1e6).toFixed(1)} MB ·
            ultralytics {modelo.framework_versao || "—"}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {!modelo.ativo && !modelo.oculto && (
            <Botao variante="secundario" onClick={aoAtivar} disabled={ativando}>
              Ativar
            </Botao>
          )}
          {confirmarOcultar ? (
            <>
              <span className="text-xs text-tinta-fraca">
                É o ativo: o projeto fica sem modelo.
              </span>
              <Botao
                variante="secundario"
                onClick={() => {
                  setConfirmarOcultar(false);
                  aoOcultar();
                }}
                disabled={mudandoVisibilidade}
              >
                Ocultar mesmo
              </Botao>
              <button
                onClick={() => setConfirmarOcultar(false)}
                className="text-xs text-tinta-fraca hover:text-tinta"
              >
                cancelar
              </button>
            </>
          ) : (
            <button
              onClick={() =>
                modelo.ativo && !modelo.oculto ? setConfirmarOcultar(true) : aoOcultar()
              }
              disabled={mudandoVisibilidade}
              title={
                modelo.oculto
                  ? "Volta a aparecer nas listas"
                  : "Some das listas. Arquivo e histórico continuam guardados."
              }
              className="text-xs text-tinta-fraca hover:text-tinta disabled:opacity-50"
            >
              {modelo.oculto ? "Reexibir" : "Ocultar"}
            </button>
          )}
        </div>
      </div>

      {avaliacoes.length > 0 && (
        <div className="mt-4 space-y-3">
          {avaliacoes.map((a) => (
            <CartaoAvaliacao key={a.id} avaliacao={a} />
          ))}
        </div>
      )}

      {datasets.length > 0 && (
        <div className="mt-4 flex flex-wrap items-end gap-3 border-t border-filete pt-4">
          <label className="text-xs text-tinta-tenue">
            Avaliar contra
            <select
              value={alvo}
              onChange={(e) => setDatasetId(Number(e.target.value))}
              className="mt-1 block rounded border border-filete-forte bg-superficie-2 px-2.5 py-1.5 text-sm text-tinta"
            >
              {datasets.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.nome}
                </option>
              ))}
            </select>
          </label>
          <label className="text-xs text-tinta-tenue">
            Partição
            <select
              value={particao}
              onChange={(e) => setParticao(e.target.value)}
              className="mt-1 block rounded border border-filete-forte bg-superficie-2 px-2.5 py-1.5 text-sm text-tinta"
            >
              <option value="val">validação</option>
              {temTeste > 0 && <option value="test">teste (congelado)</option>}
            </select>
          </label>
          <Botao
            variante="secundario"
            onClick={() =>
              alvo &&
              avaliar.mutate(
                {
                  modeloId: modelo.id,
                  dataset_id: alvo,
                  particao,
                  confirmar_teste: particao === "test",
                },
                { onSuccess: (r) => setJobId(r.job_id) },
              )
            }
            disabled={avaliar.isPending || !alvo}
          >
            {avaliar.isPending ? "Enfileirando…" : "Avaliar"}
          </Botao>

          {particao === "test" && (
            <p className="w-full text-xs text-falta">
              A partição de teste é congelada e vale uma vez. Use só quando for a avaliação
              final.
            </p>
          )}
        </div>
      )}

      {job.data && job.data.status !== "concluido" && (
        <p className="mt-3 text-xs text-tinta-tenue">
          Avaliação {job.data.status}
          {job.data.erro && <span className="text-alerta"> — {job.data.erro}</span>}
        </p>
      )}

      {avaliar.error && (
        <div className="mt-3">
          <Alerta>
            {avaliar.error instanceof ErroApi ? avaliar.error.message : "Falha ao avaliar."}
          </Alerta>
        </div>
      )}
    </Cartao>
  );
}

function CartaoAvaliacao({ avaliacao }: { avaliacao: Avaliacao }) {
  const m = avaliacao.metricas_json;
  return (
    <div className="rounded border border-filete bg-canvas p-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="text-xs font-medium text-tinta">
          partição {avaliacao.particao}
          {avaliacao.conf_sugerida !== null && (
            <span className="ml-2 font-normal text-tinta-fraca">
              limiar sugerido {avaliacao.conf_sugerida}
            </span>
          )}
        </p>
        {avaliacao.contaminado && (
          // Contaminado precisa de você: é a única coisa aqui que pede ação.
          <span className="rounded border border-alerta-borda bg-alerta-leve px-1.5 py-0.5 text-[11px] font-medium text-alerta">
            número contaminado — não citar
          </span>
        )}
      </div>

      <div className="mt-2 flex flex-wrap gap-5 font-mono text-xs text-tinta">
        <span>
          <span className="font-sans text-tinta-tenue">mAP50 </span>
          {pct(m.map50)}
        </span>
        <span>
          <span className="font-sans text-tinta-tenue">mAP50-95 </span>
          {pct(m.map50_95)}
        </span>
        <span>
          <span className="font-sans text-tinta-tenue">P </span>
          {pct(m.precisao)}
        </span>
        <span>
          <span className="font-sans text-tinta-tenue">R </span>
          {pct(m.revocacao)}
        </span>
      </div>

      {Object.keys(avaliacao.por_classe_json).length > 0 && (
        <table className="mt-3 w-full text-[11px]">
          <thead>
            <tr className="text-left text-tinta-tenue">
              <th className="font-medium">classe</th>
              <th className="font-medium">mAP50</th>
              <th className="font-medium">P</th>
              <th className="font-medium">R</th>
            </tr>
          </thead>
          <tbody className="font-mono text-tinta-fraca">
            {Object.entries(avaliacao.por_classe_json).map(([nome, v]) => (
              <tr key={nome}>
                <td className="font-sans">{nome}</td>
                <td>{pct(v.map50)}</td>
                <td>{pct(v.precisao)}</td>
                <td>{pct(v.revocacao)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}

      {avaliacao.rigor_json.length > 0 && (
        <div className="mt-3">
          <Ressalvas itens={avaliacao.rigor_json} />
        </div>
      )}
    </div>
  );
}
