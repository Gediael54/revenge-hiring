import { describe, expect, it } from "vitest";
import { pedidoDoFormulario, urlValida } from "@/lib/formulario";

function form(campos: Record<string, string | string[]>): FormData {
  const fd = new FormData();
  for (const [k, v] of Object.entries(campos)) for (const x of [v].flat()) fd.append(k, x);
  return fd;
}

describe("pedidoDoFormulario", () => {
  it("aceita só link, ou só descrição longa", () => {
    expect(pedidoDoFormulario(form({ perfil_id: "p", url: "https://x.com/v" }))).toHaveProperty("dados.url", "https://x.com/v");
    expect(pedidoDoFormulario(form({ perfil_id: "p", descricao: "d".repeat(60) }))).toHaveProperty("dados.descricao");
  });
  it("recusa link inválido e descrição curta sem link", () => {
    expect(pedidoDoFormulario(form({ url: "javascript:alert(1)" }))).toHaveProperty("erro");
    expect(pedidoDoFormulario(form({ descricao: "curta" }))).toHaveProperty("erro");
  });
});

describe("validadores", () => {
  it("url", () => {
    expect(urlValida("https://a.com")).toBe(true);
    expect(urlValida("ftp://a.com")).toBe(false);
    expect(urlValida("nada")).toBe(false);
  });
});
