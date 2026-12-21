/**
 * The shapes the API answers for Minha base and the interview (api/app/modules/profiles), and that
 * entradas_perfil.relatorio keeps. Only types: the rules that make them live in the API.
 */
import type { Historia } from "./perfil";

export type CampoPergunta = "metrica" | "contexto" | "tecnologias" | "resultado" | "periodo" | "cargo";
export type Pergunta = { historia?: string; experiencia: string; campo: CampoPergunta; texto: string };
export type Relatorio = {
  /** what a whole document filled besides the stories: "Contatos (e-mail, telefone)", "2 formações"… */
  preenchidos?: string[];
  historias: { experiencia: string; historia: Historia }[];
  completadas: { experiencia: string; historia: Historia; campo: CampoPergunta }[];
  experienciasNovas: string[];
  skillsNovas: string[];
  repetidas: number;
  naoEntendidas: string[];
  perguntas: Pergunta[];
};

export type GapKind =
  | "roles"
  | "work_mode"
  | "first_experience"
  | "experience_without_stories"
  | "story_metric"
  | "job_technology"
  | "experience_role"
  | "experience_period"
  | "story_context"
  | "story_result"
  | "story_technologies"
  | "city"
  | "salary"
  | "accepted_cities";

/** One question of the interview; the page posts it back, as received, with the answer. */
export type Question = {
  kind: GapKind;
  /** stable identity of the gap: the kind plus what it is about (a story id, an experience name, a term) */
  key: string;
  /** what the question names: a story summary, an experience name, a technology */
  target: string;
  story?: string;
  experience?: number;
  term?: string;
  jobs?: number;
  text: string;
  hint: string;
  priority: number;
};
export type MapItem = { kind: GapKind; label: string; missing: number; enabled: boolean };
export type InterviewReport = Relatorio & { preenchidos: string[]; question: string; key: string; dismissed: boolean };
/** One answered question of this visit, as the interview shows it. */
export type Exchange = { question: string; answer: string; summary: string };
