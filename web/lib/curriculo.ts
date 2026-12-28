import type { Curriculo } from "./tipos";

export const TITULOS = {
  pt: {
    resumo: "Resumo Profissional",
    competencias: "Competências Técnicas",
    experiencias: "Experiência Profissional",
    projetos: "Projetos de Destaque",
    formacao: "Formação Acadêmica",
    certificacoes: "Certificações",
    idiomas: "Idiomas",
  },
  en: {
    resumo: "Professional Summary",
    competencias: "Technical Skills",
    experiencias: "Professional Experience",
    projetos: "Selected Projects",
    formacao: "Education",
    certificacoes: "Certifications",
    idiomas: "Languages",
  },
} as const;

/** Characters the standard PDF font (Helvetica, WinAnsi) lacks, mapped to ones it has. */
const PDF_SAFE: [RegExp, string][] = [
  [/[→⇒➜➔]/g, "->"],
  [/[←⇐]/g, "<-"],
  [/[≥]/g, ">="],
  [/[≤]/g, "<="],
  [/[✓✔]/g, "-"],
  [/[\u2009\u202f]/g, " "],
];

export function pdfText(text: string): string {
  let out = text.replace(/\s{2,}/g, " ").trim();
  for (const [re, to] of PDF_SAFE) out = out.replace(re, to);
  return out;
}

/** Applies pdfText to every string in the resume. */
export function pdfSafe(c: Curriculo): Curriculo {
  const walk = (v: unknown): unknown =>
    typeof v === "string" ? pdfText(v) : Array.isArray(v) ? v.map(walk) : v && typeof v === "object" ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, walk(x)])) : v;
  return walk(c) as Curriculo;
}

/** What the PDF draws: the editor has blank lines while the person types. What is saved is the API's to clean. */
export function filled(c: Curriculo): Curriculo {
  const cheio = (s: string) => Boolean(s.trim());
  return {
    ...c,
    contatos: c.contatos.filter((x) => cheio(x.texto)),
    competencias: c.competencias.filter((x) => cheio(x.categoria) || cheio(x.itens)),
    experiencias: c.experiencias
      .filter((x) => cheio(x.cargo) || cheio(x.empresa))
      .map((x) => ({ ...x, topicos: x.topicos.filter(cheio) })),
    projetos: c.projetos.filter((x) => cheio(x.nome)),
    formacao: c.formacao.filter((x) => cheio(x.curso)),
    certificacoes: c.certificacoes.filter(cheio),
    idiomas: c.idiomas.filter(cheio),
  };
}

/** Mesmo padrão do robô: Curriculo_<Empresa>_<Cargo>_<AAAA-MM-DD>.pdf, só ASCII. */
export function nomeArquivo(empresa: string, cargo: string, dataIso: string): string {
  const limpo = (t: string) =>
    t
      .normalize("NFD")
      .replace(/[̀-ͯ]/g, "")
      .replace(/[^A-Za-z0-9]+/g, "_")
      .replace(/^_+|_+$/g, "")
      .slice(0, 50);
  return `Curriculo_${limpo(empresa)}_${limpo(cargo)}_${dataIso.slice(0, 10)}.pdf`;
}

/** Troca de posição um item de uma lista (botões ↑ ↓ do editor). */
export function mover<T>(lista: T[], de: number, para: number): T[] {
  if (para < 0 || para >= lista.length || de === para) return lista;
  const nova = [...lista];
  const [item] = nova.splice(de, 1);
  nova.splice(para, 0, item);
  return nova;
}
