import { createBrowserRouter } from "react-router-dom";

import { EmBreve } from "@/components/EmBreve";
import { Layout } from "@/components/Layout";
import { Guia } from "@/features/imagens/Guia";
import { Inspecao } from "@/features/inspecao/Inspecao";
import { Imagens } from "@/features/imagens/Imagens";
import { Rotular } from "@/features/rotular/Rotular";
import { Datasets } from "@/features/treino/Datasets";
import { Modelos } from "@/features/treino/Modelos";
import { Playground } from "@/features/treino/Playground";
import { Treinos } from "@/features/treino/Treinos";
import { Ambiente } from "@/features/sistema/Ambiente";

const PENDENTES = [
  ["dashboard", "Dashboard", "F6", "Não conformidades por linha, Pareto por classe e tempo de resposta."],
  ["historico", "Histórico", "F6", "Sessões e eventos com evidência, e exportação em CSV."],
  ["configuracoes", "Configurações", "F6", "Linhas, câmeras, regras de saída, usuários e licença."],
] as const;

export const router = createBrowserRouter([
  {
    path: "/",
    element: <Layout />,
    children: [
      { index: true, element: <Ambiente /> },
      { path: "inspecao", element: <Inspecao /> },
      { path: "imagens", element: <Imagens /> },
      { path: "guia", element: <Guia /> },
      { path: "playground", element: <Playground /> },
      { path: "rotular", element: <Rotular /> },
      { path: "datasets", element: <Datasets /> },
      { path: "treinos", element: <Treinos /> },
      { path: "modelos", element: <Modelos /> },
      ...PENDENTES.map(([caminho, titulo, fase, descricao]) => ({
        path: caminho,
        element: <EmBreve titulo={titulo} fase={fase} descricao={descricao} />,
      })),
      {
        path: "*",
        element: (
          <EmBreve titulo="Página não encontrada" fase="—" descricao="Esse endereço não existe." />
        ),
      },
    ],
  },
]);