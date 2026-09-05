import { useState, type FormEvent } from "react";

import { ErroApi } from "@/api/client";
import { Marca } from "@/components/Marca";
import { usarAuth } from "@/features/auth/estado";

export function Login() {
  const entrar = usarAuth((e) => e.entrar);
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  async function enviar(evento: FormEvent) {
    evento.preventDefault();
    setErro(null);
    setEnviando(true);
    try {
      await entrar(email, senha);
    } catch (e) {
      setErro(e instanceof ErroApi ? e.message : "Não foi possível conectar à API.");
    } finally {
      setEnviando(false);
    }
  }

  return (
    <div className="flex min-h-dvh items-center justify-center px-4 py-12">
      <div className="w-full max-w-sm">
        <div className="mb-8 text-center">
          <Marca tamanho="lg" />
          <p className="mt-2 text-sm text-tinta-fraca">
            Inspeção de qualidade por visão computacional
          </p>
        </div>

        <form
          onSubmit={enviar}
          className="rounded border border-filete bg-superficie p-6"
          noValidate
        >
          <Campo
            id="email"
            rotulo="E-mail"
            tipo="email"
            valor={email}
            aoMudar={setEmail}
            autoComplete="username"
            autoFocus
          />
          <div className="mt-4">
            <Campo
              id="senha"
              rotulo="Senha"
              tipo="password"
              valor={senha}
              aoMudar={setSenha}
              autoComplete="current-password"
            />
          </div>

          {erro && (
            <p
              role="alert"
              className="mt-4 rounded border border-alerta-borda bg-alerta-leve px-3 py-2 text-sm text-alerta"
            >
              {erro}
            </p>
          )}

          <button
            type="submit"
            disabled={enviando || !email || !senha}
            className="mt-6 w-full rounded bg-acento px-4 py-2.5 text-sm font-medium text-canvas transition-opacity hover:opacity-90 disabled:opacity-40"
          >
            {enviando ? "Entrando…" : "Entrar"}
          </button>
        </form>
      </div>
    </div>
  );
}

interface CampoProps {
  id: string;
  rotulo: string;
  tipo: string;
  valor: string;
  aoMudar: (v: string) => void;
  autoComplete?: string;
  autoFocus?: boolean;
}

function Campo({ id, rotulo, tipo, valor, aoMudar, autoComplete, autoFocus }: CampoProps) {
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block text-xs font-medium text-tinta-fraca">
        {rotulo}
      </label>
      <input
        id={id}
        type={tipo}
        value={valor}
        onChange={(e) => aoMudar(e.target.value)}
        autoComplete={autoComplete}
        autoFocus={autoFocus}
        className="w-full rounded border border-filete-forte bg-superficie-2 px-3 py-2 text-sm text-tinta placeholder:text-tinta-tenue"
      />
    </div>
  );
}
