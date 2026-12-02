import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import QRCode from "qrcode";
import { useEffect, useRef, useState } from "react";

import { api } from "@/api/client";
import { Alerta, Botao, Cartao, Rotulo } from "@/components/ui";

interface PonteSaida {
  projeto_id: number;
  aberta: boolean;
  aberta_ate: string | null;
  restam_s: number;
  link_fixo: string | null;
}

const DURACOES = [
  { minutos: 60, rotulo: "1 h" },
  { minutos: 120, rotulo: "2 h" },
  { minutos: 240, rotulo: "4 h" },
] as const;

/**
 * QR fixo da apresentação: o que vai impresso no slide.
 *
 * O convite comum (painel acima) morre em minutos e o endereço do túnel muda a
 * cada abertura, então não dá para imprimir. Este QR aponta sempre para o mesmo
 * link (`<site público>/banca`). Esse link encaminha para o túnel do dia, e lá
 * `/api/ponte` gera um convite novo para cada celular.
 *
 * A trava é a janela: fora dela, quem escaneia vê "demonstração encerrada" e
 * não recebe nada. Por isso ela tem hora para fechar sozinha.
 */
export function PainelPonte({ projetoId }: { projetoId: number | undefined }) {
  const cliente = useQueryClient();
  const [duracao, setDuracao] = useState<number>(120);
  const refCanvas = useRef<HTMLCanvasElement>(null);
  const [agora, setAgora] = useState(() => Date.now());

  const estado = useQuery({
    queryKey: ["ponte", projetoId],
    queryFn: () => api<PonteSaida>(`/projetos/${projetoId}/playground/ponte`),
    enabled: projetoId !== undefined,
    // Outra aba (ou outro projeto) pode abrir a janela e fechar esta.
    refetchInterval: 30_000,
  });

  const mudar = useMutation({
    mutationFn: (acao: "abrir" | "encerrar") =>
      api<PonteSaida>(
        `/projetos/${projetoId}/playground/ponte${acao === "abrir" ? `?minutos=${duracao}` : ""}`,
        { method: acao === "abrir" ? "POST" : "DELETE" },
      ),
    onSuccess: (dados) => {
      // Abrir aqui fecha a de outro projeto: invalida todas, não só esta.
      cliente.invalidateQueries({ queryKey: ["ponte"] });
      cliente.setQueryData(["ponte", projetoId], dados);
    },
  });

  const ponte = estado.data;
  const link = ponte?.link_fixo ?? "";
  // O fim vem do servidor; o relógio daqui só faz a contagem andar na tela.
  const fim = ponte?.aberta && ponte.aberta_ate ? Date.parse(ponte.aberta_ate) : 0;
  const restam = fim ? Math.max(0, Math.ceil((fim - agora) / 1000)) : 0;
  const aberta = restam > 0;

  useEffect(() => {
    if (!fim) return;
    const t = setInterval(() => setAgora(Date.now()), 1000);
    return () => clearInterval(t);
  }, [fim]);

  useEffect(() => {
    if (!link || !refCanvas.current) return;
    // Alta correção: este QR vai num slide projetado, lido de longe e torto.
    QRCode.toCanvas(refCanvas.current, link, {
      width: 168,
      margin: 1,
      errorCorrectionLevel: "H",
      color: { dark: "#14120f", light: "#ffffff" },
    }).catch(() => undefined);
  }, [link]);

  function baixarPng() {
    // Gerado à parte e grande: o canvas da tela fica borrado ao ampliar no slide.
    QRCode.toDataURL(link, { width: 1024, margin: 2, errorCorrectionLevel: "H" })
      .then((dados) => {
        const a = document.createElement("a");
        a.href = dados;
        a.download = "qr_banca.png";
        a.click();
      })
      .catch(() => undefined);
  }

  const horaFim = fim
    ? new Date(fim).toLocaleTimeString("pt-BR", { hour: "2-digit", minute: "2-digit" })
    : "";

  return (
    <Cartao>
      <Rotulo>QR fixo da apresentação</Rotulo>
      <p className="mt-2 text-xs leading-snug text-tinta-fraca">
        Um QR só, para imprimir no slide. Ele leva cada celular a um convite novo deste projeto,
        mas só enquanto a demonstração estiver aberta.
      </p>

      {link ? (
        // Empilhado: a coluna do Playground é estreita, e lado a lado o link
        // virava uma tira de uma letra por linha.
        <div className="mt-3 space-y-2">
          <canvas ref={refCanvas} className="rounded border border-filete" />
          <div className="space-y-2">
            <p className="break-all font-mono text-[11px] leading-snug text-tinta-fraca">{link}</p>
            <button
              onClick={baixarPng}
              className="rounded border border-filete-forte px-2 py-1 text-xs text-tinta-fraca"
            >
              baixar PNG para o slide
            </button>
          </div>
        </div>
      ) : (
        estado.isSuccess && (
          <p className="mt-3 text-[11px] leading-snug text-tinta-tenue">
            Defina <span className="font-mono">SITE_PUBLICO</span> no{" "}
            <span className="font-mono">.env</span> para ver aqui o QR do slide.
          </p>
        )
      )}

      <div className="mt-4 border-t border-filete pt-3">
        <p className={`text-sm ${aberta ? "text-acento" : "text-tinta-fraca"}`}>
          {aberta
            ? `Aberta até ${horaFim} — fecha em ${Math.floor(restam / 3600)}h${String(
                Math.floor((restam % 3600) / 60),
              ).padStart(2, "0")}`
            : "Fechada: quem escanear vê “demonstração encerrada”."}
        </p>

        <div className="mt-2.5 flex items-center gap-2">
          <span className="text-[11px] text-tinta-tenue">Abrir por</span>
          {DURACOES.map((d) => (
            <button
              key={d.minutos}
              onClick={() => setDuracao(d.minutos)}
              className={`rounded border px-2 py-1 text-xs ${
                duracao === d.minutos
                  ? "border-acento-borda bg-acento-leve text-acento"
                  : "border-filete-forte text-tinta-fraca"
              }`}
            >
              {d.rotulo}
            </button>
          ))}
        </div>

        <div className="mt-2.5 flex flex-wrap gap-2">
          <Botao
            onClick={() => mudar.mutate("abrir")}
            disabled={projetoId === undefined || mudar.isPending}
          >
            {aberta ? "Reabrir com esse prazo" : "Abrir demonstração"}
          </Botao>
          {aberta && (
            <Botao
              variante="secundario"
              onClick={() => mudar.mutate("encerrar")}
              disabled={mudar.isPending}
            >
              Encerrar agora
            </Botao>
          )}
        </div>

        {mudar.isError && (
          <div className="mt-2.5">
            <Alerta>{(mudar.error as Error).message}</Alerta>
          </div>
        )}

        <p className="mt-3 text-[11px] leading-snug text-tinta-tenue">
          Abrir aqui fecha a de qualquer outro projeto: o QR leva a um lugar só. O link fixo só
          alcança esta máquina com o túnel aberto e publicado (
          <span className="font-mono">publicar_site.py --tunel</span>).
        </p>
      </div>
    </Cartao>
  );
}
