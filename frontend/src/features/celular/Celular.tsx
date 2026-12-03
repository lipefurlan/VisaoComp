import { useCallback, useEffect, useRef, useState } from "react";

import { Marca } from "@/components/Marca";
import { usarProjeto, usarProjetos } from "@/features/imagens/api";

/**
 * Convite da URL: `/celular?p=<projeto>&c=<ticket>` (ADR-008).
 *
 * Lido uma vez, fora do componente. Se existir, esta tela nunca chama rota
 * autenticada nenhuma - e o que permite entregar o link a um professor sem
 * entregar junto uma senha.
 */
const CONVITE = (() => {
  const busca = new URLSearchParams(window.location.search);
  const projeto = Number(busca.get("p"));
  const ticket = busca.get("c");
  return ticket && Number.isInteger(projeto) && projeto > 0
    ? { projetoId: projeto, ticket }
    : null;
})();

interface ClasseDoConvite {
  nome: string;
  cor: string;
  eh_defeito: boolean;
}

interface ContextoConvite {
  projeto_id: number;
  projeto_nome: string;
  modelo: string | null;
  modelo_versao: number | null;
  classes: ClasseDoConvite[];
  conf_padrao: number;
  site_publico: string | null;
}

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
  device: string;
  largura: number;
  altura: number;
  tempo_ms: number;
  deteccoes: Deteccao[];
}

// Piso entre quadros. Não existe para poupar a rede — existe para poupar a GPU
// quando vários celulares apontam ao mesmo tempo na banca. A 120 ms, três
// aparelhos pedem ~25 predições por segundo, e o modelo faz uma em 17 ms.
//
// Custo medido de um ciclo, nesta máquina, em rede local:
//   desenhar no canvas ....  0,1 ms
//   comprimir o JPEG ......  2,8 ms  (640 px, qualidade 0,8, ~4 KB)
//   rede + modelo ......... 73 ms
//   ---------------------------------
//   total .................~76 ms  ->  o piso é quem manda, não o ciclo
//
// Com a aba em segundo plano o navegador estrangula o retorno do `toBlob` para
// ~1 s, e a cadência cai para 1/s. Isso é comportamento do navegador e é
// desejado: se o professor troca de aplicativo, para de pedir predição.
const PISO_MS = 120;
// Teto do recuo quando o servidor responde 429 ou a rede oscila.
const TETO_ESPERA_MS = 1500;
const LADO_ENVIO = 640;

/**
 * Modo demonstracao no celular (ADR-007, fase 8).
 *
 * Nao e WebRTC nem stream: captura um quadro, envia como JPEG e desenha as
 * caixas que voltam sobre o video ao vivo. O ritmo se ajusta ao que a rede
 * aguenta - em rede local fica perto do piso de 120 ms, por um tunel ruim
 * desacelera sozinho.
 *
 * `getUserMedia` so funciona em HTTPS ou localhost. Num celular pela rede local
 * o navegador recusa a camera; e por isso que a banca precisa do tunel.
 */
