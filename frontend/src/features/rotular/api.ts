import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/api/client";

export interface CaixaApi {
  id: number;
  classe_id: number;
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  origem: string;
  conf: number | null;
}

export interface AnotacoesApi {
  imagem_id: number;
  largura: number;
  altura: number;
  status: string;
  sem_objetos: boolean;
  caixas: CaixaApi[];
}

export function usarAnotacoes(imagemId: number | undefined) {
  return useQuery({
    queryKey: ["anotacoes", imagemId],
    queryFn: () => api<AnotacoesApi>(`/imagens/${imagemId}/anotacoes`),
    enabled: imagemId !== undefined,
    // A imagem é a fonte da verdade ao abrir; recarregar por trás apagaria
    // edições não salvas do usuário.
    refetchOnMount: "always",
    staleTime: Infinity,
  });
}

export interface CaixaParaSalvar {
  classe_id: number;
  x1: number;
  y1: number;
  x2: number;
  y2: number;
}

export function usarSalvarAnotacoes() {
  const cliente = useQueryClient();
  return useMutation({
    mutationFn: ({
      imagemId,
      caixas,
      sem_objetos,
    }: {
      imagemId: number;
      caixas: CaixaParaSalvar[];
      sem_objetos: boolean;
    }) =>
      api<AnotacoesApi>(`/imagens/${imagemId}/anotacoes`, {
        method: "PUT",
        body: { caixas, sem_objetos, normalizadas: false },
      }),
    onSuccess: (dados) => {
      cliente.setQueryData(["anotacoes", dados.imagem_id], dados);
      cliente.invalidateQueries({ queryKey: ["imagens"] });
      cliente.invalidateQueries({ queryKey: ["projeto"] });
    },
  });
}
