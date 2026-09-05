import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { api } from "@/api/client";
import { Botao, Pagina, Vazio, duracao } from "@/components/ui";
import { usarAuth } from "@/features/auth/estado";

interface SessaoResumo {
  id: number;
  projeto_id: number;
  linha_id: number | null;
  modo: string;
  origem: string;
  status: string;
  iniciada_em: string;
  encerrada_em: string | null;
  total_pecas: number;
  total_nc: number;
  total_indeterminadas: number;
  por_classe_json: Record<string, number>;
  fps_medio: number | null;
  latencia_decisao_p50_ms: number | null;
  latencia_decisao_p95_ms: number | null;
  sinais_emitidos: number;
  sinais_falhos: number;
}

export function Historico() {
  const [dias, setDias] = useState(30);
  const [incluirDemo, setIncluirDemo] = useState(false);
  const token = usarAuth((e) => e.token);
  const { data: sessoes, isPending } = useQuery({
    queryKey: ["sessoes", dias, incluirDemo],
    queryFn: () => api<SessaoResumo[]>(`/sessoes?dias=${dias}&incluir_demo=${incluirDemo}`),
  });

  async function baixarCsv() {
    // `fetch` em vez de <a download>: o endpoint exige o Bearer, e um link
    // simples não carrega cabeçalho.
    const resposta = await fetch(
      `/api/exportacoes/eventos.csv?dias=${dias}&incluir_demo=${incluirDemo}`,
      { headers: token ? { Authorization: `Bearer ${token}` } : {} },
    );
    if (!resposta.ok) return;
    const blob = await resposta.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "eventos.csv";
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <Pagina
      titulo="Histórico"
      descricao="Toda sessão de inspeção, com os números que ela produziu."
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
          <Botao variante="secundario" onClick={baixarCsv}>
            Exportar CSV
          </Botao>
        </div>
      }
    >
      {isPending && <p className="mt-6 text-sm text-tinta-tenue">Carregando…</p>}
      {sessoes && sessoes.length === 0 && (
        <Vazio>Nenhuma sessão neste período.</Vazio>
      )}

      {sessoes && sessoes.length > 0 && (
        <div className="mt-6 max-w-5xl overflow-x-auto rounded border border-filete bg-superficie">
          <table className="w-full text-xs">
            <thead>
              <tr className="border-b border-filete text-left text-tinta-tenue">
                <th className="px-3 py-2 font-medium">sessão</th>
                <th className="px-3 py-2 font-medium">início</th>
                <th className="px-3 py-2 font-medium">duração</th>
                <th className="px-3 py-2 font-medium">peças</th>
                <th className="px-3 py-2 font-medium">NC</th>
                <th className="px-3 py-2 font-medium">taxa</th>
                <th className="px-3 py-2 font-medium">FPS</th>
                <th className="px-3 py-2 font-medium">resposta p95</th>
                <th className="px-3 py-2 font-medium">sinais</th>
              </tr>
            </thead>
            <tbody>
              {sessoes.map((s) => {
                const segundos = s.encerrada_em
                  ? (new Date(s.encerrada_em).getTime() - new Date(s.iniciada_em).getTime()) / 1000
                  : null;
                const taxa = s.total_pecas ? (100 * s.total_nc) / s.total_pecas : 0;
                return (
                  <tr key={s.id} className="border-b border-filete last:border-0">
                    <td className="px-3 py-1.5 font-mono text-tinta-tenue">
                      #{s.id}
                      {s.origem === "demo" && (
                        <span className="ml-1.5 text-[10px] text-tinta-tenue">demo</span>
                      )}
                    </td>
                    <td className="px-3 py-1.5 text-tinta-fraca">
                      {new Date(s.iniciada_em).toLocaleString("pt-BR")}
                    </td>
                    <td className="px-3 py-1.5 font-mono text-tinta-tenue">
                      {duracao(segundos)}
                    </td>
                    <td className="px-3 py-1.5 font-mono text-tinta">{s.total_pecas}</td>
                    <td
                      className={`px-3 py-1.5 font-mono ${
                        s.total_nc > 0 ? "text-alerta" : "text-tinta-tenue"
                      }`}
                    >
                      {s.total_nc}
                    </td>
                    <td className="px-3 py-1.5 font-mono text-tinta-fraca">
                      {taxa.toFixed(1)}%
                    </td>
                    <td className="px-3 py-1.5 font-mono text-tinta-tenue">
                      {s.fps_medio ?? "—"}
                    </td>
                    <td className="px-3 py-1.5 font-mono text-tinta-tenue">
                      {s.latencia_decisao_p95_ms
                        ? `${(s.latencia_decisao_p95_ms / 1000).toFixed(1)} s`
                        : "—"}
                    </td>
                    <td className="px-3 py-1.5 font-mono text-tinta-tenue">
                      {s.sinais_emitidos}
                      {s.sinais_falhos > 0 && (
                        <span className="text-alerta"> ({s.sinais_falhos} falhos)</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      <p className="mt-4 max-w-2xl text-[11px] leading-snug text-tinta-tenue">
        Sessões marcadas “demo” são demonstrações e ficam fora dos números por padrão. O
        DETEKTA misturava dado simulado com real e ninguém sabia distinguir — aqui a
        separação é explícita.
      </p>
    </Pagina>
  );
}
