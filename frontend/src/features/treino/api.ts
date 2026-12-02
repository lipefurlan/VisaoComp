import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/api/client";

/* ---- datasets ---- */

export interface Dataset {
  id: number;
  versao: number;
  nome: string;
  modo: string;
  proporcao_treino: number;
  seed: number | null;
  incluir_sem_rotulo: boolean;
  n_treino: number;
  n_val: number;
  n_teste: number;
  caixas_por_classe_json: Record<string, number>;
  pasta: string;
  data_yaml: string;
  hash_conteudo: string;
  limitacoes_json: string[];
  criado_em: string;
}

export interface Previa {
  modo: string;
  contagem: Record<string, number>;
  caixas_por_classe: Record<string, Record<string, number>>;
  sessoes_por_particao: Record<string, string[]>;
  sessoes_distintas: number;
  limitacoes: string[];
  seed_usada: number | null;
}

export interface SplitEntrada {
  modo: "aleatorio" | "por_sessao";
  proporcao_treino: number;
  seed: number;
  incluir_sem_rotulo: boolean;
  sessoes_val?: number[] | null;
  sessoes_teste?: number[] | null;
}

export function usarDatasets(projetoId: number | undefined) {
  return useQuery({
    queryKey: ["datasets", projetoId],
    queryFn: () => api<Dataset[]>(`/projetos/${projetoId}/datasets`),
    enabled: projetoId !== undefined,
  });
}

export function usarPrevia(projetoId: number | undefined) {
  return useMutation({
    mutationFn: (corpo: SplitEntrada) =>
      api<Previa>(`/projetos/${projetoId}/datasets/previa`, { method: "POST", body: corpo }),
  });
}

export function usarCriarDataset(projetoId: number | undefined) {
  const cliente = useQueryClient();
  return useMutation({
    mutationFn: (corpo: SplitEntrada & { nome?: string }) =>
      api<Dataset>(`/projetos/${projetoId}/datasets`, { method: "POST", body: corpo }),
    onSuccess: () => cliente.invalidateQueries({ queryKey: ["datasets"] }),
  });
}

/* ---- treinos ---- */

export interface Preset {
  chave: string;
  rotulo: string;
  descricao: string;
  modelo_base: string;
  epochs: number;
  batch: number;
  vram_min_gb: number;
  cabe_agora: boolean;
}

export type StatusTreino =
  | "na_fila"
  | "executando"
  | "concluido"
  | "cancelado"
  | "falhou"
  | "importado";

export interface Treino {
  id: number;
  nome: string;
  dataset_id: number | null;
  grupo_experimento: string | null;
  status: StatusTreino;
  origem: string;
  modelo_base: string;
  epochs: number;
  imgsz: number;
  batch: number;
  seed: number;
  device: string;
  comando_equivalente: string | null;
  epoca_atual: number;
  melhor_epoca: number | null;
  metricas_json: Record<string, number>;
  versoes_json: Record<string, string>;
  tempo_total_s: number | null;
  erro: string | null;
  criado_em: string;
  iniciado_em: string | null;
  finalizado_em: string | null;
}

export interface Epoca {
  epoca: number;
  train_box: number | null;
  train_cls: number | null;
  train_dfl: number | null;
  precision: number | null;
  recall: number | null;
  map50: number | null;
  map50_95: number | null;
  fitness: number | null;
}

export const EM_ANDAMENTO = new Set<StatusTreino>(["na_fila", "executando"]);

export function usarPresets(projetoId: number | undefined) {
  return useQuery({
    queryKey: ["presets", projetoId],
    queryFn: () => api<Preset[]>(`/projetos/${projetoId}/treinos/presets`),
    enabled: projetoId !== undefined,
    // A VRAM livre muda quando algo mais usa a GPU: releitura frequente.
    refetchInterval: 15_000,
  });
}

export function usarTreinos(projetoId: number | undefined) {
  return useQuery({
    queryKey: ["treinos", projetoId],
    queryFn: () => api<Treino[]>(`/projetos/${projetoId}/treinos`),
    enabled: projetoId !== undefined,
    // Enquanto houver treino andando, o polling segura a tela viva sem SSE.
    refetchInterval: (consulta) =>
      (consulta.state.data ?? []).some((t) => EM_ANDAMENTO.has(t.status)) ? 2_000 : false,
  });
}

export function usarEpocas(projetoId: number | undefined, treinoId: number | undefined) {
  return useQuery({
    queryKey: ["epocas", projetoId, treinoId],
    queryFn: () => api<Epoca[]>(`/projetos/${projetoId}/treinos/${treinoId}/epocas`),
    enabled: projetoId !== undefined && treinoId !== undefined,
    refetchInterval: 3_000,
  });
}

export function usarCriarTreino(projetoId: number | undefined) {
  const cliente = useQueryClient();
  return useMutation({
    mutationFn: (corpo: {
      dataset_id: number;
      preset: string;
      seed?: number;
      grupo_experimento?: string;
      device?: string;
    }) => api<Treino>(`/projetos/${projetoId}/treinos`, { method: "POST", body: corpo }),
    onSuccess: () => cliente.invalidateQueries({ queryKey: ["treinos"] }),
  });
}

