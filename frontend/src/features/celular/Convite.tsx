import { useMutation } from "@tanstack/react-query";
import QRCode from "qrcode";
import { useEffect, useRef, useState } from "react";

import { api } from "@/api/client";
import { Botao, Cartao, Rotulo } from "@/components/ui";

interface ConviteSaida {
  projeto_id: number;
  ticket: string;
  expira_em_s: number;
  caminho: string;
}

const MINUTOS = [15, 30, 60] as const;

/**
 * Convite para a tela do celular (ADR-008).
 *
 * Existe porque as alternativas eram piores: dar usuário e senha para a banca,
 * ou deixar a plataforma aberta na internet sem porteiro nenhum. O convite vale
 * minutos, vale para uma rota só, e quem o recebe não pode gerar outro.
 *
 * O QR é desenhado no próprio navegador, sem serviço externo: o ensaio da banca
 * é feito com o Wi-Fi desligado de propósito.
 */
export function PainelConvite({ projetoId }: { projetoId: number | undefined }) {
  const [minutos, setMinutos] = useState<number>(30);
  const [base, setBase] = useState("");
  const [convite, setConvite] = useState<ConviteSaida | null>(null);
  const [expiraEm, setExpiraEm] = useState(0);
  const [agora, setAgora] = useState(() => Date.now());
  const [copiado, setCopiado] = useState(false);
  const refCanvas = useRef<HTMLCanvasElement>(null);

  const emitir = useMutation({
    mutationFn: (id: number) =>
      api<ConviteSaida>(`/projetos/${id}/playground/convite?minutos=${minutos}`, {
        method: "POST",
      }),
    onSuccess: (dados) => {
      setConvite(dados);
      // Guarda o INSTANTE de expiração, não o contador: um relógio que decresce
      // sozinho atrasa quando a aba fica em segundo plano, e na banca isso
      // mostraria "faltam 4 min" num convite já vencido.
      setExpiraEm(Date.now() + dados.expira_em_s * 1000);
      setCopiado(false);
    },
  });

  const url = convite ? (base || window.location.origin) + convite.caminho : "";
  const restam = Math.max(0, Math.ceil((expiraEm - agora) / 1000));

  useEffect(() => {
    if (!url || !refCanvas.current) return;
    // Correção de erro média: o QR é lido de longe, na mão, com a tela em
    // ângulo. Vale a redundância a mais.
    QRCode.toCanvas(refCanvas.current, url, {
      width: 224,
      margin: 1,
      errorCorrectionLevel: "M",
      color: { dark: "#14120f", light: "#ffffff" },
    }).catch(() => undefined);
  }, [url]);

  useEffect(() => {
    if (!expiraEm) return;
    const t = setInterval(() => setAgora(Date.now()), 1000);
    return () => clearInterval(t);
  }, [expiraEm]);

  return (
    <Cartao>
      <Rotulo>Testar pelo celular</Rotulo>
      <p className="mt-2 text-xs leading-snug text-tinta-fraca">
        Gera um convite curto para alguém apontar o próprio celular. Ele abre só esta função —
        não dá acesso a imagens, treinos, painel nem histórico.
      </p>

      <div className="mt-3 space-y-2.5">
        <label className="block">
          <span className="text-[11px] text-tinta-tenue">
            Endereço público (vazio = o endereço desta máquina)
          </span>
          <input
            value={base}
            onChange={(ev) => setBase(ev.target.value.trim().replace(/\/+$/, ""))}
            placeholder="https://detecta.seudominio.com.br"
            className="mt-1 w-full rounded border border-filete-forte bg-superficie-2 px-2.5 py-1.5 text-sm"
          />
        </label>

        <div className="flex items-center gap-2">
          <span className="text-[11px] text-tinta-tenue">Vale por</span>
          {MINUTOS.map((m) => (
            <button
              key={m}
              onClick={() => setMinutos(m)}
              className={`rounded border px-2 py-1 text-xs ${
                minutos === m
                  ? "border-acento-borda bg-acento-leve text-acento"
                  : "border-filete-forte text-tinta-fraca"
              }`}
            >
              {m} min
            </button>
          ))}
        </div>

        <Botao
          onClick={() => projetoId !== undefined && emitir.mutate(projetoId)}
          disabled={projetoId === undefined || emitir.isPending}
        >
          {convite ? "Gerar outro convite" : "Gerar convite"}
        </Botao>
      </div>

      {convite && (
        <div className="mt-4 border-t border-filete pt-4">
          <div className="flex flex-wrap items-start gap-4">
            <canvas ref={refCanvas} className="rounded border border-filete" />
            <div className="min-w-0 flex-1">
              <p className="break-all font-mono text-[11px] leading-snug text-tinta-fraca">
                {url}
              </p>
              <div className="mt-2 flex flex-wrap items-center gap-2">
                <button
                  onClick={() => navigator.clipboard?.writeText(url).then(() => setCopiado(true))}
                  className="rounded border border-filete-forte px-2 py-1 text-xs text-tinta-fraca"
                >
                  {copiado ? "copiado" : "copiar link"}
                </button>
                <span
                  className={`font-mono text-xs ${
                    restam === 0 ? "text-alerta" : "text-tinta-tenue"
                  }`}
                >
                  {restam === 0
                    ? "expirado"
                    : `expira em ${Math.floor(restam / 60)}:${String(restam % 60).padStart(2, "0")}`}
                </span>
              </div>
            </div>
          </div>

          <p className="mt-3 text-[11px] leading-snug text-tinta-tenue">
            O navegador do celular só libera a câmera em HTTPS. Pelo IP da rede local ele
            recusa, e não há configuração que mude isso — por isso o endereço público.
          </p>
        </div>
      )}
    </Cartao>
  );
}
