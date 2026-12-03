import { useState } from "react";

import { ErroApi } from "@/api/client";
import { Alerta, Botao, Cartao, Pagina, Rotulo, Vazio } from "@/components/ui";
import { usarProjeto, usarProjetos } from "@/features/imagens/api";
import {
  type EventoInspecao,
  usarCameras,
  usarControlar,
  usarEventos,
  usarHud,
  usarIniciar,
  usarInspecaoAtiva,
  usarRegras,
  usarTestarCamera,
  usarTestarRegra,
  usarTicketStream,
} from "@/features/inspecao/api";
import { usarProjetoAtivo } from "@/features/imagens/selecao";
import { usarCriarCamera } from "@/features/configuracoes/api";
import { CameraNavegador } from "@/features/inspecao/CameraNavegador";

// Valor do <select> para "a camera deste navegador" (nao e uma camera cadastrada).
const NAVEGADOR = -1;
// Acessando de outro computador (pelo tunel)? Ai a camera ligada no servidor nao
// e a de quem esta olhando para a tela.
const REMOTO = !["localhost", "127.0.0.1", "[::1]"].includes(window.location.hostname);

export function Inspecao() {
  const { data: projetos } = usarProjetos();
  const [projetoId, setProjetoId] = useState<number>();
  const idAtivo = projetoId ?? usarProjetoAtivo();
  const { data: projeto } = usarProjeto(idAtivo);
  const { data: cameras } = usarCameras();
  const { data: inspecao } = usarInspecaoAtiva();
  const { data: regras } = usarRegras(idAtivo);

  const [cameraId, setCameraId] = useState<number>();
  const iniciar = usarIniciar(idAtivo);
  const controlar = usarControlar();
  const testarCamera = usarTestarCamera();
  const testarRegra = usarTestarRegra();
  const criarWebcam = usarCriarCamera(idAtivo);
  const temWebcam = cameras?.some((c) => c.tipo === "usb");

  const rodando = inspecao?.status === "ativa" || inspecao?.status === "pausada";
  const { data: ticket } = usarTicketStream(inspecao?.id, !!rodando);
  const hud = usarHud(inspecao?.id, !!rodando, ticket?.ticket);
  const { data: eventos } = usarEventos(inspecao?.id, inspecao?.status === "ativa");

  // Padrao: quem acessa pelo tunel (de outro computador) quer a PROPRIA camera,
  // entao cai na do navegador. Na maquina da bancada, a webcam ligada nela.
  // O video gravado (tipo "arquivo") fica so para quem escolher no menu: como
  // padrao ele rodava o modelo em cima de uma gravacao antiga e enchia o
  // historico de pecas que nunca passaram na bancada.
  const alvo =
    cameraId ??
    (REMOTO
      ? NAVEGADOR
      : ((cameras?.find((c) => c.tipo === "usb") ?? cameras?.[0])?.id ?? NAVEGADOR));
  const ehNavegador = alvo === NAVEGADOR;
  const semModelo = projeto && projeto.modelo_ativo_id === null;

  if (!projetos?.length) {
    return (
      <Pagina titulo="Inspeção">
        <Vazio>Crie um projeto antes.</Vazio>
      </Pagina>
    );
  }

  return (
    <Pagina
      titulo="Inspeção ao vivo"
      descricao="Uma peça, um evento. O sinal sai quando a peça é não conforme."
      acao={
        projetos.length > 1 && !rodando ? (
          <select
            value={idAtivo}
            onChange={(e) => setProjetoId(Number(e.target.value))}
            className="rounded border border-filete-forte bg-superficie-2 px-2.5 py-1.5 text-sm"
          >
            {projetos.map((p) => (
              <option key={p.id} value={p.id}>
                {p.nome}
              </option>
            ))}
          </select>
        ) : undefined
      }
    >
      {semModelo && !rodando && (
        <Vazio>
          Este projeto não tem modelo ativo. Promova e ative um modelo em “Modelos” antes de
          inspecionar.
        </Vazio>
      )}

      {!rodando && !semModelo && (
        <div className="mt-6 max-w-3xl">
          <Cartao>
            <Rotulo>Começar</Rotulo>
            {!temWebcam && !REMOTO && (
              <div className="mt-3 flex flex-wrap items-center gap-3">
                <Botao
                  variante="secundario"
                  onClick={() =>
                    criarWebcam.mutate(
                      { nome: "Webcam deste computador", tipo: "usb", fonte: "0" },
                      { onSuccess: (c) => setCameraId(c.id) },
                    )
                  }
                  disabled={criarWebcam.isPending || idAtivo === undefined}
                >
                  {criarWebcam.isPending ? "Adicionando…" : "Usar a webcam deste computador"}
                </Botao>
                <span className="text-xs text-tinta-tenue">
                  A câmera do PC onde o servidor roda. Se não abrir, troque a fonte para 1 em
                  Configurações → Câmeras.
                </span>
              </div>
            )}
            <>
                <div className="mt-3 flex flex-wrap items-end gap-3">
                  <label className="text-xs text-tinta-tenue">
                    Câmera
                    <select
                      value={alvo}
                      onChange={(e) => setCameraId(Number(e.target.value))}
                      className="mt-1 block rounded border border-filete-forte bg-superficie-2 px-2.5 py-1.5 text-sm text-tinta"
                    >
                      <option value={NAVEGADOR}>Câmera do seu computador (navegador)</option>
                      {(cameras ?? []).map((c) => (
                        <option key={c.id} value={c.id}>
                          {c.nome} ({c.tipo === "usb" ? "no servidor" : c.tipo})
                        </option>
                      ))}
                    </select>
                  </label>
                  {!ehNavegador && (
                    <Botao
                      variante="secundario"
                      onClick={() => alvo && testarCamera.mutate(alvo)}
                      disabled={testarCamera.isPending}
                    >
                      Testar captura
                    </Botao>
                  )}
                  <Botao
                    onClick={() =>
                      ehNavegador
                        ? iniciar.mutate({ navegador: true })
                        : iniciar.mutate({ camera_id: alvo })
                    }
                    disabled={iniciar.isPending || alvo === undefined}
                  >
                    {iniciar.isPending ? "Iniciando…" : "Iniciar inspeção"}
                  </Botao>
                </div>

                {(() => {
                  if (ehNavegador) {
                    return (
                      <p className="mt-3 text-xs text-tinta-tenue">
                        Usa a câmera do computador em que você está agora. O navegador vai pedir
                        permissão; as imagens vão para o modelo no servidor e as peças contam no
                        Dashboard normalmente.
                      </p>
                    );
                  }
                  const camera = cameras?.find((c) => c.id === alvo);
                  if (!camera?.testada_em) {
                    return (
                      <p className="mt-3 text-xs text-falta">
                        Esta câmera nunca foi testada. Descobrir que ela não abre na frente da
                        banca é o pior momento possível.
                      </p>
                    );
                  }
                  return (
                    <p className="mt-3 text-xs text-tinta-tenue">
                      Último teste:{" "}
                      {camera.ultimo_teste_ok ? "abriu e leu frame" : (
                        <span className="text-alerta">falhou ao abrir</span>
                      )}
                      {" · "}
                      {new Date(camera.testada_em).toLocaleString("pt-BR")}
                    </p>
                  );
                })()}
              </>

            {iniciar.error && (
              <div className="mt-3">
                <Alerta>
                  {iniciar.error instanceof ErroApi ? iniciar.error.message : "Falha ao iniciar."}
                </Alerta>
              </div>
            )}
          </Cartao>
        </div>
      )}

      {rodando && inspecao && (
        <div className="mt-6 grid gap-4 lg:grid-cols-[minmax(0,1fr)_280px]">
          <div className="min-w-0">
            <div className="overflow-hidden rounded border border-filete bg-superficie">
              {ticket ? (
                <img
                  src={`/api/inspecoes/${inspecao.id}/stream.mjpeg?t=${ticket.ticket}`}
                  alt="Vídeo da inspeção"
                  className="block w-full bg-canvas"
                />
              ) : (
                <p className="p-8 text-center text-sm text-tinta-tenue">Conectando ao vídeo…</p>
              )}
            </div>

            {inspecao.camera_id === null && (
              <CameraNavegador
                inspecaoId={inspecao.id}
                pausada={inspecao.status === "pausada"}
              />
            )}

            <div className="mt-3 flex flex-wrap items-center gap-2">
              {inspecao.status === "ativa" ? (
                <Botao
                  variante="secundario"
                  onClick={() => controlar.mutate({ id: inspecao.id, acao: "pausar" })}
                >
                  Pausar
                </Botao>
              ) : (
                <Botao onClick={() => controlar.mutate({ id: inspecao.id, acao: "retomar" })}>
                  Retomar
                </Botao>
              )}
              <Botao
                variante="secundario"
                onClick={() => controlar.mutate({ id: inspecao.id, acao: "encerrar" })}
                disabled={controlar.isPending}
              >
                Encerrar
              </Botao>
              <span className="text-xs text-tinta-tenue">
                sessão {inspecao.id} · {inspecao.status}
              </span>
            </div>

            <ListaEventos eventos={eventos ?? []} />
          </div>

          <aside className="space-y-4">
            <Lampada estado={hud?.lampada} />

            <Cartao>
              <Rotulo>Contagem</Rotulo>
              <p className="mt-2 text-3xl font-medium text-tinta">
                {hud?.total ?? inspecao.total_pecas}
                <span className="ml-1.5 text-sm font-normal text-tinta-fraca">peças</span>
              </p>
              <dl className="mt-3 space-y-1 text-xs">
                <Linha
                  rotulo="não conformes"
                  valor={hud?.nao_conformes ?? inspecao.total_nc}
                  alerta
                />
                <Linha
                  rotulo="indeterminadas"
                  valor={hud?.indeterminadas ?? inspecao.total_indeterminadas}
                />
                <Linha rotulo="rastreando agora" valor={hud?.rastreando ?? 0} />
              </dl>
            </Cartao>

            <Cartao>
              <Rotulo>Desempenho</Rotulo>
              <dl className="mt-2 space-y-1 text-xs">
                <Linha rotulo="FPS" valor={hud?.fps ?? 0} />
                <Linha
                  rotulo="idade do frame"
                  valor={hud?.idade_frame_ms ? `${hud.idade_frame_ms} ms` : "—"}
                />
                <Linha
                  rotulo="resposta p50"
                  valor={fmtMs(hud?.latencias?.decisao_p50)}
                />
                <Linha
                  rotulo="resposta p95"
                  valor={fmtMs(hud?.latencias?.decisao_p95)}
                />
              </dl>
              <p className="mt-2 text-[11px] leading-snug text-tinta-tenue">
                Tempo de resposta: do primeiro frame em que a peça apareceu até o sinal.
                Inclui o tempo que ela ficou em cena.
              </p>
            </Cartao>

            {regras && regras.length > 0 && (
              <Cartao>
                <Rotulo>Regras de saída</Rotulo>
                <ul className="mt-2 space-y-1.5">
                  {regras.map((r) => (
                    <li key={r.id} className="flex items-center justify-between gap-2 text-xs">
                      <span className="min-w-0 flex-1 truncate text-tinta-fraca">{r.nome}</span>
                      <button
                        onClick={() => testarRegra.mutate(r.id)}
                        className="shrink-0 text-acento hover:underline"
                      >
                        testar
                      </button>
                    </li>
                  ))}
                </ul>
                {testarRegra.data && (
                  <p className="mt-2 text-[11px] text-tinta-tenue">
                    {testarRegra.data.sucesso ? "disparou" : "falhou"} ·{" "}
                    {testarRegra.data.resposta}
                  </p>
                )}
              </Cartao>
            )}
          </aside>
        </div>
      )}

    </Pagina>
  );
}

