import { describe, expect, it } from "vitest";
import { analisar, casa, normalizar } from "@/lib/busca";
import { agruparSites, type Site } from "@/lib/sites";

const itau = { titulo: "Engenheiro de Dados Sênior", empresa: "Itaú", localizacao: "São Paulo", tipo: "Remoto", requisitos: "Python, Airflow, SQL", origem: "Gupy", frente: "Engenharia de Dados", contrato: "CLT", salario: "", senioridade: "Sênior" };
const nubank = { titulo: "Backend Engineer", empresa: "Nubank", localizacao: "Brasil", tipo: "Híbrido", requisitos: "Go, Kafka", origem: "Ashby", frente: "Backend", contrato: "", salario: "R$ 12 mil", senioridade: "Pleno" };
const estagio = { titulo: "Estágio em Dados", empresa: "Outra", localizacao: "", tipo: "Presencial", requisitos: "Python", origem: "Gupy", frente: "", contrato: "", salario: "", senioridade: "" };

function filtra(q: string) {
  const no = analisar(q);
  return [itau, nubank, estagio].filter((v) => casa(no, v)).map((v) => v.empresa);
}

describe("busca léxica", () => {
  it("vazia casa tudo", () => {
    expect(analisar("   ")).toBeNull();
    expect(filtra("")).toEqual(["Itaú", "Nubank", "Outra"]);
  });
  it("AND implícito e explícito, sem acento nem caixa", () => {
    expect(filtra("PYTHON airflow")).toEqual(["Itaú"]);
    expect(filtra("python AND sql")).toEqual(["Itaú"]);
    expect(filtra("python e sql")).toEqual(["Itaú"]);
    expect(filtra("itau")).toEqual(["Itaú"]);
  });
  it("OR / OU / |", () => {
    expect(filtra("kafka OR airflow")).toEqual(["Itaú", "Nubank"]);
    expect(filtra("kafka ou airflow")).toEqual(["Itaú", "Nubank"]);
    expect(filtra("kafka | airflow")).toEqual(["Itaú", "Nubank"]);
  });
  it("exclusão com - e NOT/NÃO", () => {
    expect(filtra("python -estágio")).toEqual(["Itaú"]);
    expect(filtra("python NOT estagio")).toEqual(["Itaú"]);
    expect(filtra("python não estágio")).toEqual(["Itaú"]);
  });
  it("frase exata e parênteses", () => {
    expect(filtra('"engenheiro de dados"')).toEqual(["Itaú"]);
    expect(filtra('"dados engenheiro"')).toEqual([]);
    expect(filtra("(go OR airflow) remoto")).toEqual(["Itaú"]);
    expect(filtra("-(python OR go)")).toEqual([]);
  });
  it("campo:valor, inclusive com frase e negado", () => {
    expect(filtra("empresa:nubank")).toEqual(["Nubank"]);
    expect(filtra("titulo:dados")).toEqual(["Itaú", "Outra"]);
    expect(filtra("fonte:gupy -titulo:estágio")).toEqual(["Itaú"]);
    expect(filtra('titulo:"backend engineer"')).toEqual(["Nubank"]);
    expect(filtra("local:remoto")).toEqual(["Itaú"]);
    expect(filtra("salario:mil")).toEqual(["Nubank"]);
  });
  it("campo desconhecido vira texto comum", () => {
    expect(filtra("cor:azul")).toEqual([]);
  });
  it("tolera parêntese sem par e operador solto", () => {
    expect(filtra("(python")).toEqual(["Itaú", "Outra"]);
    expect(filtra("python) kafka")).toEqual([]);
    expect(filtra("python) OR kafka")).toEqual(["Itaú", "Nubank", "Outra"]);
    expect(filtra("OR python")).toEqual(["Itaú", "Outra"]);
    expect(filtra("python NOT")).toEqual(["Itaú", "Outra"]);
    expect(filtra(")")).toEqual(["Itaú", "Nubank", "Outra"]);
  });
  it("normalizar tira acento e caixa", () => {
    expect(normalizar("ÉÇÃo")).toBe("ecao");
  });
});

describe("agruparSites", () => {
  const s = (id: number, empresa: string, sistema: string): Site => ({ id, empresa, url: `https://x/${id}`, criado_por: null, sistema, da_base: true });
  it("páginas do Claude primeiro, depois sistemas do maior para o menor, empresas em ordem", () => {
    const g = agruparSites([s(1, "Zeta", "Greenhouse"), s(2, "Alfa", "Greenhouse"), s(3, "Onetopia", "Página (Claude)"), s(4, "Itaú", "Gupy"), s(5, "X", "")]);
    expect(g.map((x) => x.sistema)).toEqual(["Página (Claude)", "Greenhouse", "Gupy"]);
    expect(g[0].sites.map((x) => x.empresa)).toEqual(["Onetopia", "X"]);
    expect(g[1].sites.map((x) => x.empresa)).toEqual(["Alfa", "Zeta"]);
  });
  it("empate de tamanho ordena pelo nome do sistema", () => {
    const g = agruparSites([s(1, "A", "Lever"), s(2, "B", "Ashby")]);
    expect(g.map((x) => x.sistema)).toEqual(["Ashby", "Lever"]);
  });
});
