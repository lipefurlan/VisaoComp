import { describe, expect, it } from "vitest";

import { abrirSemLogin } from "./portaria";

describe("portaria", () => {
  it("abre a tela do celular quando ha convite na URL", () => {
    expect(abrirSemLogin("/celular", "?p=2&c=1788653950.abc")).toBe(true);
  });

  it("nao abre a tela do celular sem convite", () => {
    expect(abrirSemLogin("/celular", "")).toBe(false);
    expect(abrirSemLogin("/celular", "?p=2")).toBe(false);
  });

  it("nao abre nenhuma outra rota, nem com convite", () => {
    // A regressao que este teste existe para impedir: alargar a excecao ate
    // ela virar uma porta dos fundos para o painel e o acervo.
    for (const rota of ["/", "/dashboard", "/imagens", "/historico", "/treinos"]) {
      expect(abrirSemLogin(rota, "?p=2&c=1788653950.abc")).toBe(false);
    }
  });

  it("nao cai em caminho parecido", () => {
    expect(abrirSemLogin("/celular/algo", "?c=x")).toBe(false);
    expect(abrirSemLogin("/celulares", "?c=x")).toBe(false);
  });
});