export function Celular() {
  // Com convite, nenhuma destas duas roda: `enabled: false` no hook de projeto
  // e a lista pedida so quando nao ha convite.
  const { data: projetos } = usarProjetos({ habilitado: CONVITE === null });
  const [contexto, setContexto] = useState<ContextoConvite | null>(null);
  const projetoId = CONVITE ? CONVITE.projetoId : projetos?.[0]?.id;
  const { data: projeto } = usarProjeto(CONVITE ? undefined : projetoId);

  const refVideo = useRef<HTMLVideoElement>(null);
  const refCanvas = useRef<HTMLCanvasElement>(null);
  const refFluxo = useRef<MediaStream | null>(null);

  const [ligada, setLigada] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const [predicao, setPredicao] = useState<Predicao | null>(null);
  // Tempo real de um ciclo completo: captura, envio, modelo e volta. É o
  // número honesto para mostrar na tela — não o do modelo isolado.
  const [cadencia, setCadencia] = useState<number | null>(null);
  // Confiança mínima. Abaixo dela a caixa nem é desenhada.
  //
  // Estava fixa em 0,35 — chute meu, e MENOR que o `conf_padrao` do projeto,
  // que é 0,5. Por isso apareciam caixas que o resto do sistema já descartaria:
  // o azul de um notebook virava "GEL Z2" com 43%.
  const [conf, setConf] = useState(0.7);

  const seguro = window.isSecureContext;

  const parar = useCallback(() => {
    // `track.stop()` em TODAS as tracks: sem isso a luz da câmera fica acesa e
    // o aparelho não libera o dispositivo para o próximo uso.
    refFluxo.current?.getTracks().forEach((t) => t.stop());
    refFluxo.current = null;
    setLigada(false);
    setPredicao(null);
  }, []);

  useEffect(() => parar, [parar]);

  useEffect(() => {
    if (!CONVITE) return;
    fetch(
      `/api/projetos/${CONVITE.projetoId}/playground/convite/contexto` +
        `?convite=${encodeURIComponent(CONVITE.ticket)}`,
    )
      .then((r) => (r.ok ? r.json() : Promise.reject(r.status)))
      .then((c: ContextoConvite) => {
        setContexto(c);
        // O ajuste do projeto vira o piso, nunca o teto: se ele for mais
        // exigente que o padrão da tela, manda ele.
        setConf((atual) => Math.max(atual, c.conf_padrao));
      })
      .catch((status) =>
        setErro(
          status === 401
            ? "Este convite expirou. Peça um novo QR code."
            : "Não consegui falar com o computador da bancada.",
        ),
      );
  }, []);

  async function ligar() {
    setErro(null);
    if (!seguro) {
      setErro(
        "O navegador só libera a câmera em HTTPS. Abra esta página pelo endereço seguro " +
          "do túnel, não pelo IP da rede local.",
      );
      return;
    }
    try {
      const fluxo = await navigator.mediaDevices.getUserMedia({
        // `environment` = câmera traseira: é com ela que se aponta para a peça.
        video: { facingMode: { ideal: "environment" }, width: 1280, height: 720 },
        audio: false,
      });
      refFluxo.current = fluxo;
      if (refVideo.current) {
        refVideo.current.srcObject = fluxo;
        await refVideo.current.play();
      }
      setLigada(true);
    } catch (e) {
      setErro(
        e instanceof Error && e.name === "NotAllowedError"
          ? "Permissão de câmera negada. Autorize nas configurações do navegador."
          : "Não consegui abrir a câmera deste aparelho.",
      );
    }
  }

  useEffect(() => {
    if (!ligada || projetoId === undefined) return;

    // Laço que se ajusta sozinho, em vez de intervalo fixo.
    //
    // O intervalo fixo de 330 ms era um chute meu com medo de vários celulares
    // disputando a GPU. Medido nesta máquina, o modelo leva 16 ms e a
    // ida-e-volta em rede local, 25 ms — o teto estava jogando fora 90% da
    // capacidade e a tela parecia travada.
    //
    // Agora: manda o quadro, ESPERA a resposta, e manda o próximo. O ritmo
    // passa a ser o que a rede aguenta, e não um número que eu inventei. Em
    // rede local fica perto do piso; por um túnel ruim ele desacelera sozinho,
    // que é exatamente o comportamento desejado.
    let vivo = true;
    let espera = PISO_MS;

    async function ciclo() {
      while (vivo) {
        const inicio = performance.now();
        const video = refVideo.current;
        const canvas = refCanvas.current;

        if (video && canvas && video.videoWidth) {
          try {
            const escala = LADO_ENVIO / Math.max(video.videoWidth, video.videoHeight);
            canvas.width = Math.round(video.videoWidth * escala);
            canvas.height = Math.round(video.videoHeight * escala);
            canvas.getContext("2d")?.drawImage(video, 0, 0, canvas.width, canvas.height);

            const blob = await new Promise<Blob | null>((ok) =>
              canvas.toBlob(ok, "image/jpeg", 0.8),
            );
            if (blob) {
              const corpo = new FormData();
              corpo.append("arquivo", blob, "quadro.jpg");
              const credencial = CONVITE
                ? `&convite=${encodeURIComponent(CONVITE.ticket)}`
                : "";
              const resposta = await fetch(
                `/api/projetos/${projetoId}/playground?conf=${conf}${credencial}`,
                {
                  method: "POST",
                  body: corpo,
                  // Com convite não vai cabeçalho: a autorização inteira está
                  // na URL, e ela vale só para esta rota.
                  headers: CONVITE ? {} : cabecalhoAuth(),
                },
              );
              if (resposta.ok) {
                setPredicao(await resposta.json());
                setCadencia(Math.round(performance.now() - inicio));
                espera = PISO_MS;
              } else if (resposta.status === 429) {
                // Teto de predições simultâneas no servidor: vários celulares
                // ao mesmo tempo. Recuar é melhor que insistir.
                espera = Math.min(espera * 2, TETO_ESPERA_MS);
              } else if (resposta.status === 401 && CONVITE) {
                setErro("O convite expirou. Peça um novo QR code.");
                parar();
                return;
              }
            }
          } catch {
            // Quadro perdido (rede oscilou). Recua e tenta de novo.
            espera = Math.min(espera * 2, TETO_ESPERA_MS);
          }
        }

        const gasto = performance.now() - inicio;
        if (gasto < espera) {
          await new Promise((ok) => setTimeout(ok, espera - gasto));
        }
      }
    }

    void ciclo();
    return () => {
      vivo = false;
    };
  }, [ligada, projetoId, conf, parar]);

  const classes = CONVITE ? contexto?.classes : projeto?.classes;
  const cor = (nome: string) => classes?.find((c) => c.nome === nome)?.cor ?? "#888888";
  // Filtra tambem no cliente: o quadro em voo quando o limite mudou chega
  // com o valor antigo, e a troca pareceria nao ter funcionado.
  const visiveis = (predicao?.deteccoes ?? []).filter((d) => d.conf >= conf);
  const temNC = visiveis.some((d) => d.eh_defeito);

  return (
    <div className="min-h-dvh bg-canvas px-4 py-6">
      <div className="mx-auto max-w-md">
        <h1 className="flex items-center gap-2 text-lg font-semibold text-tinta">
          <Marca />
          <span className="text-sm font-normal text-tinta-fraca">no celular</span>
        </h1>
        <p className="mt-1 text-xs leading-snug text-tinta-fraca">
          Aponte a câmera para uma peça. O modelo roda no computador da bancada; o celular
          só manda a imagem.
        </p>
        {CONVITE && contexto && (
          <p className="mt-1.5 font-mono text-[11px] text-tinta-tenue">
            {contexto.projeto_nome}
            {contexto.modelo
              ? ` · ${contexto.modelo} v${contexto.modelo_versao}`
              : " · nenhum modelo ativo"}
          </p>
        )}

        {!seguro && (
          <p
            role="alert"
            className="mt-4 rounded border border-alerta-borda bg-alerta-leve px-3 py-2 text-xs text-alerta"
          >
            Esta página não está num endereço seguro (HTTPS). O navegador não vai liberar a
            câmera. Use o endereço do túnel.
          </p>
        )}

        <div className="relative mt-4 overflow-hidden rounded border border-filete bg-superficie">
          <video
            ref={refVideo}
            playsInline
            muted
            className="block w-full bg-canvas"
            style={{ display: ligada ? "block" : "none" }}
          />
          {!ligada && (
            <p className="px-4 py-12 text-center text-sm text-tinta-tenue">
              Câmera desligada
            </p>
          )}
          {ligada && predicao && (
            <svg
              viewBox={`0 0 ${predicao.largura} ${predicao.altura}`}
              className="pointer-events-none absolute inset-0 h-full w-full"
              aria-hidden
            >
              {visiveis.map((d, n) => (
                <g key={n}>
                  <rect
                    x={d.x1}
                    y={d.y1}
                    width={d.x2 - d.x1}
                    height={d.y2 - d.y1}
                    fill="none"
                    stroke={cor(d.classe)}
                    strokeWidth={predicao.largura / 160}
                  />
                  <text
                    x={d.x1 + 4}
                    y={Math.max(18, d.y1 - 6)}
                    fill={cor(d.classe)}
                    fontSize={predicao.largura / 26}
                    fontFamily="monospace"
                  >
                    {d.classe} {(d.conf * 100).toFixed(0)}%
                  </text>
                </g>
              ))}
            </svg>
          )}
        </div>
        <canvas ref={refCanvas} className="hidden" />

        {/* Confiança mínima. Botões e não deslizador: no celular, com o dedo,
            acertar um valor arrastando é pior que tocar num de três. */}
        <div className="mt-4 flex flex-wrap items-center gap-2">
          <span className="text-[11px] text-tinta-tenue">Mostrar acima de</span>
          {[0.5, 0.7, 0.9].map((v) => (
            <button
              key={v}
              onClick={() => setConf(v)}
              className={`rounded border px-2.5 py-1 text-xs ${
                Math.abs(conf - v) < 0.01
                  ? "border-acento-borda bg-acento-leve text-acento"
                  : "border-filete-forte text-tinta-fraca"
              }`}
            >
              {Math.round(v * 100)}%
            </button>
          ))}
        </div>

        <div className="mt-4 flex gap-2">
          {!ligada ? (
            <button
              onClick={ligar}
              className="flex-1 rounded bg-acento px-4 py-3 text-sm font-medium text-canvas"
            >
              Ligar câmera
            </button>
          ) : (
            <button
              onClick={parar}
              className="flex-1 rounded border border-filete-forte px-4 py-3 text-sm text-tinta-fraca"
            >
              Desligar
            </button>
          )}
        </div>

        {erro && (
          <p
            role="alert"
            className="mt-3 rounded border border-alerta-borda bg-alerta-leve px-3 py-2 text-xs text-alerta"
          >
            {erro}
          </p>
        )}

        {ligada && predicao && (
          <div className="mt-4 rounded border border-filete bg-superficie p-3">
            <div className="flex items-baseline justify-between">
              <p className="text-2xl font-medium text-tinta">
                {visiveis.length}
                <span className="ml-1.5 text-xs font-normal text-tinta-fraca">
                  {visiveis.length === 1 ? "detecção" : "detecções"}
                </span>
              </p>
              <p className="font-mono text-xs text-tinta-tenue">
                {cadencia ? `${(1000 / cadencia).toFixed(1)}/s · ` : ""}
                {predicao.tempo_ms} ms · {predicao.device === "cpu" ? "CPU" : "GPU"}
              </p>
            </div>

            {temNC && (
              <p className="mt-2 rounded border border-alerta-borda bg-alerta-leve px-2 py-1.5 text-xs font-medium text-alerta">
                Peça não conforme detectada
              </p>
            )}

            <ul className="mt-2 space-y-1">
              {visiveis.map((d, n) => (
                <li key={n} className="flex items-center gap-2 text-xs">
                  <span
                    className="h-2.5 w-2.5 shrink-0 rounded"
                    style={{ background: cor(d.classe) }}
                    aria-hidden
                  />
                  <span className="flex-1 truncate text-tinta-fraca">{d.classe}</span>
                  <span className="font-mono text-tinta">{(d.conf * 100).toFixed(0)}%</span>
                </li>
              ))}
            </ul>
          </div>
        )}

        <p className="mt-6 text-[11px] leading-snug text-tinta-tenue">
          Nada é gravado: os quadros são analisados e descartados. Esta tela é uma
          demonstração — a inspeção da linha roda com câmera fixa e conta cada peça uma vez.
        </p>

        {/* Saída. Esta tela não tem menu: sem este link, quem chega pelo QR fica
            preso, e o convite expira em minutos deixando uma tela morta. */}
        {contexto?.site_publico && (
          <a
            href={contexto.site_publico}
            className="mt-4 inline-block text-xs text-acento underline"
            // A demonstração fica aberta na aba atual; o site abre em outra.
            target="_blank"
            rel="noreferrer"
          >
            Conhecer o projeto →
          </a>
        )}
      </div>
    </div>
  );
}

function cabecalhoAuth(): Record<string, string> {
  try {
    const bruto = localStorage.getItem("visaocomp.auth");
    const token = bruto ? JSON.parse(bruto)?.state?.token : null;
    return token ? { Authorization: `Bearer ${token}` } : {};
  } catch {
    return {};
  }
}
