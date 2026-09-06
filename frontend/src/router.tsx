import { createBrowserRouter } from "react-router-dom";

import { EmBreve } from "@/components/EmBreve";
import { Layout } from "@/components/Layout";
import { Entrar } from "@/features/auth/Entrar";
import { Celular } from "@/features/celular/Celular";
import { Configuracoes } from "@/features/configuracoes/Configuracoes";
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

export const router = createBrowserRouter([
  // Sem o Layout: no celular a barra lateral so rouba tela (ADR-007).
  { path: "/celular", element: <Celular /> },
  // Cadastro por convite: sem Layout, porque quem chega aqui ainda nao tem conta.
  { path: "/entrar", element: <Entrar /> },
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
      { path: "configuracoes", element: <Configuracoes /> },
      {
        path: "*",
        element: (
          <EmBreve titulo="Página não encontrada" fase="—" descricao="Esse endereço não existe." />
        ),
      },
    ],
  },
]);