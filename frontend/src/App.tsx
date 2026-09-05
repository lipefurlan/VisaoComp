import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider } from "react-router-dom";

import { Login } from "@/features/auth/Login";
import { usarAuth } from "@/features/auth/estado";
import { router } from "@/router";

const cliente = new QueryClient({
  defaultOptions: { queries: { retry: 1, refetchOnWindowFocus: false } },
});

export function App() {
  const token = usarAuth((e) => e.token);

  return (
    <QueryClientProvider client={cliente}>
      {token ? <RouterProvider router={router} /> : <Login />}
    </QueryClientProvider>
  );
}
