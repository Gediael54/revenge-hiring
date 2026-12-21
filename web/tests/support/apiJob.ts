import type { JobOptions, Vaga } from "@/lib/tipos";

/**
 * A test job as GET /jobs answers it: the labels the API computes from the rule tables, here a stand-in that
 * covers only the values these tests use (the API's own tests check the real rules).
 */
const TECH = ["Python", "Airflow", "Go", "Kafka", "Java", "SQL", "Spark", "dbt", "AWS", "Docker", "Kubernetes", "Scala", "Terraform"];
// key -> [label, a word of the benefits text that names it]
const BENEFIT_WORDS: Record<string, [string, RegExp]> = {
  saude: ["Plano de saúde", /plano de sa[uú]de|m[eé]dic/i],
  alimentacao: ["VR / VA", /\bvr\b|\bva\b|vale|refei|alimenta/i],
  odonto: ["Odontológico", /odonto|dental/i],
  vida: ["Seguro de vida", /seguro de vida/i],
  plr: ["PLR / bônus", /\bplr\b|b[oô]nus/i],
  academia: ["Gympass / Wellhub", /gympass|wellhub|academia/i],
  homeoffice: ["Auxílio home office", /home office/i],
  previdencia: ["Previdência", /previd[eê]ncia/i],
  dayoff: ["Day off", /day off/i],
  licenca: ["Licença estendida", /licen[cç]a .*estendida/i],
  creche: ["Auxílio-creche", /creche/i],
  educacao: ["Educação / cursos", /educa[cç][aã]o|cursos/i],
  acoes: ["Ações / equity", /a[cç][oõ]es|equity|stock/i],
  mental: ["Saúde mental", /terapia|sa[uú]de mental/i],
};
const BENEFITS = Object.fromEntries(Object.entries(BENEFIT_WORDS).map(([k, [label]]) => [k, label]));

export const OPTIONS: JobOptions = {
  track: ["Engenharia de Dados", "Backend", "Dados", "Outras áreas"],
  level: ["Estágio", "Júnior", "Pleno", "Sênior", "Especialista", "Liderança", "Não informado"],
  work_mode: ["Remoto", "Híbrido", "Presencial", "Não informado"],
  salary_band: ["Até R$ 5 mil", "R$ 5 a 10 mil", "R$ 10 a 15 mil", "R$ 15 a 20 mil", "Acima de R$ 20 mil", "Não informado"],
  contract: ["CLT", "PJ", "Estágio", "Outro", "Não informado"],
  benefit: Object.entries(BENEFITS).map(([value, label]) => ({ value, label })),
};

function band(salario: string): string {
  const n = Math.max(0, ...[...salario.matchAll(/\d[\d.]*/g)].map((m) => Number(m[0].replace(/\./g, ""))));
  if (!n) return "Não informado";
  if (n <= 5000) return "Até R$ 5 mil";
  if (n <= 10000) return "R$ 5 a 10 mil";
  if (n <= 15000) return "R$ 10 a 15 mil";
  if (n <= 20000) return "R$ 15 a 20 mil";
  return "Acima de R$ 20 mil";
}

export function labeled(v: Vaga): Vaga {
  const benefits = [
    ...(v.plano_saude === "Sim" ? ["saude"] : []),
    ...Object.entries(BENEFIT_WORDS)
      .filter(([k, [, words]]) => !(k === "saude" && v.plano_saude === "Sim") && words.test(v.beneficios ?? ""))
      .map(([k]) => k),
  ];
  return {
    track: v.frente || "Outras áreas",
    stack: TECH.filter((t) => new RegExp(`\\b${t}\\b`, "i").test(`${v.titulo} ${v.requisitos}`)),
    levels: [v.senioridade || "Não informado"],
    work_mode: /h[íi]brid/i.test(v.tipo) ? "Híbrido" : /remot/i.test(v.tipo) ? "Remoto" : /presencial/i.test(v.tipo) ? "Presencial" : "Não informado",
    salary_band: band(v.salario ?? ""),
    contracts: v.contrato ? v.contrato.split(/ ou /i) : ["Não informado"],
    benefits,
    benefit_labels: benefits.map((b) => BENEFITS[b]),
    company: (v.empresa ?? "").trim() || "Não informada",
    platform: (v.origem ?? "").replace(/\s*\(.*\)\s*$/, "") || "Não informada",
    ...v,
  };
}
