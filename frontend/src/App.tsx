import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider } from "react-router-dom";

import { Login } from "@/features/auth/Login";
import { usarAuth } from "@/features/auth/estado";
import { abrirSemLogin } from "@/features/auth/portaria";
import { router } from "@/router";

const cliente = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
});

// Lido uma vez, no carregamento. Navegar para outro endereco recarrega a
// pagina e reavalia isto do zero - nao existe caminho de dentro do app que
// mantenha a excecao aberta depois de sair do `/celular`.
const CONVITE_NA_URL = abrirSemLogin(window.location.pathname, window.location.search);

export function App() {
  const token = usarAuth((e) => e.token);

  return (
    <QueryClientProvider client={cliente}>
      {token || CONVITE_NA_URL ? <RouterProvider router={router} /> : <Login />}
    </QueryClientProvider>
  );
}
