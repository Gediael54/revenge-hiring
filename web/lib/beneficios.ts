import { normalizar } from "./busca";

/** Benefícios reconhecidos no texto da vaga; o filtro de vagas usa a lista que a pessoa marcar. */

export const TIPOS = [
  { id: "saude", rotulo: "Plano de saúde", re: /(plano de saude|assistencia medica|seguro saude|convenio medico|health insurance|medical)/ },
  { id: "alimentacao", rotulo: "VR / VA", re: /(\bvr\b|\bva\b|vale[ -]refeicao|vale[ -]alimentacao|alimentacao|refeicao|caju|flash|swile|alelo|ticket|sodexo|pluxee|meal|food)/ },
  { id: "odonto", rotulo: "Odontológico", re: /odonto|dental/ },
  { id: "vida", rotulo: "Seguro de vida", re: /seguro de vida|life insurance/ },
  { id: "plr", rotulo: "PLR / bônus", re: /\bplr\b|\bppr\b|participacao nos lucros|bonus|profit sharing/ },
  { id: "academia", rotulo: "Gympass / Wellhub", re: /gympass|wellhub|totalpass|academia|\bgym\b/ },
  { id: "homeoffice", rotulo: "Auxílio home office", re: /home office|auxilio remoto|teletrabalho|ajuda de custo/ },
  { id: "previdencia", rotulo: "Previdência", re: /previdencia|pension/ },
  { id: "dayoff", rotulo: "Day off", re: /day off|folga (?:no )?aniversario/ },
  { id: "licenca", rotulo: "Licença estendida", re: /licenca (?:maternidade|paternidade|parental) estendida|extended (?:parental|maternity|paternity)/ },
  { id: "creche", rotulo: "Auxílio-creche", re: /auxilio[ -]creche|childcare/ },
  { id: "educacao", rotulo: "Educação / cursos", re: /educacao|cursos|certificac|idiomas|universidade corporativa|learning|stipend/ },
  { id: "acoes", rotulo: "Ações / equity", re: /stock|equity|\bacoes\b|\brsu\b/ },
  { id: "mental", rotulo: "Saúde mental", re: /zenklub|terapia|saude mental|mental health/ },
] as const;

export type TipoBeneficio = (typeof TIPOS)[number]["id"];

/** Benefícios que a vaga oferece, na ordem da lista TIPOS. */
export function beneficiosDaVaga(v: { beneficios?: string | null; plano_saude?: string | null }): TipoBeneficio[] {
  const texto = normalizar(v.beneficios ?? "").trim();
  const informado = Boolean(texto) && !/^nao informado\.?$/.test(texto);
  return TIPOS.filter((t) => (t.id === "saude" && v.plano_saude === "Sim") || (informado && t.re.test(texto))).map((t) => t.id);
}

export function rotulo(id: TipoBeneficio): string {
  return TIPOS.find((t) => t.id === id)!.rotulo;
}
