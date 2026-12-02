import { useMutation } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";

import { ErroApi } from "@/api/client";
import { Alerta, Cartao, Pagina, Rotulo, Vazio, pct } from "@/components/ui";
import { PainelConvite } from "@/features/celular/Convite";
import { PainelPonte } from "@/features/celular/Ponte";
import { usarProjeto, usarProjetos } from "@/features/imagens/api";
import { usarProjetoAtivo } from "@/features/imagens/selecao";

interface Deteccao {
  classe: string;
  eh_defeito: boolean;
  conf: number;
  x1: number;
  y1: number;
  x2: number;
  y2: number;
}

interface Predicao {
  modelo: string;
  modelo_versao: number;
  device: string;
  conf: number;
  largura: number;
  altura: number;
  tempo_ms: number;
  deteccoes: Deteccao[];
}

export function Playground() {
  const { data: projetos } = usarProjetos();
  const projetoId = usarProjetoAtivo();
  const { data: projeto } = usarProjeto(projetoId);

  const [conf, setConf] = useState(0.25);
  const [previa, setPrevia] = useState<string | null>(null);
  const entradaRef = useRef<HTMLInputElement>(null);

  const predizer = useMutation({
    mutationFn: async (arquivo: File) => {
      const corpo = new FormData();
      corpo.append("arquivo", arquivo);
      const resposta = await fetch(
        `/api/projetos/${projetoId}/playground?conf=${conf}`,
        {
          method: "POST",
          body: corpo,
          headers: cabecalhoAuth(),
        },
      );
      if (!resposta.ok) {
        const corpoErro = await resposta.json().catch(() => ({}));
        throw new ErroApi(resposta.status, corpoErro.detail ?? "Falha na predição");
      }
      return (await resposta.json()) as Predicao;
    },
  });

  // Solta a URL do blob ao trocar de imagem: sem isso vaza memória a cada teste.
  useEffect(() => () => { if (previa) URL.revokeObjectURL(previa); }, [previa]);

  function escolher(arquivo: File | undefined) {
    if (!arquivo) return;
    setPrevia((antiga) => {
      if (antiga) URL.revokeObjectURL(antiga);
      return URL.createObjectURL(arquivo);
    });
    predizer.mutate(arquivo);
  }

  if (!projetos?.length) {
    return (
      <Pagina titulo="Playground">
        <Vazio>Crie um projeto antes.</Vazio>
      </Pagina>
    );
  }

  const semModelo = projeto && projeto.modelo_ativo_id === null;
  const cor = (nome: string) =>
    projeto?.classes.find((c) => c.nome === nome)?.cor ?? "#888888";

  return (
    <Pagina
      titulo="Playground"
      descricao="Jogue uma foto e veja o que o modelo ativo enxerga. Nada é gravado."
    >
      {semModelo && (
        <div className="mt-6 max-w-2xl">
          <Vazio>
            Nenhum modelo ativo neste projeto. Conclua um treino e ative o resultado em
            “Modelos”.
          </Vazio>
        </div>
      )}

      {!semModelo && (
        <div className="mt-6 grid max-w-5xl gap-4 lg:grid-cols-[minmax(0,1fr)_260px]">
          <div className="min-w-0">
            <div className="flex flex-wrap items-end gap-4">
              <div>
                <input
                  ref={entradaRef}
                  type="file"
                  accept=".jpg,.jpeg,.png,.bmp"
                  onChange={(e) => escolher(e.target.files?.[0])}
                  className="hidden"
                />
                <button
                  onClick={() => entradaRef.current?.click()}
                  className="rounded bg-acento px-4 py-2 text-sm font-medium text-canvas"
                >
                  Escolher imagem
                </button>
              </div>
              <label className="text-xs text-tinta-tenue">
                Confiança mínima
                <input
                  type="range"
                  min={0.05}
                  max={0.9}
                  step={0.05}
                  value={conf}
                  onChange={(e) => setConf(Number(e.target.value))}
                  className="ml-2 align-middle"
                />
                <span className="ml-2 font-mono text-tinta">{conf.toFixed(2)}</span>
              </label>
            </div>

            {predizer.isPending && (
              <p className="mt-4 text-sm text-tinta-tenue">
                Analisando… a primeira imagem depois de trocar de modelo demora mais, porque a
                GPU está aquecendo.
              </p>
            )}

            {predizer.error && (
              <div className="mt-4">
                <Alerta>
                  {predizer.error instanceof ErroApi
                    ? predizer.error.message
                    : "Falha ao analisar."}
                </Alerta>
              </div>
            )}

            {previa && (
              <div className="relative mt-4 inline-block max-w-full overflow-hidden rounded border border-filete bg-superficie">
                <img src={previa} alt="Imagem enviada" className="block max-w-full" />
                {predizer.data && (
                  <svg
                    viewBox={`0 0 ${predizer.data.largura} ${predizer.data.altura}`}
                    className="absolute inset-0 h-full w-full"
                    aria-hidden
                  >
                    {predizer.data.deteccoes.map((d, n) => (
                      <g key={n}>
                        <rect
                          x={d.x1}
                          y={d.y1}
                          width={d.x2 - d.x1}
                          height={d.y2 - d.y1}
                          fill="none"
                          stroke={cor(d.classe)}
                          strokeWidth={Math.max(2, predizer.data!.largura / 300)}
                        />
                        <text
                          x={d.x1 + 4}
                          y={d.y1 - 6}
                          fill={cor(d.classe)}
                          fontSize={Math.max(12, predizer.data!.largura / 45)}
                          fontFamily="monospace"
                        >
                          {d.classe} {(d.conf * 100).toFixed(0)}%
                        </text>
                      </g>
                    ))}
                  </svg>
                )}
              </div>
            )}
          </div>

          <aside className="space-y-4">
            {predizer.data && (
              <>
                <Cartao>
                  <Rotulo>Resultado</Rotulo>
                  <p className="mt-2 text-2xl font-medium text-tinta">
                    {predizer.data.deteccoes.length}
                    <span className="ml-1.5 text-sm font-normal text-tinta-fraca">
                      {predizer.data.deteccoes.length === 1 ? "detecção" : "detecções"}
                    </span>
                  </p>
                  <p className="mt-2 text-xs text-tinta-tenue">
                    {predizer.data.modelo} · {predizer.data.tempo_ms} ms ·{" "}
                    {predizer.data.device === "cpu" ? "CPU" : "GPU"}
                  </p>
                  {predizer.data.device === "cpu" && (
                    <p className="mt-1 text-[11px] leading-snug text-tinta-tenue">
                      Rodou em CPU porque há um treino usando a GPU. O resultado é o mesmo, só
                      mais lento.
                    </p>
                  )}
                </Cartao>

                {predizer.data.deteccoes.length > 0 && (
                  <Cartao>
                    <Rotulo>Detecções</Rotulo>
                    <ul className="mt-2 space-y-1.5">
                      {predizer.data.deteccoes.map((d, n) => (
                        <li key={n} className="flex items-center gap-2 text-xs">
                          <span
                            className="h-2.5 w-2.5 shrink-0 rounded"
                            style={{ background: cor(d.classe) }}
                            aria-hidden
                          />
                          <span className="flex-1 truncate text-tinta-fraca">{d.classe}</span>
                          <span className="font-mono text-tinta">{pct(d.conf)}</span>
                        </li>
                      ))}
                    </ul>
                    {predizer.data.deteccoes.some((d) => d.eh_defeito) && (
                      // Não conformidade é a única coisa aqui que pede ação.
                      <p className="mt-3 rounded border border-alerta-borda bg-alerta-leve px-2 py-1.5 text-[11px] text-alerta">
                        Há detecção de classe marcada como defeito.
                      </p>
                    )}
                  </Cartao>
                )}
              </>
            )}

            <p className="text-[11px] leading-snug text-tinta-tenue">
              O playground não grava nada e não cria dataset. Serve para conferir rapidamente se
              o modelo ativo está enxergando o que você espera antes de levá-lo para a linha.
            </p>

            <PainelConvite projetoId={projetoId} />
            <PainelPonte projetoId={projetoId} />
          </aside>
        </div>
      )}
    </Pagina>
  );
}

/** Lê o token do mesmo lugar que o cliente HTTP, sem duplicar o estado. */
function cabecalhoAuth(): Record<string, string> {
  try {
    const bruto = localStorage.getItem("visaocomp.auth");
    const token = bruto ? JSON.parse(bruto)?.state?.token : null;
    return token ? { Authorization: `Bearer ${token}` } : {};
  } catch {
    return {};
  }
}