export function usarCancelarTreino(projetoId: number | undefined) {
  const cliente = useQueryClient();
  return useMutation({
    mutationFn: ({ id, forcar }: { id: number; forcar?: boolean }) =>
      api<Treino>(`/projetos/${projetoId}/treinos/${id}/cancelar?forcar=${forcar ? "true" : "false"}`, {
        method: "POST",
      }),
    onSuccess: () => cliente.invalidateQueries({ queryKey: ["treinos"] }),
  });
}

/* ---- modelos ---- */

export interface Modelo {
  id: number;
  versao: number;
  nome: string;
  treino_id: number | null;
  arquivo: string;
  tamanho_bytes: number;
  sha256: string;
  nomes_json: Record<string, string>;
  framework_versao: string | null;
  metricas_json: Record<string, number | null>;
  origem: string;
  criado_em: string;
  oculto: boolean;
  ativo: boolean;
}

export interface Avaliacao {
  id: number;
  modelo_id: number;
  dataset_id: number;
  particao: string;
  conf: number;
  iou: number;
  metricas_json: Record<string, number>;
  por_classe_json: Record<string, Record<string, number>>;
  velocidade_json: Record<string, number>;
  conf_sugerida: number | null;
  contaminado: boolean;
  rigor_json: string[];
  criado_em: string;
}

export function usarModelos(projetoId: number | undefined, incluirOcultos = false) {
  return useQuery({
    queryKey: ["modelos", projetoId, incluirOcultos],
    queryFn: () =>
      api<Modelo[]>(
        `/projetos/${projetoId}/modelos${incluirOcultos ? "?incluir_ocultos=true" : ""}`,
      ),
    enabled: projetoId !== undefined,
  });
}

/** Ocultar não apaga: o modelo some das listas e pode voltar com `reexibir`. */
export function usarVisibilidadeModelo(projetoId: number | undefined) {
  const cliente = useQueryClient();
  return useMutation({
    mutationFn: ({ id, acao }: { id: number; acao: "ocultar" | "reexibir" }) =>
      api<Modelo>(`/projetos/${projetoId}/modelos/${id}/${acao}`, { method: "POST" }),
    onSuccess: () => {
      // Ocultar o ativo zera o modelo_ativo_id do projeto.
      cliente.invalidateQueries({ queryKey: ["modelos"] });
      cliente.invalidateQueries({ queryKey: ["projeto"] });
      cliente.invalidateQueries({ queryKey: ["projetos"] });
    },
  });
}

export function usarAvaliacoes(projetoId: number | undefined) {
  return useQuery({
    queryKey: ["avaliacoes", projetoId],
    queryFn: () => api<Avaliacao[]>(`/projetos/${projetoId}/avaliacoes`),
    enabled: projetoId !== undefined,
  });
}

export function usarPromover(projetoId: number | undefined) {
  const cliente = useQueryClient();
  return useMutation({
    mutationFn: (corpo: { treino_id: number; ativar?: boolean; motivo?: string }) =>
      api<Modelo>(`/projetos/${projetoId}/modelos`, { method: "POST", body: corpo }),
    onSuccess: () => {
      cliente.invalidateQueries({ queryKey: ["modelos"] });
      cliente.invalidateQueries({ queryKey: ["projeto"] });
    },
  });
}

export function usarAtivar(projetoId: number | undefined) {
  const cliente = useQueryClient();
  return useMutation({
    mutationFn: ({ id, motivo }: { id: number; motivo?: string }) =>
      api(`/projetos/${projetoId}/modelos/${id}/ativar`, { method: "POST", body: { motivo } }),
    onSuccess: () => {
      cliente.invalidateQueries({ queryKey: ["modelos"] });
      cliente.invalidateQueries({ queryKey: ["projeto"] });
    },
  });
}

export function usarAvaliar(projetoId: number | undefined) {
  const cliente = useQueryClient();
  return useMutation({
    mutationFn: ({
      modeloId,
      ...corpo
    }: {
      modeloId: number;
      dataset_id: number;
      particao: string;
      confirmar_teste?: boolean;
    }) =>
      api<{ job_id: number; status: string }>(
        `/projetos/${projetoId}/modelos/${modeloId}/avaliar`,
        { method: "POST", body: corpo },
      ),
    onSuccess: () => cliente.invalidateQueries({ queryKey: ["jobs"] }),
  });
}

export function usarJob(projetoId: number | undefined, jobId: number | undefined) {
  return useQuery({
    queryKey: ["jobs", projetoId, jobId],
    queryFn: () =>
      api<{
        id: number;
        tipo: string;
        status: string;
        erro: string | null;
        resultado: Record<string, unknown>;
        avaliacao_id: number | null;
      }>(`/projetos/${projetoId}/jobs/${jobId}`),
    enabled: projetoId !== undefined && jobId !== undefined,
    refetchInterval: (consulta) => {
      const s = consulta.state.data?.status;
      return s === "na_fila" || s === "executando" ? 2_000 : false;
    },
  });
}
