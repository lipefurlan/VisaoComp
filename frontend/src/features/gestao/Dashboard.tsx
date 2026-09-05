import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { api } from "@/api/client";
import { Cartao, Pagina, Rotulo, Vazio } from "@/components/ui";

interface SerieDia {
  dia: string;
  pecas: number;
  nao_conformes: number;
}

interface DadosDashboard {
  dias: number;
  total_sessoes: number;
  total_pecas: number;
  total_nc: number;
  taxa_nc_pct: number;
  total_indeterminadas: number;
  pareto_classes: Record<string, number>;
  serie: SerieDia[];
  sinais_emitidos: number;
  sinais_falhos: number;
  latencia_p95_pior_ms: number | null;
  meta_latencia_ms: number | null;
  fps_min: number | null;
}

export function Dashboard() {
  const [dias, setDias] = useState(30);
  const [incluirDemo, setIncluirDemo] = useState(false);
  const { data, isPending } = useQuery({
    queryKey: ["dashboard", dias, incluirDemo],
    queryFn: () => api<DadosDashboard>(`/dashboard?dias=${dias}&incluir_demo=${incluirDemo}`),
    refetchInterval: 10_000,
  });

  return (
    <Pagina
      titulo="Dashboard"
      descricao="Não conformidades por linha, e o tempo que o sistema levou para avisar."
      acao={
        <div className="flex items-center gap-3">
          <select
            value={dias}
            onChange={(e) => setDias(Number(e.target.value))}
            className="rounded border border-filete-forte bg-superficie-2 px-2.5 py-1.5 text-sm"
          >
            {[7, 30, 90, 365].map((n) => (
              <option key={n} value={n}>
                últimos {n} dias
              </option>
            ))}
          </select>
          <label className="flex items-center gap-1.5 text-xs text-tinta-tenue">
            <input
              type="checkbox"
              checked={incluirDemo}
              onChange={(e) => setIncluirDemo(e.target.checked)}
            />
            incluir demonstrações
          </label>
        </div>
      }
    >
      {isPending && <p className="mt-6 text-sm text-tinta-tenue">Carregando…</p>}

      {data && data.total_sessoes === 0 && (
        <Vazio>
          Nenhuma sessão de inspeção neste período. Este painel nunca mostra número
          estimado — se não houve inspeção, não há o que exibir.
        </Vazio>
      )}

      {data && data.total_sessoes > 0 && (
        <div className="mt-6 max-w-5xl space-y-4">
          <div className="grid gap-4 sm:grid-cols-4">
            <Kpi rotulo="peças inspecionadas" valor={data.total_pecas.toLocaleString("pt-BR")} />
            <Kpi
              rotulo="não conformes"
              valor={data.total_nc.toLocaleString("pt-BR")}
              destaque={data.total_nc > 0}
            />
            <Kpi rotulo="taxa de NC" valor={`${data.taxa_nc_pct.toFixed(2)}%`} />
            <Kpi rotulo="sessões" valor={String(data.total_sessoes)} />
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <Cartao>
              <Rotulo>Pareto por classe</Rotulo>
              {Object.keys(data.pareto_classes).length === 0 ? (
                <p className="mt-3 text-sm text-tinta-tenue">
                  Nenhuma não conformidade no período.
                </p>
              ) : (
                <ul className="mt-3 space-y-2">
                  {Object.entries(data.pareto_classes).map(([nome, n]) => {
                    const maior = Math.max(...Object.values(data.pareto_classes));
                    return (
                      <li key={nome}>
                        <div className="flex justify-between gap-3 text-xs">
                          <span className="truncate text-tinta-fraca">{nome}</span>
                          <span className="font-mono text-tinta">{n}</span>
                        </div>
                        <div className="mt-1 h-1.5 overflow-hidden rounded bg-filete">
                          {/* NC é a única coisa aqui que pede ação: --alerta. */}
                          <div
                            className="h-full bg-alerta"
                            style={{ width: `${(n / maior) * 100}%` }}
                          />
                        </div>
                      </li>
                    );
                  })}
                </ul>
              )}
              <p className="mt-3 text-[11px] leading-snug text-tinta-tenue">
                A ação começa pelo topo: a classe mais frequente é onde o ajuste de processo
                rende mais.
              </p>
            </Cartao>

            <Cartao>
              <Rotulo>Tempo de resposta</Rotulo>
              <div className="mt-3 flex items-baseline gap-2">
                <span className="font-mono text-2xl text-tinta">
                  {data.latencia_p95_pior_ms
                    ? `${(data.latencia_p95_pior_ms / 1000).toFixed(1)} s`
                    : "—"}
                </span>
                <span className="text-xs text-tinta-tenue">p95 da pior sessão</span>
              </div>
              {data.meta_latencia_ms && data.latencia_p95_pior_ms && (
                <p
                  className={`mt-2 text-xs ${
                    data.latencia_p95_pior_ms > data.meta_latencia_ms
                      ? "text-alerta"
                      : "text-tinta-fraca"
                  }`}
                >
                  Meta da linha: {data.meta_latencia_ms} ms.{" "}
                  {data.latencia_p95_pior_ms > data.meta_latencia_ms
                    ? "Acima da meta."
                    : "Dentro da meta."}
                </p>
              )}
              <dl className="mt-4 space-y-1 border-t border-filete pt-3 text-xs">
                <ItemLista rotulo="sinais emitidos" valor={data.sinais_emitidos} />
                <ItemLista
                  rotulo="sinais que falharam"
                  valor={data.sinais_falhos}
                  alerta={data.sinais_falhos > 0}
                />
                <ItemLista rotulo="indeterminadas" valor={data.total_indeterminadas} />
                <ItemLista rotulo="FPS mínimo" valor={data.fps_min ?? "—"} />
              </dl>
              <p className="mt-3 text-[11px] leading-snug text-tinta-tenue">
                Mede do primeiro frame em que a peça apareceu até o sinal sair — inclui o
                tempo que ela ficou em cena.
              </p>
            </Cartao>
          </div>

          {data.serie.length > 0 && (
            <Cartao>
              <Rotulo>Por dia</Rotulo>
              <Serie serie={data.serie} />
            </Cartao>
          )}
        </div>
      )}
    </Pagina>
  );
}

