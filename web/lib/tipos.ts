import type { PerfilEstruturado } from "./perfil";

export const STATUS = [
  "Nova",
  "Candidatei",
  "Entrevista",
  "Proposta",
  "Encerrada",
  "Descartada",
  "Não aderente",
  "Arquivada",
] as const;
export type Status = (typeof STATUS)[number];

export type Contato = { texto: string; url: string };
export type Competencia = { categoria: string; itens: string };
export type Experiencia = {
  cargo: string;
  empresa: string;
  periodo: string;
  local: string;
  topicos: string[];
};
export type Projeto = { nome: string; descricao: string };
export type Formacao = { curso: string; instituicao: string; periodo: string };

/** A resume as the API answers it: every field filled (api/app/modules/resumes, `complete`). */
export type Curriculo = {
  nome: string;
  subtitulo: string;
  contatos: Contato[];
  resumo: string;
  competencias: Competencia[];
  experiencias: Experiencia[];
  projetos: Projeto[];
  formacao: Formacao[];
  certificacoes: string[];
  idiomas: string[];
};

/** A line of the profile and its translation (GET /resumes/translations). `text`: null until the robot translates it. */
export type TranslatedLine = { source: string; field: string; text: string | null; edited: boolean };
export type Translations = { language: "pt" | "en"; lines: TranslatedLine[] };

export type Vaga = {
  id: number;
  perfil_id: string;
  coletada_em: string;
  url: string;
  titulo: string;
  empresa: string;
  tipo: string;
  localizacao: string;
  senioridade: string;
  atividades: string;
  requisitos: string;
  beneficios: string;
  salario: string;
  plano_saude: string;
  contrato: string;
  frente: string;
  /** Labels the API computes from the rule tables (api/app/modules/jobs, GET /jobs); not columns. */
  /** the match engine's track */
  track?: string;
  /** the technologies the job asks for (title and requirements) */
  stack?: string[];
  /** seniority levels it states ("Sênior (Tech Lead)": Sênior and Liderança) */
  levels?: string[];
  work_mode?: string;
  salary_band?: string;
  contracts?: string[];
  /** benefit keys (what the "Benefícios" filter keeps) and their names, in the same order */
  benefits?: string[];
  benefit_labels?: string[];
  /** company name as the filter shows it; hiring platform ("Gupy", "LinkedIn"…) */
  company?: string;
  platform?: string;
  origem: string;
  tipo_fonte: string;
  idioma: "pt" | "en";
  aderente: boolean;
  motivo: string;
  /** the match engine rule that decided (api/app/modules/matching RULE_LABELS); "" when Claude decided */
  match_rule?: string;
  /** the engine's score, 0-100; null when Claude decided */
  match_score?: number | null;
  sobre_mim: string;
  curriculo: Curriculo | null;
  curriculo_editado: Curriculo | null;
  curriculo_link: string | null;
  status: Status;
  notas: string;
  /** last change of the row (a trigger keeps it); the resume editor starts over when it changes */
  atualizada_em?: string;
};

export type Perfil = {
  id: string;
  nome: string;
  ativo: boolean;
  /** The sections, always complete: the API reads an old text-only profile into them. */
  perfil_estruturado: PerfilEstruturado;
  cargos: string;
  nao_quero: string;
  modalidades: string[];
  salario_minimo: number;
  beneficios_desejados: string;
  termos_busca: string[];
  palavras_incluir: string[];
  palavras_excluir: string[];
  max_vagas_dia: number;
  /** cities accepted for on-site or hybrid work; empty = any city (the match engine's "city" rule) */
  cidades_aceitas: string[];
  /** affirmative groups the person declared (affirmative_groups.id); optional, sensitive, read only by the owner */
  grupos_afirmativos: string[];
};

/** A row of affirmative_groups, for the profile screen. */
export type AffirmativeGroup = { id: string; label: string };

/** "Meu perfil" as the API sends it (GET /profiles/me): the profile and the options of its form. */
export type MyProfile = { profile: Perfil; work_modes: string[]; affirmative_groups: AffirmativeGroup[] };

/** The filters of the job list, as the API names them. */
export type FacetKey =
  | "track" | "stack" | "level" | "work_mode" | "salary_band" | "contract" | "benefit" | "company" | "platform" | "published";
/** An option of a filter and how many jobs it would show with the other filters as they are. */
export type JobOption = { value: string; label: string; count: number };

/** A job as the list shows it: without its long texts. */
export type JobCard = Pick<
  Vaga,
  | "id" | "coletada_em" | "url" | "titulo" | "empresa" | "localizacao" | "senioridade" | "salario" | "contrato" | "origem"
  | "status" | "motivo" | "match_rule"
> & { track: string; work_mode: string; benefit_labels: string[] };

/** GET /jobs */
export type JobList = {
  active: boolean;
  last_run: { started_at: string; new_jobs: number; ruled_out: number; failed: number } | null;
  /** the first `limit` of the `total` jobs that pass the filters */
  jobs: JobCard[];
  total: number;
  page_size: number;
  /** jobs of each status among the ones the search found, whatever the filters */
  status_counts: Partial<Record<Status, number>>;
  options: Record<FacetKey, JobOption[]>;
};
