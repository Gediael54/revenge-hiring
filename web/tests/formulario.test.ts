import { describe, expect, it } from "vitest";
import { inteiro, lista, pedidoDoFormulario, perfilDoFormulario, statusValido, urlValida } from "@/lib/formulario";

function form(campos: Record<string, string | string[]>): FormData {
  const fd = new FormData();
  for (const [k, v] of Object.entries(campos)) for (const x of [v].flat()) fd.append(k, x);
  return fd;
}

describe("lista e inteiro", () => {
  it("separa por vírgula ou linha, sem vazios nem repetidos", () => {
    expect(lista("python, go\n\njava\npython")).toEqual(["python", "go", "java"]);
    expect(lista(null)).toEqual([]);
  });
  it("limita e usa o padrão quando não é número", () => {
    expect(inteiro("50", 0, 10, 3)).toBe(10);
    expect(inteiro("-5", 0, 10, 3)).toBe(0);
    expect(inteiro("abc", 0, 10, 3)).toBe(3);
    expect(inteiro(null, 0, 10, 3)).toBe(3);
  });
});

describe("perfilDoFormulario", () => {
  it("lê todos os campos", () => {
    const r = perfilDoFormulario(
      form({
        nome: " Gediael ", ativo: "on", perfil: "Python", cargos: "Backend", nao_quero: "BI",
        modalidades: ["Remoto", "Marte"], salario_minimo: "3000", beneficios_desejados: "plano",
        termos_busca: "python\ngo", palavras_incluir: "", palavras_excluir: "vendas", max_vagas_dia: "999",
      }),
    );
    expect(r).toEqual({
      dados: {
        nome: "Gediael", ativo: true, perfil: "Python", cargos: "Backend", nao_quero: "BI", modalidades: ["Remoto"],
        salario_minimo: 3000, beneficios_desejados: "plano", termos_busca: ["python", "go"], palavras_incluir: [],
        palavras_excluir: ["vendas"], max_vagas_dia: 200,
      },
    });
  });
  it("exige nome e ao menos uma modalidade válida", () => {
    expect(perfilDoFormulario(form({ nome: "", modalidades: "Remoto" }))).toEqual({ erro: expect.stringContaining("nome") });
    expect(perfilDoFormulario(form({ nome: "x".repeat(81), modalidades: "Remoto" }))).toHaveProperty("erro");
    expect(perfilDoFormulario(form({ nome: "A" }))).toEqual({ erro: expect.stringContaining("modalidade") });
  });
  it("checkbox desmarcado = inativo", () => {
    const r = perfilDoFormulario(form({ nome: "A", modalidades: "Híbrido" }));
    expect("dados" in r && r.dados.ativo).toBe(false);
  });
});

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
  it("status e url", () => {
    expect(statusValido("Candidatei")).toBe(true);
    expect(statusValido("Qualquer")).toBe(false);
    expect(statusValido(3)).toBe(false);
    expect(urlValida("https://a.com")).toBe(true);
    expect(urlValida("ftp://a.com")).toBe(false);
    expect(urlValida("nada")).toBe(false);
  });
});