function Serie({ serie }: { serie: SerieDia[] }) {
  const maior = Math.max(...serie.map((d) => d.pecas), 1);
  return (
    <div className="mt-3 flex items-end gap-1 overflow-x-auto pb-1" style={{ height: 120 }}>
      {serie.map((d) => (
        <div key={d.dia} className="flex w-8 shrink-0 flex-col items-center gap-1">
          <div className="flex w-full flex-1 flex-col justify-end">
            {/* Empilhado: o topo em --alerta é a parte não conforme do dia. */}
            <div
              className="w-full bg-alerta"
              style={{ height: `${(d.nao_conformes / maior) * 100}%` }}
            />
            <div
              className="w-full bg-filete-forte"
              style={{ height: `${((d.pecas - d.nao_conformes) / maior) * 100}%` }}
            />
          </div>
          <span className="text-[10px] text-tinta-tenue">{d.dia.slice(5)}</span>
        </div>
      ))}
    </div>
  );
}

function Kpi({
  rotulo,
  valor,
  destaque,
}: {
  rotulo: string;
  valor: string;
  destaque?: boolean;
}) {
  return (
    <Cartao>
      <p className="text-xs text-tinta-tenue">{rotulo}</p>
      <p className={`mt-1 font-mono text-2xl ${destaque ? "text-alerta" : "text-tinta"}`}>
        {valor}
      </p>
    </Cartao>
  );
}

function ItemLista({
  rotulo,
  valor,
  alerta,
}: {
  rotulo: string;
  valor: string | number;
  alerta?: boolean;
}) {
  return (
    <div className="flex justify-between gap-3">
      <dt className="text-tinta-tenue">{rotulo}</dt>
      <dd className={`font-mono ${alerta ? "text-alerta" : "text-tinta"}`}>{valor}</dd>
    </div>
  );
}
