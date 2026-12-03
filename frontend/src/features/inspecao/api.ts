import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";

import { api } from "@/api/client";
import { marcarDonoDaSessao } from "@/features/inspecao/CameraNavegador";

export interface Camera {
  id: number;
  nome: string;
  tipo: string;
  fonte: string;
  linha_id: number | null;
  fps_alvo: number;
  testada_em: string | null;
  ultimo_teste_ok: boolean | null;
  ativo: boolean;
}

export interface Inspecao {
  id: number;
  projeto_id: number;
  modelo_id: number | null;
  camera_id: number | null;
  modo: string;
  status: "ativa" | "pausada" | "encerrada" | "erro";
  conf_operacao: number;
  iniciada_em: string;
  encerrada_em: string | null;
  total_pecas: number;
  total_nc: number;
  total_indeterminadas: number;
  por_classe_json: Record<string, number>;
  fps_medio: number | null;
  fps_min: number | null;
  latencia_decisao_p50_ms: number | null;
  latencia_decisao_p95_ms: number | null;
  latencia_frame_p50_ms: number | null;
  sinais_emitidos: number;
  sinais_falhos: number;
}

export interface EventoInspecao {
  uuid: string;
  track_id: number;
  classe_nome: string | null;
  nao_conforme: boolean;
  veredito: string;
  conf_max_nc: number;
  fracao_nc: number;
  frames: number;
  crop: string | null;
  latencia_decisao_ms: number | null;
  latencia_frame_ms: number | null;
  sinal_enviado: boolean;
  ts: string;
}

export interface Regra {
  id: number;
  nome: string;
  tipo: string;
  classes_json: string[];
  conf_min: number;
  cooldown_ms: number;
  pulso_ms: number;
  params_json: Record<string, unknown>;
  ativo: boolean;
}

/** Estado ao vivo vindo do SSE. */
export interface EstadoHud {
  ativa: boolean;
  total?: number;
  nao_conformes?: number;
  indeterminadas?: number;
  rastreando?: number;
  fps?: number;
  idade_frame_ms?: number;
  por_classe?: Record<string, number>;
  latencias?: {
    decisao_p50: number | null;
    decisao_p95: number | null;
    frame_p50: number | null;
  };
  lampada?: { estado: string; acesa: boolean };
}

export function usarCameras() {
  return useQuery({ queryKey: ["cameras"], queryFn: () => api<Camera[]>("/cameras") });
}

export function usarTestarCamera() {
  const cliente = useQueryClient();
  return useMutation({
    mutationFn: (id: number) => api<Camera>(`/cameras/${id}/testar`, { method: "POST" }),
    onSuccess: () => cliente.invalidateQueries({ queryKey: ["cameras"] }),
  });
}

export function usarInspecaoAtiva() {
  return useQuery({
    queryKey: ["inspecao-ativa"],
    queryFn: () => api<Inspecao | null>("/inspecoes/ativa"),
    refetchInterval: 5_000,
  });
}

export function usarIniciar(projetoId: number | undefined) {
  const cliente = useQueryClient();
  return useMutation({
    mutationFn: async (corpo: { camera_id?: number; navegador?: boolean; modo?: string }) => {
      const inspecao = await api<Inspecao>(`/projetos/${projetoId}/inspecoes`, {
        method: "POST",
        body: corpo,
      });
      // ANTES de invalidar a inspecao ativa: quando a tela trocar para "rodando",
      // este navegador ja precisa saber que e ele quem manda os quadros.
      if (corpo.navegador) marcarDonoDaSessao(inspecao.id);
      return inspecao;
    },
    onSuccess: () => cliente.invalidateQueries({ queryKey: ["inspecao-ativa"] }),
  });
}

export function usarControlar() {
  const cliente = useQueryClient();
  return useMutation({
    mutationFn: ({ id, acao }: { id: number; acao: "pausar" | "retomar" | "encerrar" }) =>
      api<Inspecao>(`/inspecoes/${id}/${acao}`, { method: "POST" }),
    onSuccess: () => {
      cliente.invalidateQueries({ queryKey: ["inspecao-ativa"] });
      cliente.invalidateQueries({ queryKey: ["eventos-inspecao"] });
    },
  });
}

export function usarEventos(inspecaoId: number | undefined, ativa: boolean) {
  return useQuery({
    queryKey: ["eventos-inspecao", inspecaoId],
    queryFn: () => api<EventoInspecao[]>(`/inspecoes/${inspecaoId}/eventos?limite=30`),
    enabled: inspecaoId !== undefined,
    refetchInterval: ativa ? 2_000 : false,
  });
}

export function usarRegras(projetoId: number | undefined) {
  return useQuery({
    queryKey: ["regras", projetoId],
    queryFn: () => api<Regra[]>(`/projetos/${projetoId}/regras`),
    enabled: projetoId !== undefined,
  });
}

export function usarTestarRegra() {
  return useMutation({
    mutationFn: (id: number) =>
      api<{ sucesso: boolean; resposta: string | null }>(`/regras/${id}/testar`, {
        method: "POST",
      }),
  });
}

/** Ticket de 60 s para o `<img>` do MJPEG; renovado antes de expirar. */
export function usarTicketStream(inspecaoId: number | undefined, ativa: boolean) {
  return useQuery({
    queryKey: ["ticket-stream", inspecaoId],
    queryFn: () => api<{ ticket: string }>(`/inspecoes/${inspecaoId}/ticket`),
    enabled: inspecaoId !== undefined && ativa,
    refetchInterval: 45_000,
    staleTime: 40_000,
  });
}

/** HUD por SSE. Reconecta sozinho; o EventSource já faz isso. */
export function usarHud(
  inspecaoId: number | undefined,
  ativa: boolean,
  ticket: string | undefined,
): EstadoHud | null {
  const [estado, setEstado] = useState<EstadoHud | null>(null);
  const refFonte = useRef<EventSource | null>(null);

  useEffect(() => {
    if (inspecaoId === undefined || !ativa || !ticket) {
      refFonte.current?.close();
      refFonte.current = null;
      return;
    }
    // EventSource não permite cabeçalho personalizado, então o HUD autentica
    // pelo mesmo ticket curto do MJPEG — nunca pelo access token.
    const fonte = new EventSource(`/api/inspecoes/${inspecaoId}/hud?t=${ticket}`);
    refFonte.current = fonte;
    fonte.onmessage = (evento) => {
      try {
        setEstado(JSON.parse(evento.data));
      } catch {
        /* mensagem malformada: ignora e espera a próxima */
      }
    };
    fonte.onerror = () => fonte.close();
    return () => fonte.close();
  }, [inspecaoId, ativa, ticket]);

  return estado;
}
