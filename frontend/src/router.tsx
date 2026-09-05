import { createBrowserRouter } from "react-router-dom";

import { EmBreve } from "@/components/EmBreve";
import { Layout } from "@/components/Layout";
import { Celular } from "@/features/celular/Celular";
import { Guia } from "@/features/imagens/Guia";
import { Dashboard } from "@/features/gestao/Dashboard";
import { Historico } from "@/features/gestao/Historico";
import { Inspecao } from "@/features/inspecao/Inspecao";
import { Imagens } from "@/features/imagens/Imagens";
import { Rotular } from "@/features/rotular/Rotular";
import { Datasets } from "@/features/treino/Datasets";
import { Modelos } from "@/features/treino/Modelos";
import { Playground } from "@/features/treino/Playground";
import { Treinos } from "@/features/treino/Treinos";
import { Ambiente } from "@/features/sistema/Ambiente";

const PENDENTES = [
  ["configuracoes", "Configurações", "F6", "Linhas, câmeras, regras de saída, usuários e licença."],
] as const;

export const router = createBrowserRouter([
  // Sem o Layout: no celular a barra lateral so rouba tela (ADR-007).
  { path: "/celular", element: <Celular /> },
  {
    path: "/",
    element: <Layout />,
    children: [
      { index: true, element: <Ambiente /> },
      { path: "inspecao", element: <Inspecao /> },
      { path: "dashboard", element: <Dashboard /> },
      { path: "historico", element: <Historico /> },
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