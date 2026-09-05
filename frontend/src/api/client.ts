/**
 * Cliente HTTP da API. Em dev o Vite faz proxy de /api para :8000; em producao
 * o mesmo uvicorn serve o front e a API, entao o caminho relativo vale nos dois.
 */

export class ErroApi extends Error {
  constructor(
    readonly status: number,
    mensagem: string,
  ) {
    super(mensagem);
    this.name = "ErroApi";
  }
}

type Opcoes = Omit<RequestInit, "body"> & { body?: unknown };

/** Injetado pelo estado de auth para evitar dependencia circular. */
let obterToken: () => string | null = () => null;
let aoExpirar: () => void = () => {};

export function configurarAuth(token: () => string | null, expirou: () => void) {
  obterToken = token;
  aoExpirar = expirou;
}

export async function api<T>(caminho: string, opcoes: Opcoes = {}): Promise<T> {
  const { body, headers, ...resto } = opcoes;
  const token = obterToken();

  const resposta = await fetch(`/api${caminho}`, {
    ...resto,
    headers: {
      ...(body !== undefined ? { "Content-Type": "application/json" } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...headers,
    },
    ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
  });

  if (resposta.status === 401) {
    aoExpirar();
    throw new ErroApi(401, "Sessão expirada. Entre novamente.");
  }

  if (!resposta.ok) {
    throw new ErroApi(resposta.status, await extrairMensagem(resposta));
  }

  return resposta.status === 204 ? (undefined as T) : ((await resposta.json()) as T);
}

async function extrairMensagem(resposta: Response): Promise<string> {
  try {
    const corpo = await resposta.json();
    if (typeof corpo?.detail === "string") return corpo.detail;
    // Erro de validacao do FastAPI: lista de {loc, msg}.
    if (Array.isArray(corpo?.detail)) {
      return corpo.detail.map((d: { msg?: string }) => d.msg).filter(Boolean).join("; ");
    }
  } catch {
    /* resposta sem JSON */
  }
  return `Falha na requisição (${resposta.status})`;
}
