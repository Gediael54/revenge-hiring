import { vi } from "vitest";
import type { FacetKey, JobList, JobOption, Status, Vaga } from "@/lib/tipos";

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

const FIXED: Partial<Record<FacetKey, string[]>> = {
  track: ["Engenharia de Dados", "Backend", "Dados", "Outras áreas"],
  level: ["Estágio", "Júnior", "Pleno", "Sênior", "Especialista", "Liderança", "Não informado"],
  work_mode: ["Remoto", "Híbrido", "Presencial", "Não informado"],
  salary_band: ["Até R$ 5 mil", "R$ 5 a 10 mil", "R$ 10 a 15 mil", "R$ 15 a 20 mil", "Acima de R$ 20 mil", "Não informado"],
  contract: ["CLT", "PJ", "Estágio", "Outro", "Não informado"],
  benefit: Object.keys(BENEFITS),
  published: ["0", "1", "3", "7", "30"],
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

const LABEL = {
  track: "track", stack: "stack", level: "levels", work_mode: "work_mode", salary_band: "salary_band",
  contract: "contracts", benefit: "benefits", company: "company", platform: "platform",
} as const;
const valuesOf = (v: Vaga, k: keyof typeof LABEL) => [v[LABEL[k]] ?? []].flat();
const within = (v: Vaga, days: string) => days === "0" || Date.now() - Date.parse(v.coletada_em) <= Number(days) * 86_400_000;
const INACTIVE: Status[] = ["Encerrada", "Descartada", "Não aderente", "Arquivada"];

/** GET /jobs over these jobs: a stand-in with just enough of the filters for the screen's tests (the API's own
 * tests check the real ones). */
export function answer(jobs: Vaga[], query: string): JobList {
  const q = new URLSearchParams(query);
  const facets = Object.keys(LABEL) as (keyof typeof LABEL)[];
  const passes = (v: Vaga, skip?: FacetKey) =>
    (q.get("status") ? v.status === q.get("status") : !INACTIVE.includes(v.status)) &&
    `${v.titulo} ${v.empresa} ${v.requisitos}`.toLowerCase().includes((q.get("q") ?? "").toLowerCase()) &&
    (skip === "published" || within(v, q.get("published") ?? "0")) &&
    facets.every((k) => {
      const wanted = q.getAll(k);
      if (k === skip || !wanted.length) return true;
      const has = (x: string) => valuesOf(v, k).includes(x);
      const hit = k === "stack" || k === "benefit" ? wanted.every(has) : wanted.some(has);
      return k === "company" && q.get("company_mode") === "hide" ? !hit : hit;
    });
  const count = (k: FacetKey, value: string) =>
    jobs.filter((v) => passes(v, k) && (k === "published" ? within(v, value) : valuesOf(v, k).includes(value))).length;
  const times = (k: keyof typeof LABEL, x: string) => jobs.filter((v) => valuesOf(v, k).includes(x)).length;
  const options = Object.fromEntries(
    ([...facets, "published"] as FacetKey[]).map((k): [FacetKey, JobOption[]] => {
      const inJobs = k === "published" ? [] : [...new Set(jobs.flatMap((v) => valuesOf(v, k)))].sort((a, b) => times(k, b) - times(k, a) || a.localeCompare(b));
      const names = k === "track" ? FIXED.track!.filter((t) => inJobs.includes(t)) : (FIXED[k] ?? inJobs);
      return [k, names.map((value) => ({ value, label: k === "benefit" ? BENEFITS[value] : value, count: count(k, value) }))];
    }),
  ) as JobList["options"];
  const by: Record<string, (a: Vaga, b: Vaga) => number> = {
    recent: (a, b) => b.coletada_em.localeCompare(a.coletada_em) || b.id - a.id,
    title: (a, b) => a.titulo.localeCompare(b.titulo),
    company: (a, b) => a.empresa.localeCompare(b.empresa),
  };
  const found = jobs.filter((v) => passes(v)).sort(by[q.get("sort") ?? "recent"]);
  const status_counts: JobList["status_counts"] = {};
  for (const v of jobs) status_counts[v.status] = (status_counts[v.status] ?? 0) + 1;
  return {
    active: true, last_run: null, total: found.length, page_size: 50, status_counts, options,
    jobs: found.slice(0, Number(q.get("limit") ?? 50)) as JobList["jobs"],
  };
}

/** The site's /api/jobs over these jobs, as `fetch`. */
export function serveJobs(jobs: Vaga[]) {
  const fetchJobs = vi.fn<(url: string, init?: RequestInit) => Promise<Response>>(async (url) => Response.json(answer(jobs, url.split("?")[1])));
  vi.stubGlobal("fetch", fetchJobs);
  return fetchJobs;
}
