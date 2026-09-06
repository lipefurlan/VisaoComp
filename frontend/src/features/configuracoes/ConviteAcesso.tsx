import { useMutation } from "@tanstack/react-query";
import QRCode from "qrcode";
import { useEffect, useRef, useState } from "react";

import { ErroApi, api } from "@/api/client";
import { Alerta, Botao, Cartao, Rotulo } from "@/components/ui";

interface ConviteAcesso {
  empresa_id: number;
  ticket: string;
  expira_em_s: number;
  perfil: string;
  caminho: string;
}

const MINUTOS = [30, 120, 240] as const;

const DESTINOS = [
  { valor: "/inspecao", texto: "Inspeção ao vivo" },
  { valor: "/dashboard", texto: "Dashboard" },
  { valor: "/", texto: "Ambiente (a tela inicial)" },
] as const;

/**
 * QR do telão: quem aponta cria a própria conta e cai direto na tela escolhida
 * (ADR-011).
 *
 * Diferente do convite do celular, que abre uma função só. Este cria CONTA — a
 * pessoa passa a existir no sistema, com nome próprio, e o histórico registra
 * o que ela fez. O perfil é sempre operador e isso não é ajustável aqui: não
 * existe caminho que crie um admin por convite.
 */
export function PainelConviteAcesso() {
  const [minutos, setMinutos] = useState<number>(120);
  const [destino, setDestino] = useState<string>("/inspecao");
  const [base, setBase] = useState("");
  const [convite, setConvite] = useState<ConviteAcesso | null>(null);
  const [expiraEm, setExpiraEm] = useState(0);
  const [agora, setAgora] = useState(() => Date.now());
  const [copiado, setCopiado] = useState(false);
  const refCanvas = useRef<HTMLCanvasElement>(null);

  const emitir = useMutation({
    mutationFn: () =>
      api<ConviteAcesso>(
        `/convites-acesso?minutos=${minutos}&destino=${encodeURIComponent(destino)}`,
        { method: "POST" },
      ),
    onSuccess: (d) => {
      setConvite(d);
      // Guarda o INSTANTE, não um contador: aba em segundo plano atrasa o
      // relógio e mostraria "faltam 40 min" num convite já vencido.
      setExpiraEm(Date.now() + d.expira_em_s * 1000);
      setCopiado(false);
    },
  });

  const url = convite ? (base || window.location.origin) + convite.caminho : "";
  const restam = Math.max(0, Math.ceil((expiraEm - agora) / 1000));

  useEffect(() => {
    if (!url || !refCanvas.current) return;
    // 260 px: este QR é lido do fundo da sala, projetado, não da mão.
    QRCode.toCanvas(refCanvas.current, url, {
      width: 260,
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
      <Rotulo>QR do telão — acesso à plataforma</Rotulo>
      <p className="mt-2 max-w-2xl text-xs leading-snug text-tinta-fraca">
        Quem apontar a câmera cria a própria conta e cai direto na tela escolhida. A conta
        entra como <b>operador</b>: inspeciona ao vivo e vê as próprias sessões, mas não
        apaga dataset, não dispara treino e não mexe em usuários.
      </p>

      <div className="mt-3 space-y-2.5">
        <label className="block">
          <span className="text-[11px] text-tinta-tenue">
            Endereço público (o do túnel; vazio = esta máquina)
          </span>
          <input
            value={base}
            onChange={(e) => setBase(e.target.value.trim().replace(/\/+$/, ""))}
            placeholder="https://algo.trycloudflare.com"
            className="mt-1 w-full rounded border border-filete-forte bg-superficie-2 px-2.5 py-1.5 text-sm"
          />
        </label>

        <label className="block">
          <span className="text-[11px] text-tinta-tenue">Cai em qual tela</span>
          <select
            value={destino}
            onChange={(e) => setDestino(e.target.value)}
            className="mt-1 w-full rounded border border-filete-forte bg-superficie-2 px-2.5 py-1.5 text-sm"
          >
            {DESTINOS.map((d) => (
              <option key={d.valor} value={d.valor}>
                {d.texto}
              </option>
            ))}
          </select>
        </label>

        <div className="flex flex-wrap items-center gap-2">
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
              {m >= 60 ? `${m / 60} h` : `${m} min`}
            </button>
          ))}
        </div>

        <Botao onClick={() => emitir.mutate()} disabled={emitir.isPending}>
          {convite ? "Gerar outro QR" : "Gerar QR"}
        </Botao>
      </div>

      {emitir.error && (
        <div className="mt-3">
          <Alerta>
            {emitir.error instanceof ErroApi ? emitir.error.message : "Falha ao gerar."}
          </Alerta>
        </div>
      )}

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
            Enquanto o túnel estiver aberto, quem tiver este link entra — não só quem está na
            sala. Por isso a validade é curta e o perfil é o mais fraco que serve. Feche o
            túnel assim que a apresentação terminar.
          </p>
        </div>
      )}
    </Cartao>
  );
}
