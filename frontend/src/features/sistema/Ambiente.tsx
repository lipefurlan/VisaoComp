import { useQuery } from "@tanstack/react-query";

import { api } from "@/api/client";

interface AmbienteApi {
  python: string;
  plataforma: string;
  torch_versao: string | null;
  torch_cuda: string | null;
  cuda_disponivel: boolean;
  gpu_nome: string | null;
  vram_total_gb: number | null;
  vram_livre_gb: number | null;
  ultralytics_versao: string | null;
  opencv_versao: string | null;
  motivo_indisponivel: string | null;
}

export function Ambiente() {
  const { data, isPending, error } = useQuery({
    queryKey: ["ambiente"],
    queryFn: () => api<AmbienteApi>("/sistema/ambiente"),
    refetchInterval: 10_000, // a VRAM livre muda quando um treino sobe
  });

  return (
    <div className="px-8 py-10">
      <h1 className="text-xl font-semibold text-tinta">Ambiente</h1>
      <p className="mt-1 text-sm text-tinta-fraca">
        O que a máquina oferece para treinar e inspecionar.
      </p>

      {isPending && <p className="mt-6 text-sm text-tinta-tenue">Consultando…</p>}

      {error && (
        <p
          role="alert"
          className="mt-6 max-w-lg rounded border border-alerta-borda bg-alerta-leve px-3 py-2 text-sm text-alerta"
        >
          {error instanceof Error ? error.message : "Falha ao consultar o ambiente."}
        </p>
      )}

      {data && (
        <div className="mt-6 max-w-2xl space-y-4">
          <section className="rounded border border-filete bg-superficie p-5">
            <h2 className="text-xs font-medium uppercase tracking-wide text-tinta-tenue">
              Aceleração por GPU
            </h2>

            {data.cuda_disponivel ? (
              <>
                <p className="mt-2 text-lg font-medium text-tinta">{data.gpu_nome}</p>
                <div className="mt-4 flex gap-8">
                  <Medida
                    rotulo="VRAM livre"
                    valor={`${data.vram_livre_gb?.toFixed(2)} GB`}
                    apoio={`de ${data.vram_total_gb?.toFixed(2)} GB`}
                  />
                  <Medida rotulo="CUDA" valor={data.torch_cuda ?? "—"} apoio="do torch" />
                </div>
              </>
            ) : (
              <p
                role="alert"
                className="mt-2 rounded border border-alerta-borda bg-alerta-leve px-3 py-2 text-sm text-alerta"
              >
                {data.motivo_indisponivel ?? "CUDA indisponível."}
              </p>
            )}
          </section>

          <section className="rounded border border-filete bg-superficie p-5">
            <h2 className="text-xs font-medium uppercase tracking-wide text-tinta-tenue">
              Versões
            </h2>
            <dl className="mt-3 grid grid-cols-2 gap-x-8 gap-y-2 text-sm">
              <Versao rotulo="Python" valor={data.python} />
              <Versao rotulo="Sistema" valor={data.plataforma} />
              <Versao rotulo="torch" valor={data.torch_versao} />
              <Versao rotulo="Ultralytics" valor={data.ultralytics_versao} />
              <Versao rotulo="OpenCV" valor={data.opencv_versao} />
            </dl>
          </section>
        </div>
      )}
    </div>
  );
}

function Medida({ rotulo, valor, apoio }: { rotulo: string; valor: string; apoio: string }) {
  return (
    <div>
      <p className="text-xs text-tinta-tenue">{rotulo}</p>
      <p className="font-mono text-xl text-tinta">{valor}</p>
      <p className="text-xs text-tinta-tenue">{apoio}</p>
    </div>
  );
}

function Versao({ rotulo, valor }: { rotulo: string; valor: string | null }) {
  return (
    <div className="flex justify-between gap-4 border-b border-filete pb-2">
      <dt className="text-tinta-fraca">{rotulo}</dt>
      <dd className={valor ? "font-mono text-tinta" : "text-tinta-tenue"}>
        {valor ?? "não instalado"}
      </dd>
    </div>
  );
}
