import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/api/client";

export interface Linha {
  id: number;
  nome: string;
  meta_latencia_ms: number;
  custo_unitario_nc: number | null;
  limite_taxa_nc_pct: number | null;
  turnos_json: Record<string, unknown>[];
  ativo: boolean;
}

export interface Camera {
  id: number;
  nome: string;
  tipo: string;
  fonte: string;
  linha_id: number | null;
  largura: number;
  altura: number;
  fps_alvo: number;
  loop: boolean;
  testada_em: string | null;
  ultimo_teste_ok: boolean | null;
  ativo: boolean;
}

export type Perfil = "admin" | "supervisor" | "operador";

export interface UsuarioDetalhe {
  id: number;
  nome: string;
  email: string;
  perfil: Perfil;
  ativo: boolean;
  ultimo_login: string | null;
  criado_em: string;
}

export interface LicencaDetalhe {
  instalada: boolean;
  empresa: string | null;
  plano: string | null;
  jti: string | null;
  emitida_em: string | null;
  expira_em: string | null;
  dias_restantes: number | null;
  em_carencia: boolean;
  max_cameras: number | null;
  max_projetos: number | null;
  problema: string | null;
}

export interface Regra {
  id: number;
  nome: string;
  tipo: string;
  linha_id: number | null;
  classes_json: string[];
  conf_min: number;
  frames_min: number;
  cooldown_ms: number;
  atraso_ms: number;
  pulso_ms: number;
  params_json: Record<string, unknown>;
  ativo: boolean;
}

/** Invalida tudo o que a tela de Configurações mostra, de uma vez.
 *
 * Mudar uma linha muda a lista de linhas E os seletores de linha dentro de
 * câmera e regra. Invalidar só a coleção editada deixaria a tela mostrando
 * um nome antigo no seletor ao lado.
 */
function usarInvalidar() {
  const cliente = useQueryClient();
  return () => {
    for (const chave of ["linhas", "cameras", "usuarios", "licenca", "regras"]) {
      cliente.invalidateQueries({ queryKey: [chave] });
    }
  };
}

// ---- linhas ----------------------------------------------------------

export function usarLinhas(incluirInativas = false) {
  return useQuery({
    queryKey: ["linhas", incluirInativas],
    queryFn: () => api<Linha[]>(`/linhas?incluir_inativas=${incluirInativas}`),
  });
}

export function usarCriarLinha() {
  const invalidar = usarInvalidar();
  return useMutation({
    mutationFn: (corpo: Partial<Linha>) =>
      api<Linha>("/linhas", { method: "POST", body: corpo }),
    onSuccess: invalidar,
  });
}

export function usarAtualizarLinha() {
  const invalidar = usarInvalidar();
  return useMutation({
    mutationFn: ({ id, ...corpo }: Partial<Linha> & { id: number }) =>
      api<Linha>(`/linhas/${id}`, { method: "PATCH", body: corpo }),
    onSuccess: invalidar,
  });
}

export function usarDesativarLinha() {
  const invalidar = usarInvalidar();
  return useMutation({
    mutationFn: (id: number) => api<Linha>(`/linhas/${id}`, { method: "DELETE" }),
    onSuccess: invalidar,
  });
}

// ---- câmeras ---------------------------------------------------------

export function usarCriarCamera(projetoId: number | undefined) {
  const invalidar = usarInvalidar();
  return useMutation({
    mutationFn: (corpo: Partial<Camera>) =>
      api<Camera>(`/projetos/${projetoId}/cameras`, { method: "POST", body: corpo }),
    onSuccess: invalidar,
  });
}

export function usarAtualizarCamera() {
  const invalidar = usarInvalidar();
  return useMutation({
    mutationFn: ({ id, ...corpo }: Partial<Camera> & { id: number }) =>
      api<Camera>(`/cameras/${id}`, { method: "PATCH", body: corpo }),
    onSuccess: invalidar,
  });
}

export function usarDesativarCamera() {
  const invalidar = usarInvalidar();
  return useMutation({
    mutationFn: (id: number) => api<Camera>(`/cameras/${id}`, { method: "DELETE" }),
    onSuccess: invalidar,
  });
}

// ---- usuários --------------------------------------------------------

export function usarUsuarios(habilitado: boolean) {
  return useQuery({
    queryKey: ["usuarios"],
    queryFn: () => api<UsuarioDetalhe[]>("/usuarios"),
    // Só admin pode listar; para os outros perfis a chamada seria um 403 certo.
    enabled: habilitado,
    retry: false,
  });
}

export function usarCriarUsuario() {
  const invalidar = usarInvalidar();
  return useMutation({
    mutationFn: (corpo: { nome: string; email: string; senha: string; perfil: Perfil }) =>
      api<UsuarioDetalhe>("/usuarios", { method: "POST", body: corpo }),
    onSuccess: invalidar,
  });
}

export function usarAtualizarUsuario() {
  const invalidar = usarInvalidar();
  return useMutation({
    mutationFn: ({ id, ...corpo }: { id: number } & Record<string, unknown>) =>
      api<UsuarioDetalhe>(`/usuarios/${id}`, { method: "PATCH", body: corpo }),
    onSuccess: invalidar,
  });
}

// ---- licença ---------------------------------------------------------

export function usarLicenca() {
  return useQuery({ queryKey: ["licenca"], queryFn: () => api<LicencaDetalhe>("/licenca") });
}

export function usarInstalarLicenca() {
  const invalidar = usarInvalidar();
  return useMutation({
    mutationFn: (chave: string) =>
      api<LicencaDetalhe>("/licenca", { method: "POST", body: { chave } }),
    onSuccess: invalidar,
  });
}

// ---- regras de saída -------------------------------------------------

export function usarRegras(projetoId: number | undefined) {
  return useQuery({
    queryKey: ["regras", projetoId],
    queryFn: () => api<Regra[]>(`/projetos/${projetoId}/regras`),
    enabled: projetoId !== undefined,
  });
}

export function usarAtualizarRegra() {
  const invalidar = usarInvalidar();
  return useMutation({
    mutationFn: ({ id, ...corpo }: { id: number } & Record<string, unknown>) =>
      api<Regra>(`/regras/${id}`, { method: "PATCH", body: corpo }),
    onSuccess: invalidar,
  });
}

export function usarTestarRegra() {
  return useMutation({
    mutationFn: (id: number) =>
      api<{ enviados: number; falhas: number }>(`/regras/${id}/testar`, { method: "POST" }),
  });
}
