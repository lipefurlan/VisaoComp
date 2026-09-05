import { afterEach, describe, expect, it, vi } from "vitest";

import { api, configurarAuth, ErroApi } from "@/api/client";

function responder(status: number, corpo?: unknown): void {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () =>
      corpo === undefined
        ? new Response(null, { status })
        : new Response(JSON.stringify(corpo), {
            status,
            headers: { "Content-Type": "application/json" },
          }),
    ),
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
  configurarAuth(
    () => null,
    () => {},
  );
});

describe("mensagem de erro", () => {
  it("usa o `detail` string do FastAPI", async () => {
    responder(403, { detail: "Licença inválida: licenca expirada em 01/01/2026" });

    await expect(api("/auth/login")).rejects.toThrow(/Licença inválida/);
  });

  it("junta o `detail` lista dos erros de validação", async () => {
    responder(422, {
      detail: [
        { loc: ["body", "senha"], msg: "Field required" },
        { loc: ["body", "email"], msg: "Input should be a valid string" },
      ],
    });

    await expect(api("/projetos")).rejects.toThrow(
      "Field required; Input should be a valid string",
    );
  });

  it("não quebra quando a resposta não é JSON", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("<html>502</html>", { status: 502 })));

    await expect(api("/x")).rejects.toThrow("Falha na requisição (502)");
  });
});

describe("sessão", () => {
  it("derruba a sessão no primeiro 401", async () => {
    const expirou = vi.fn();
    configurarAuth(() => "token-velho", expirou);
    responder(401, { detail: "Credenciais invalidas ou expiradas" });

    await expect(api("/auth/eu")).rejects.toBeInstanceOf(ErroApi);
    expect(expirou).toHaveBeenCalledOnce();
  });

  it("envia o Bearer quando há token", async () => {
    const espia = vi.fn(
      async (_url: string, _init: RequestInit) => new Response("{}", { status: 200 }),
    );
    vi.stubGlobal("fetch", espia);
    configurarAuth(
      () => "abc123",
      () => {},
    );

    await api("/auth/eu");

    const cabecalhos = espia.mock.calls[0]![1].headers as Record<string, string>;
    expect(cabecalhos.Authorization).toBe("Bearer abc123");
  });

  it("omite o Bearer quando não há token", async () => {
    const espia = vi.fn(
      async (_url: string, _init: RequestInit) => new Response("{}", { status: 200 }),
    );
    vi.stubGlobal("fetch", espia);

    await api("/sistema/saude");

    const cabecalhos = espia.mock.calls[0]![1].headers as Record<string, string>;
    expect(cabecalhos.Authorization).toBeUndefined();
  });
});

it("204 não tenta desserializar corpo", async () => {
  responder(204);

  await expect(api("/treinos/1")).resolves.toBeUndefined();
});
