import { create } from "zustand";
import { persist } from "zustand/middleware";

import { api, configurarAuth } from "@/api/client";

export type Perfil = "admin" | "supervisor" | "operador" | "fornecedor";

export interface Usuario {
  id: number;
  nome: string;
  email: string;
  perfil: Perfil;
  empresa_id: number;
}

export interface Licenca {
  plano: string;
  expira_em: string;
  dias_restantes: number;
  em_carencia: boolean;
}

export interface RespostaLogin {
  access_token: string;
  token_type: string;
  expira_em_horas: number;
  usuario: Usuario;
  licenca: Licenca;
}

interface EstadoAuth {
  token: string | null;
  usuario: Usuario | null;
  licenca: Licenca | null;
  entrar: (email: string, senha: string) => Promise<void>;
  /** Guarda uma sessao ja obtida - o cadastro por convite ja devolve o login,
   *  e pedir a mesma senha de novo logo em seguida seria bobagem. */
  entrarComToken: (r: RespostaLogin) => void;
  sair: () => void;
}

export const usarAuth = create<EstadoAuth>()(
  persist(
    (set) => ({
      token: null,
      usuario: null,
      licenca: null,

      entrar: async (email, senha) => {
        const r = await api<RespostaLogin>("/auth/login", {
          method: "POST",
          body: { email, senha },
        });
        set({ token: r.access_token, usuario: r.usuario, licenca: r.licenca });
      },

      entrarComToken: (r) =>
        set({ token: r.access_token, usuario: r.usuario, licenca: r.licenca }),

      sair: () => set({ token: null, usuario: null, licenca: null }),
    }),
    { name: "visaocomp.auth" },
  ),
);

// O cliente HTTP le o token daqui e derruba a sessao no primeiro 401.
configurarAuth(
  () => usarAuth.getState().token,
  () => usarAuth.getState().sair(),
);

/** Perfis que podem administrar dados (§4). O operador so ve. */
export function podeEditar(perfil: Perfil | undefined): boolean {
  return perfil === "admin" || perfil === "supervisor";
}
