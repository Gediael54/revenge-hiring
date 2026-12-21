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

export const MODALIDADES = ["Remoto", "Híbrido", "Presencial"] as const;
export type Modalidade = (typeof MODALIDADES)[number];

export type Contato = { texto: string; url?: string };
export type Competencia = { categoria: string; itens: string };
export type Experiencia = {
  cargo: string;
  empresa: string;
  periodo: string;
  local?: string;
  topicos: string[];
};
export type Projeto = { nome: string; descricao: string };
export type Formacao = { curso: string; instituicao: string; periodo?: string };

export type Curriculo = {
  nome: string;
  subtitulo: string;
  contatos: Contato[];
  resumo: string;
  competencias: Competencia[];
  experiencias: Experiencia[];
  projetos?: Projeto[];
  formacao: Formacao[];
  certificacoes?: string[];
  idiomas?: string[];
};

/** A resume after `normalizar`: every optional field filled in, so editors never need a fallback. */
export type CompleteResume = Required<Omit<Curriculo, "contatos" | "experiencias" | "formacao">> & {
  contatos: Required<Contato>[];
  experiencias: Required<Experiencia>[];
  formacao: Required<Formacao>[];
};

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
  /** the job's track, computed on the server from the track rules (lib/tracks.ts); not a column */
  track?: string;
  /** the technologies the job asks for, computed on the server from the technology dictionary (lib/vagas.ts,
   * stackDaVaga); not a column */
  stack?: string[];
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
  /** Texto que o robô lê (gerado a partir de perfil_estruturado pelo site). */
  perfil: string;
  /** Seções do Meu Perfil; null em perfis antigos, que só têm o texto. */
  perfil_estruturado: PerfilEstruturado | null;
  cargos: string;
  nao_quero: string;
  modalidades: Modalidade[];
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
