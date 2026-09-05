import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/api/client";

export interface Classe {
  id: number;
  class_id: number;
  nome: string;
  cor: string;
  eh_defeito: boolean;
}

export interface Projeto {
  id: number;
  nome: string;
  slug: string;
  descricao: string | null;
  conf_padrao: number;
  modelo_ativo_id: number | null;
  criado_em: string;
}

export interface ProjetoDetalhe extends Projeto {
  classes: Classe[];
  total_imagens: number;
  total_sessoes: number;
}

export interface Sessao {
  id: number;
  nome: string;
  origem: string;
  local: string | null;
  iluminacao: string | null;
  capturado_em: string | null;
  total_imagens: number;
}

export type StatusImagem = "sem_rotulo" | "rascunho" | "revisada";

export interface ImagemResumo {
  id: number;
  sessao_id: number;
  nome_original: string;
  largura: number;
  altura: number;
  status: StatusImagem;
  sem_objetos: boolean;
  capturado_em: string | null;
  total_caixas: number;
  arquivo: string;
  thumb: string;
}

export interface PaginaImagens {
  total: number;
  pagina: number;
  por_pagina: number;
  itens: ImagemResumo[];
  ticket: string;
}

export interface RelatorioImportacao {
  importadas: number;
  duplicadas: number;
  sem_rotulo: number;
  caixas: number;
  caixas_por_classe: Record<string, number>;
  sessoes_criadas: string[];
  classes_criadas: string[];
  txt_invalidos: string[];
  ilegiveis: string[];
}

/** URL de `<img>`: o ticket curto vai na query, o access token nunca (§8). */
export function urlArquivo(caminho: string, ticket: string): string {
  return `/api/arquivos/${caminho.split("/").map(encodeURIComponent).join("/")}?t=${ticket}`;
}

export function usarProjetos({ habilitado = true }: { habilitado?: boolean } = {}) {
  // `habilitado: false` existe para a tela do celular aberta por convite: la
  // nao ha token, e disparar esta consulta so produziria um 401 na cara de quem
  // veio ver a camera funcionar (ADR-008).
  return useQuery({
    queryKey: ["projetos"],
    queryFn: () => api<Projeto[]>("/projetos"),
    enabled: habilitado,
  });
}

export function usarProjeto(id: number | undefined) {
  return useQuery({
    queryKey: ["projeto", id],
    queryFn: () => api<ProjetoDetalhe>(`/projetos/${id}`),
    enabled: id !== undefined,
  });
}

export function usarSessoes(projetoId: number | undefined) {
  return useQuery({
    queryKey: ["sessoes", projetoId],
    queryFn: () => api<Sessao[]>(`/projetos/${projetoId}/sessoes`),
    enabled: projetoId !== undefined,
  });
}

interface FiltroImagens {
  sessaoId?: number;
  status?: StatusImagem;
  pagina: number;
}

export function usarImagens(projetoId: number | undefined, filtro: FiltroImagens) {
  const parametros = new URLSearchParams({ pagina: String(filtro.pagina), por_pagina: "60" });
  if (filtro.sessaoId !== undefined) parametros.set("sessao_id", String(filtro.sessaoId));
  if (filtro.status) parametros.set("status", filtro.status);

  return useQuery({
    queryKey: ["imagens", projetoId, filtro],
    queryFn: () => api<PaginaImagens>(`/projetos/${projetoId}/imagens?${parametros}`),
    enabled: projetoId !== undefined,
    // O ticket das URLs de `<img>` vale 15 min; renova antes de expirar.
    refetchInterval: 10 * 60 * 1000,
  });
}

export function usarImportar(projetoId: number | undefined) {
  const cliente = useQueryClient();
  return useMutation({
    mutationFn: (corpo: { caminho: string; nome_sessao_unica?: string }) =>
      api<RelatorioImportacao>(`/projetos/${projetoId}/imagens/importar`, {
        method: "POST",
        body: corpo,
      }),
    onSuccess: () => {
      cliente.invalidateQueries({ queryKey: ["imagens"] });
      cliente.invalidateQueries({ queryKey: ["sessoes"] });
      cliente.invalidateQueries({ queryKey: ["projeto"] });
    },
  });
}
