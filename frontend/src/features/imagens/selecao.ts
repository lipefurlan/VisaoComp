import { create } from "zustand";
import { persist } from "zustand/middleware";

import { usarProjetos } from "@/features/imagens/api";

/**
 * Qual projeto está selecionado, para o app inteiro.
 *
 * Antes disto, doze telas liam `projetos[0]` — o primeiro da lista, sempre.
 * Com mais de um projeto no banco, o resto do sistema ficava inalcançável:
 * o modelo dos géis existia e estava ativo, mas Playground, Modelos e Inspeção
 * mostravam só os tubos, porque tubos é o id 1.
 *
 * Fica no `localStorage` porque é preferência de quem usa, não estado do
 * servidor: trocar de projeto para trabalhar e ter que trocar de novo a cada
 * recarregamento seria irritante.
 */
interface Selecao {
  projetoId: number | null;
  escolher: (id: number) => void;
}

export const usarSelecao = create<Selecao>()(
  persist(
    (set) => ({
      projetoId: null,
      escolher: (id) => set({ projetoId: id }),
    }),
    { name: "visaocomp.projeto" },
  ),
);

/**
 * O id do projeto ativo, já resolvido.
 *
 * Cai no primeiro da lista quando não há escolha, e TAMBÉM quando o projeto
 * escolhido não existe mais — apagar um projeto deixaria o app apontando para
 * um id morto e todas as telas vazias, sem explicação na tela.
 */
export function usarProjetoAtivo(): number | undefined {
  const { data: projetos } = usarProjetos();
  const escolhido = usarSelecao((e) => e.projetoId);
  if (escolhido !== null && projetos?.some((p) => p.id === escolhido)) return escolhido;
  return projetos?.[0]?.id;
}