/**
 * Sinaleiro virtual — a ÚNICA parte do sistema que usa verde (ADR-005).
 *
 * Não é um widget: é a réplica de um andon de linha, o objeto que o operador já
 * lê no chão de fábrica sem pensar. Fora daqui, verde é dinheiro e "conforme"
 * não tem cor.
 */
function Lampada({ estado }: { estado?: { estado: string; acesa: boolean } }) {
  const acesa = estado?.acesa ?? false;
  const cor = acesa ? "bg-lampada-nc" : "bg-lampada-ok";

  return (
    <Cartao className="text-center">
      <Rotulo>Sinal de saída</Rotulo>
      <div className="mt-3 flex justify-center">
        <span
          className={`inline-flex h-20 w-20 items-center justify-center rounded-full ${
            estado ? cor : "bg-lampada-apagada"
          }`}
          role="img"
          aria-label={
            !estado ? "sinaleiro apagado" : acesa ? "não conformidade" : "linha conforme"
          }
        />
      </div>
      <p className="mt-3 text-sm font-medium text-tinta">
        {!estado ? "apagado" : acesa ? "NÃO CONFORME" : "OK"}
      </p>
    </Cartao>
  );
}

function ListaEventos({ eventos }: { eventos: EventoInspecao[] }) {
  if (!eventos.length) {
    return (
      <p className="mt-6 text-sm text-tinta-tenue">
        Nenhuma peça fechada ainda. Cada peça vira um evento quando sai de cena.
      </p>
    );
  }
  return (
    <div className="mt-6 overflow-x-auto rounded border border-filete bg-superficie">
      <table className="w-full text-xs">
        <thead>
          <tr className="border-b border-filete text-left text-tinta-tenue">
            <th className="px-3 py-2 font-medium">peça</th>
            <th className="px-3 py-2 font-medium">veredito</th>
            <th className="px-3 py-2 font-medium">classe</th>
            <th className="px-3 py-2 font-medium">frames</th>
            <th className="px-3 py-2 font-medium">resposta</th>
            <th className="px-3 py-2 font-medium">sinal</th>
          </tr>
        </thead>
        <tbody>
          {eventos.map((e) => (
            <tr key={e.uuid} className="border-b border-filete last:border-0">
              <td className="px-3 py-1.5 font-mono text-tinta-tenue">#{e.track_id}</td>
              <td className="px-3 py-1.5">
                {/* Conforme não tem cor: é o silêncio da tela (ADR-005). */}
                {e.nao_conforme ? (
                  <span className="rounded border border-alerta-borda bg-alerta-leve px-1.5 py-0.5 font-medium text-alerta">
                    não conforme
                  </span>
                ) : e.veredito === "indeterminada" ? (
                  <span className="italic text-tinta-tenue">indeterminada</span>
                ) : (
                  <span className="text-tinta-fraca">conforme</span>
                )}
              </td>
              <td className="px-3 py-1.5 text-tinta-fraca">{e.classe_nome ?? "—"}</td>
              <td className="px-3 py-1.5 font-mono text-tinta-tenue">{e.frames}</td>
              <td className="px-3 py-1.5 font-mono text-tinta-tenue">
                {fmtMs(e.latencia_decisao_ms)}
              </td>
              <td className="px-3 py-1.5 text-tinta-tenue">{e.sinal_enviado ? "enviado" : "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function Linha({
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
      <dd className={`font-mono ${alerta && Number(valor) > 0 ? "text-alerta" : "text-tinta"}`}>
        {valor}
      </dd>
    </div>
  );
}

function fmtMs(valor: number | null | undefined): string {
  if (valor === null || valor === undefined) return "—";
  return valor >= 1000 ? `${(valor / 1000).toFixed(1)} s` : `${Math.round(valor)} ms`;
}
