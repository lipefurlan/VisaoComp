import { useState } from "react";

import { ErroApi } from "@/api/client";
import { Alerta, Botao, Cartao, Pagina, Rotulo, Vazio, duracao, pct } from "@/components/ui";
import { usarProjetos } from "@/features/imagens/api";
import {
  EM_ANDAMENTO,
  type StatusTreino,
  type Treino,
  usarCancelarTreino,
  usarCriarTreino,
  usarDatasets,
  usarEpocas,
  usarPresets,
  usarTreinos,
} from "@/features/treino/api";
import { usarProjetoAtivo } from "@/features/imagens/selecao";

const ROTULO_STATUS: Record<StatusTreino, string> = {
  na_fila: "na fila",
  executando: "executando",
  concluido: "concluído",
  cancelado: "cancelado",
  falhou: "falhou",
  importado: "importado",
};

export function Treinos() {
  const { data: projetos } = usarProjetos();
  const projetoId = usarProjetoAtivo();
  const { data: datasets } = usarDatasets(projetoId);
  const { data: presets } = usarPresets(projetoId);
  const { data: treinos, isPending } = usarTreinos(projetoId);
  const criar = usarCriarTreino(projetoId);
  const cancelar = usarCancelarTreino(projetoId);

  const [datasetId, setDatasetId] = useState<number>();
  const [preset, setPreset] = useState("rapido");
  const [seed, setSeed] = useState(0);

  const alvo = datasetId ?? datasets?.[0]?.id;
  const escolhido = presets?.find((p) => p.chave === preset);

  if (!projetos?.length) {
    return (
      <Pagina titulo="Treinos">
        <Vazio>Crie um projeto antes de treinar.</Vazio>
      </Pagina>
    );
  }

  return (
    <Pagina titulo="Treinos" descricao="Um treino por vez: a GPU tem 6 GB.">
      <div className="mt-6 max-w-5xl">
        <Cartao>
          <Rotulo>Novo treino</Rotulo>

          {!datasets?.length ? (
            <p className="mt-3 text-sm text-tinta-fraca">
              Nenhum dataset ainda. Crie uma versão em “Datasets” — é ela que define o que o
              modelo vai ver.
            </p>
          ) : (
            <>
              <div className="mt-3 flex flex-wrap items-end gap-4">
                <label className="text-xs text-tinta-tenue">
                  Dataset
                  <select
                    value={alvo}
                    onChange={(e) => setDatasetId(Number(e.target.value))}
                    className="mt-1 block rounded border border-filete-forte bg-superficie-2 px-2.5 py-1.5 text-sm text-tinta"
                  >
                    {datasets.map((d) => (
                      <option key={d.id} value={d.id}>
                        {d.nome} ({d.n_treino}/{d.n_val})
                      </option>
                    ))}
                  </select>
                </label>
                <label className="text-xs text-tinta-tenue">
                  Seed
                  <input
                    type="number"
                    value={seed}
                    min={0}
                    max={999}
                    onChange={(e) => setSeed(Number(e.target.value))}
                    className="mt-1 block w-20 rounded border border-filete-forte bg-superficie-2 px-2.5 py-1.5 font-mono text-sm text-tinta"
                  />
                </label>
              </div>

              <div className="mt-4 grid gap-2 sm:grid-cols-3">
                {presets?.map((p) => (
                  <button
                    key={p.chave}
                    onClick={() => setPreset(p.chave)}
                    className={`rounded border p-3 text-left ${
                      preset === p.chave
                        ? "border-acento-borda bg-acento-leve"
                        : "border-filete hover:border-filete-forte"
                    }`}
                  >
                    <span
                      className={`block text-sm font-medium ${
                        preset === p.chave ? "text-acento" : "text-tinta"
                      }`}
                    >
                      {p.rotulo}
                    </span>
                    <span className="mt-1 block text-xs leading-snug text-tinta-fraca">
                      {p.descricao}
                    </span>
                    <span className="mt-2 block text-[11px] text-tinta-tenue">
                      precisa de {p.vram_min_gb} GB
                      {!p.cabe_agora && (
                        // Não cabe agora é informação, não urgência: fica em falta.
                        <span className="text-falta"> · não cabe na VRAM livre</span>
                      )}
                    </span>
                  </button>
                ))}
              </div>

              <div className="mt-5">
                <Botao
                  onClick={() =>
                    alvo && criar.mutate({ dataset_id: alvo, preset, seed })
                  }
                  disabled={criar.isPending || !alvo || (escolhido && !escolhido.cabe_agora)}
                >
                  {criar.isPending ? "Enfileirando…" : "Treinar"}
                </Botao>
              </div>

              {criar.error && (
                <div className="mt-4">
                  <Alerta>
                    {criar.error instanceof ErroApi
                      ? criar.error.message
                      : "Falha ao enfileirar o treino."}
                  </Alerta>
                </div>
              )}
            </>
          )}
        </Cartao>
      </div>

      <h2 className="mt-10 text-sm font-medium text-tinta">Histórico</h2>
      {isPending && <p className="mt-3 text-sm text-tinta-tenue">Carregando…</p>}
      {treinos && treinos.length === 0 && <Vazio>Nenhum treino ainda.</Vazio>}
      {treinos && treinos.length > 0 && (
        <ul className="mt-3 max-w-5xl space-y-3">
          {treinos.map((t) => (
            <li key={t.id}>
              <Linha
                treino={t}
                projetoId={projetoId}
                aoCancelar={(forcar) => cancelar.mutate({ id: t.id, forcar })}
              />
            </li>
          ))}
        </ul>
      )}
    </Pagina>
  );
}

