import type { Curriculo } from "@/lib/tipos";

/** A resume as the API answers it (every field filled), empty but for what the test needs. */
export const resume = (fields: Partial<Curriculo> = {}): Curriculo => ({
  nome: "",
  subtitulo: "",
  contatos: [],
  resumo: "",
  competencias: [],
  experiencias: [],
  projetos: [],
  formacao: [],
  certificacoes: [],
  idiomas: [],
  ...fields,
});
