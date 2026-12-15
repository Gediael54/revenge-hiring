import { normalizar } from "./busca";

/**
 * Benefícios reconhecidos no texto da vaga e nível de benefícios:
 *   3 completo — plano de saúde + alimentação (VR/VA) + pelo menos 2 extras
 *   2 bom      — plano de saúde + alimentação, ou plano de saúde + algum extra
 *   1 básico   — algum benefício informado, sem chegar ao nível 2
 *   0          — não informado
 */
export type Nivel = 0 | 1 | 2 | 3;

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

export type InfoBeneficios = { nivel: Nivel; tem: Set<TipoBeneficio> };

export function nivelBeneficios(v: { beneficios?: string | null; plano_saude?: string | null }): InfoBeneficios {
  const texto = normalizar(v.beneficios ?? "").trim();
  const informado = Boolean(texto) && !/^nao informado\.?$/.test(texto);
  const tem = new Set<TipoBeneficio>(informado ? TIPOS.filter((t) => t.re.test(texto)).map((t) => t.id) : []);
  if (v.plano_saude === "Sim") tem.add("saude");
  const saude = tem.has("saude");
  const alimentacao = tem.has("alimentacao");
  const extras = [...tem].filter((t) => t !== "saude" && t !== "alimentacao").length;
  let nivel: Nivel = 0;
  if (saude && alimentacao && extras >= 2) nivel = 3;
  else if (saude && (alimentacao || extras >= 1)) nivel = 2;
  else if (informado || saude) nivel = 1;
  return { nivel, tem };
}

export function rotulo(id: TipoBeneficio): string {
  return TIPOS.find((t) => t.id === id)!.rotulo;
}

export const ROTULO_NIVEL: Record<Nivel, string> = {
  0: "Benefícios não informados",
  1: "Benefícios nível 1",
  2: "Benefícios nível 2",
  3: "Benefícios nível 3",
};