function Linha({
  treino,
  projetoId,
  aoCancelar,
}: {
  treino: Treino;
  projetoId: number | undefined;
  aoCancelar: (forcar: boolean) => void;
}) {
  const [aberto, setAberto] = useState(false);
  const andando = EM_ANDAMENTO.has(treino.status);
  const progresso = treino.epochs ? treino.epoca_atual / treino.epochs : 0;

  return (
    <Cartao>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate font-medium text-tinta">{treino.nome}</p>
          <p className="mt-1 text-xs text-tinta-fraca">
            {ROTULO_STATUS[treino.status]} · {treino.modelo_base} · {treino.epochs} épocas ·
            batch {treino.batch} · seed {treino.seed} · {treino.device === "cpu" ? "CPU" : "GPU"}
          </p>
        </div>
        {andando && (
          <div className="flex gap-2">
            <Botao variante="secundario" onClick={() => aoCancelar(false)}>
              Cancelar
            </Botao>
          </div>
        )}
      </div>

      {andando && (
        <div className="mt-3">
          <div className="h-1 overflow-hidden rounded bg-filete">
            <div
              className="h-full bg-acento transition-all"
              style={{ width: `${Math.min(100, progresso * 100)}%` }}
            />
          </div>
          <p className="mt-1.5 text-xs text-tinta-tenue">
            época {treino.epoca_atual} de {treino.epochs}
          </p>
        </div>
      )}

      {treino.status === "falhou" && treino.erro && (
        <div className="mt-3">
          <Alerta>{treino.erro}</Alerta>
        </div>
      )}

      {treino.status === "concluido" && (
        <div className="mt-3 flex flex-wrap gap-6">
          <Mini rotulo="mAP50" valor={pct(treino.metricas_json["metrics/mAP50(B)"])} />
          <Mini rotulo="mAP50-95" valor={pct(treino.metricas_json["metrics/mAP50-95(B)"])} />
          <Mini rotulo="melhor época" valor={String(treino.melhor_epoca ?? "—")} />
          <Mini rotulo="tempo" valor={duracao(treino.tempo_total_s)} />
        </div>
      )}

      <button
        onClick={() => setAberto(!aberto)}
        className="mt-3 text-xs text-acento hover:underline"
      >
        {aberto ? "Ocultar detalhes" : "Ver épocas e comando"}
      </button>

      {aberto && (
        <div className="mt-3 space-y-3">
          {treino.comando_equivalente && (
            <div>
              <p className="text-[11px] uppercase tracking-wide text-tinta-tenue">
                Comando equivalente
              </p>
              <code className="mt-1 block overflow-x-auto rounded bg-canvas px-2.5 py-1.5 font-mono text-[11px] text-tinta-fraca">
                {treino.comando_equivalente}
              </code>
            </div>
          )}
          <TabelaEpocas projetoId={projetoId} treinoId={treino.id} melhor={treino.melhor_epoca} />
        </div>
      )}
    </Cartao>
  );
}

function TabelaEpocas({
  projetoId,
  treinoId,
  melhor,
}: {
  projetoId: number | undefined;
  treinoId: number;
  melhor: number | null;
}) {
  const { data: epocas } = usarEpocas(projetoId, treinoId);
  if (!epocas?.length) return null;

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-xs">
        <thead>
          <tr className="text-left text-tinta-tenue">
            <th className="py-1 font-medium">época</th>
            <th className="py-1 font-medium">mAP50</th>
            <th className="py-1 font-medium">mAP50-95</th>
            <th className="py-1 font-medium">precisão</th>
            <th className="py-1 font-medium">revocação</th>
            <th className="py-1 font-medium">fitness</th>
          </tr>
        </thead>
        <tbody className="font-mono">
          {epocas.map((e) => (
            <tr
              key={e.epoca}
              className={`border-t border-filete ${
                // A melhor época é a escolhida, não um estado "bom": acento.
                e.epoca === melhor ? "bg-acento-leve text-acento" : "text-tinta-fraca"
              }`}
            >
              <td className="py-1">{e.epoca}</td>
              <td className="py-1">{pct(e.map50)}</td>
              <td className="py-1">{pct(e.map50_95)}</td>
              <td className="py-1">{pct(e.precision)}</td>
              <td className="py-1">{pct(e.recall)}</td>
              <td className="py-1">{e.fitness?.toFixed(4) ?? "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Mini({ rotulo, valor }: { rotulo: string; valor: string }) {
  return (
    <div>
      <p className="text-xs text-tinta-tenue">{rotulo}</p>
      <p className="font-mono text-sm text-tinta">{valor}</p>
    </div>
  );
}
