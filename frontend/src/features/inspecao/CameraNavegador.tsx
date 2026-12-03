import { useEffect, useRef, useState } from "react";

/**
 * Câmera do navegador para a inspeção ao vivo.
 *
 * A inspeção normal lê uma câmera ligada no computador da bancada. Quem acessa
 * pelo túnel, de outro computador, só via a câmera de lá. Aqui é o inverso: o
 * navegador liga a câmera DE QUEM ACESSA e manda cada quadro para o servidor,
 * que roda a mesma inspeção (tracker, contagem, eventos, Dashboard).
 *
 * Mesmo laço da tela do celular: manda um quadro, espera a resposta, manda o
 * próximo. O ritmo vira o que a rede aguenta; num túnel ruim desacelera sozinho.
 */

// Só o navegador que iniciou a sessão manda quadros. Sem isto, abrir a tela de
// Inspeção em outro computador durante a sessão misturaria duas câmeras.
const CHAVE_DONO = "visaocomp.inspecao-navegador";

const PISO_MS = 100;
const TETO_ESPERA_MS = 1500;
const LADO_ENVIO = 640;

export function marcarDonoDaSessao(inspecaoId: number) {
  try {
    sessionStorage.setItem(CHAVE_DONO, String(inspecaoId));
  } catch {
    /* sem storage: este navegador só não manda quadros depois de recarregar */
  }
}

function souDono(inspecaoId: number): boolean {
  try {
    return sessionStorage.getItem(CHAVE_DONO) === String(inspecaoId);
  } catch {
    return false;
  }
}

export function CameraNavegador({
  inspecaoId,
  pausada,
}: {
  inspecaoId: number;
  pausada: boolean;
}) {
  const refVideo = useRef<HTMLVideoElement>(null);
  const refCanvas = useRef<HTMLCanvasElement>(null);
  const [ligada, setLigada] = useState(false);
  const [erro, setErro] = useState<string | null>(null);
  const dono = souDono(inspecaoId);

  // Liga a câmera assim que a sessão começa (o clique em "Iniciar" já foi o
  // gesto do usuário que o navegador exige).
  useEffect(() => {
    if (!dono) return;
    if (!window.isSecureContext) {
      setErro(
        "O navegador só libera a câmera em HTTPS. Abra pelo endereço do túnel " +
          "(detecta.felipefurlan.com.br), não pelo IP da rede.",
      );
      return;
    }
    let fluxo: MediaStream | null = null;
    let cancelado = false;
    navigator.mediaDevices
      .getUserMedia({ video: { width: 1280, height: 720 }, audio: false })
      .then(async (f) => {
        if (cancelado) {
          f.getTracks().forEach((t) => t.stop());
          return;
        }
        fluxo = f;
        if (refVideo.current) {
          refVideo.current.srcObject = f;
          await refVideo.current.play();
        }
        setLigada(true);
      })
      .catch((e) =>
        setErro(
          e instanceof Error && e.name === "NotAllowedError"
            ? "Permissão de câmera negada. Libere a câmera para este site no navegador."
            : "Não consegui abrir a câmera deste computador.",
        ),
      );
    return () => {
      cancelado = true;
      // Desliga a luz da câmera ao encerrar ou sair da tela.
      fluxo?.getTracks().forEach((t) => t.stop());
      setLigada(false);
    };
  }, [dono, inspecaoId]);

  useEffect(() => {
    if (!ligada || pausada) return;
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
              const resposta = await fetch(`/api/inspecoes/${inspecaoId}/quadro`, {
                method: "POST",
                body: blob,
                headers: { "Content-Type": "image/jpeg", ...cabecalhoAuth() },
              });
              if (resposta.ok) {
                espera = PISO_MS;
              } else if (resposta.status === 409) {
                // A sessão acabou (encerrada aqui ou em outra aba).
                return;
              } else {
                espera = Math.min(espera * 2, TETO_ESPERA_MS);
              }
            }
          } catch {
            espera = Math.min(espera * 2, TETO_ESPERA_MS);
          }
        }
        const gasto = performance.now() - inicio;
        if (gasto < espera) await new Promise((ok) => setTimeout(ok, espera - gasto));
      }
    }

    void ciclo();
    return () => {
      vivo = false;
    };
  }, [ligada, pausada, inspecaoId]);

  if (!dono) {
    return (
      <p className="mt-2 text-xs text-tinta-tenue">
        Esta inspeção usa a câmera do navegador de quem a iniciou. Aqui você só acompanha.
      </p>
    );
  }

  return (
    <div className="mt-2 flex items-center gap-3">
      {/* Prévia pequena: a imagem grande, com as caixas, vem do servidor. */}
      <video
        ref={refVideo}
        muted
        playsInline
        className="h-16 w-auto rounded border border-filete bg-canvas"
      />
      <canvas ref={refCanvas} className="hidden" />
      <p className="text-xs text-tinta-tenue">
        {erro ? (
          <span className="text-alerta">{erro}</span>
        ) : ligada ? (
          pausada ? (
            "Câmera deste computador ligada · pausada, nada sendo enviado."
          ) : (
            "Câmera deste computador ligada · enviando para o modelo."
          )
        ) : (
          "Ligando a câmera deste computador…"
        )}
      </p>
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
