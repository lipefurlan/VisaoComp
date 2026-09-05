import { createBrowserRouter } from "react-router-dom";

import { EmBreve } from "@/components/EmBreve";
import { Layout } from "@/components/Layout";
import { Imagens } from "@/features/imagens/Imagens";
import { Ambiente } from "@/features/sistema/Ambiente";

const PENDENTES = [
  ["inspecao", "Inspeção", "F5", "Vídeo ao vivo, contagem por peça e sinal de não conformidade."],
  ["dashboard", "Dashboard", "F6", "Não conformidades por linha, Pareto por classe e tempo de resposta."],
  ["historico", "Histórico", "F6", "Sessões e eventos com evidência, e exportação em CSV."],
  ["rotular", "Rotular", "F3", "Desenho de caixas sobre as imagens e pré-anotação pelo modelo ativo."],
  ["datasets", "Datasets", "F2", "Divisão treino/validação/teste, versionada e materializada em disco."],
  ["treinos", "Treinos", "F2", "Fila de treino na GPU local, com progresso por época e artefatos."],
  ["modelos", "Modelos", "F4", "Avaliação, comparação entre versões e promoção do modelo ativo."],
  ["configuracoes", "Configurações", "F6", "Linhas, câmeras, regras de saída, usuários e licença."],
] as const;

export const router = createBrowserRouter([
  {
    path: "/",
    element: <Layout />,
    children: [
      { index: true, element: <Ambiente /> },
      { path: "imagens", element: <Imagens /> },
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
