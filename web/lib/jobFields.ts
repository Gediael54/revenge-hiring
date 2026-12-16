/**
 * Raw job fields (as the robot stored them) mapped to the fixed options of the jobs filters, so every profile sees
 * the same choices: "100% Remoto (CLT)" is "Remoto" for the work mode and "CLT" for the contract.
 */

const plain = (s: string | null | undefined) =>
  (s ?? "")
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase();

export const WORK_MODES = ["Remoto", "Híbrido", "Presencial", "Não informado"] as const;
export type WorkMode = (typeof WORK_MODES)[number];

/** Work mode of a job. Hybrid wins over remote ("Remoto ou híbrido" asks for the office some days). */
export function workMode(raw: string | null | undefined): WorkMode {
  const t = plain(raw);
  if (/hibrid|hybrid/.test(t)) return "Híbrido";
  if (/remot|home ?office|anywhere|teletrabalho|wfh/.test(t)) return "Remoto";
  if (/presencial|on-?site|escritorio|in office/.test(t)) return "Presencial";
  return "Não informado";
}

export const CONTRACTS = ["CLT", "PJ", "Estágio", "Outro", "Não informado"] as const;
export type Contract = (typeof CONTRACTS)[number];

/** Contract types a job offers: "CLT ou PJ" is both; text that names none of them is "Outro". */
export function contractTypes(raw: string | null | undefined): Contract[] {
  const t = plain(raw).trim();
  if (!t || /^nao informad/.test(t)) return ["Não informado"];
  const found: Contract[] = [];
  if (/\bclt\b/.test(t)) found.push("CLT");
  if (/\bpj\b|pessoa juridica|contractor|freelanc/.test(t)) found.push("PJ");
  if (/estagi|intern/.test(t)) found.push("Estágio");
  return found.length ? found : ["Outro"];
}

export const SALARY_BANDS = [
  "Até R$ 5 mil",
  "R$ 5 a 10 mil",
  "R$ 10 a 15 mil",
  "R$ 15 a 20 mil",
  "Acima de R$ 20 mil",
  "Não informado",
] as const;
export type SalaryBand = (typeof SALARY_BANDS)[number];

/** Highest monthly value written in a salary text ("R$ 9.000 a R$ 12.000" -> 12000; "8k" -> 8000), or null. */
export function monthlySalary(raw: string | null | undefined): number | null {
  const t = plain(raw);
  const values: number[] = [];
  for (const m of t.matchAll(/(\d{1,3}(?:[.\s]\d{3})+|\d+)(?:,\d{1,2})?\s*(mil\b|k\b)?/g)) {
    let n = Number(m[1].replace(/[.\s]/g, ""));
    if (m[2]) n *= 1000;
    if (n >= 500) values.push(n); // "3 dias", "40 horas" are not salaries
  }
  if (!values.length) return null;
  const top = Math.max(...values);
  return /\bano\b|anual|per year|\/ ?ano|yearly/.test(t) ? Math.round(top / 12) : top;
}

/** The salary band of a job, by the highest monthly value it states. */
export function salaryBand(raw: string | null | undefined): SalaryBand {
  const n = monthlySalary(raw);
  if (n === null) return "Não informado";
  if (n <= 5000) return "Até R$ 5 mil";
  if (n <= 10000) return "R$ 5 a 10 mil";
  if (n <= 15000) return "R$ 10 a 15 mil";
  if (n <= 20000) return "R$ 15 a 20 mil";
  return "Acima de R$ 20 mil";
}
