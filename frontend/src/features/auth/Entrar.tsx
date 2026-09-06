import { useState } from "react";

import { ErroApi, api } from "@/api/client";
import { Alerta, Botao } from "@/components/ui";
import { type RespostaLogin, usarAuth } from "@/features/auth/estado";

/**
 * Criar a própria conta a partir do convite do QR (ADR-011).
 *
 * O convite carrega a empresa e o perfil (operador, sempre). Quem se cadastra
 * escolhe só nome, e-mail e senha — o perfil não é campo desta tela nem do
 * corpo do pedido, e o servidor ignoraria se fosse.
 */
const CONVITE = (() => {
  const b = new URLSearchParams(window.location.search);
  const empresa = Number(b.get("e"));
  const ticket = b.get("c");
  const destino = b.get("d") || "/inspecao";
  return ticket && Number.isInteger(empresa) && empresa > 0
    ? { empresaId: empresa, ticket, destino }
    : null;
})();

const CAMPO =
  "mt-1 w-full rounded border border-filete-forte bg-superficie-2 px-3 py-2 text-sm";

export function Entrar() {
  const entrarComToken = usarAuth((e) => e.entrarComToken);
  const [nome, setNome] = useState("");
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [erro, setErro] = useState<string | null>(null);
  const [enviando, setEnviando] = useState(false);

  if (!CONVITE) {
    return (
      <Moldura>
        <Alerta>
          Este endereço precisa de um convite. Aponte a câmera no QR code que está na tela da
          apresentação.
        </Alerta>
      </Moldura>
    );
  }

  async function criar(evento: React.FormEvent) {
    evento.preventDefault();
    setErro(null);
    setEnviando(true);
    try {
      const r = await api<RespostaLogin>("/auth/registrar", {
        method: "POST",
        body: {
          convite: CONVITE!.ticket,
          empresa_id: CONVITE!.empresaId,
          nome,
          email,
          senha,
        },
      });
      entrarComToken(r);
      // `replace`: o convite fica no histórico e voltar para cá depois de
      // entrar só produziria um 409 de e-mail repetido.
      window.location.replace(CONVITE!.destino);
    } catch (e) {
      setErro(e instanceof ErroApi ? e.message : "Não consegui criar a conta.");
      setEnviando(false);
    }
  }

  return (
    <Moldura>
      <h1 className="text-lg font-semibold text-tinta">Criar seu acesso</h1>
      <p className="mt-1 text-sm leading-snug text-tinta-fraca">
        A conta é sua e leva o seu nome — o sistema registra quem fez o quê. Você entra como
        operador: inspeciona ao vivo e vê as próprias sessões.
      </p>

      <form onSubmit={criar} className="mt-5 space-y-3">
        <label className="block">
          <span className="text-xs text-tinta-tenue">Seu nome</span>
          <input
            value={nome}
            onChange={(e) => setNome(e.target.value)}
            autoComplete="name"
            className={CAMPO}
          />
        </label>
        <label className="block">
          <span className="text-xs text-tinta-tenue">E-mail</span>
          <input
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            autoComplete="email"
            className={CAMPO}
          />
        </label>
        <label className="block">
          <span className="text-xs text-tinta-tenue">Senha (mínimo 8 caracteres)</span>
          <input
            type="password"
            value={senha}
            onChange={(e) => setSenha(e.target.value)}
            autoComplete="new-password"
            className={CAMPO}
          />
        </label>

        {erro && <Alerta>{erro}</Alerta>}

        <Botao
          type="submit"
          disabled={enviando || !nome.trim() || !email.trim() || senha.length < 8}
        >
          {enviando ? "Criando…" : "Criar e entrar"}
        </Botao>
      </form>

      <p className="mt-5 text-[11px] leading-snug text-tinta-tenue">
        O convite expira sozinho. Se já criou conta antes, use a tela de login normal.
      </p>
    </Moldura>
  );
}

function Moldura({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-dvh items-center justify-center bg-canvas px-4 py-10">
      <div className="w-full max-w-sm">
        <p className="mb-6 text-lg font-semibold text-tinta">
          Visão<span className="text-acento">Comp</span>
        </p>
        <div className="rounded border border-filete bg-superficie p-6">{children}</div>
      </div>
    </div>
  );
}
