/**
 * "Meu perfil" in sections, as the form edits it. The API (api/app/modules/profiles) reads and completes the
 * sections, reads old text-only profiles into them and writes the text the robot reads; here are only the shapes,
 * the empty items the editor adds and the live preview of a story's line.
 */

export type Contatos = {
  nome: string;
  email: string;
  telefone: string;
  cidade: string;
  linkedin: string;
  github: string;
  portfolio: string;
};
export type GrupoSkills = { categoria: string; itens: string };
/**
 * An achievement written as a story (what "Minha base" builds from raw text): the situation, what was done, the
 * result and its number, and the tools. The resume engine (src/vagas/engines/resume.py) turns it into one XYZ
 * line in the job's wording. `novo` marks what the organizer added and nobody reviewed yet.
 */
export type Historia = {
  id: string;
  contexto: string;
  acao: string;
  resultado: string;
  metrica: string;
  tecnologias: string[];
  novo?: boolean;
};
/** A plain line (written by hand or imported) or a story. */
export type Conquista = string | Historia;
export type ExperienciaPerfil = { empresa: string; cargo: string; periodo: string; local: string; conquistas: Conquista[] };
export type FormacaoPerfil = { curso: string; instituicao: string; periodo: string; status: string };
export type IdiomaPerfil = { idioma: string; nivel: string };
export type ProjetoPerfil = { nome: string; descricao: string; link: string };

export type PerfilEstruturado = {
  contatos: Contatos;
  resumo: string;
  skills: GrupoSkills[];
  experiencias: ExperienciaPerfil[];
  formacao: FormacaoPerfil[];
  certificacoes: string[];
  idiomas: IdiomaPerfil[];
  projetos: ProjetoPerfil[];
  /** "Outras informações": notas livres e tudo que deTexto não reconheceu. */
  preferencias_texto: string;
};

export const novaExperiencia = (): ExperienciaPerfil => ({ empresa: "", cargo: "", periodo: "", local: "", conquistas: [""] });
export const novaFormacao = (): FormacaoPerfil => ({ curso: "", instituicao: "", periodo: "", status: "" });
export const novoIdioma = (): IdiomaPerfil => ({ idioma: "", nivel: "" });
export const novoProjeto = (): ProjetoPerfil => ({ nome: "", descricao: "", link: "" });
export const novoGrupoSkills = (): GrupoSkills => ({ categoria: "", itens: "" });

export const ehHistoria = (c: Conquista): c is Historia => typeof c === "object";

let contador = 0;
export const novoId = () => `h${Date.now().toString(36)}${(contador++).toString(36)}${Math.random().toString(36).slice(2, 6)}`;

/** An empty story for the editor. */
export const novaHistoria = (): Historia => ({ id: novoId(), contexto: "", acao: "", resultado: "", metrica: "", tecnologias: [] });

const semPonto = (t: string) => t.trim().replace(/[.;]+$/, "");
const comTecnologias = (acao: string, tecnologias: string[], resto = "") => {
  const dito = `${resto} ${acao}`.toLowerCase();
  const faltam = tecnologias.filter((t) => !dito.includes(t.toLowerCase()));
  return faltam.length ? `${acao}${acao ? " " : ""}(${faltam.join(", ")})` : acao;
};

/**
 * The story as one resume line, Google XYZ (result and number, then how): what the resume engine writes, before it
 * swaps in the job's wording. Without a result, the action leads.
 */
export function linhaXYZ(h: Historia): string {
  const resultado = semPonto(h.resultado);
  const metrica = semPonto(h.metrica);
  const acao = comTecnologias(semPonto(h.acao), h.tecnologias, `${resultado} ${metrica}`);
  if (resultado) {
    const cabeca = [resultado, metrica].filter(Boolean).join(" ");
    return `${[cabeca, acao].filter(Boolean).join(", ")}.`;
  }
  if (!acao) return "";
  return metrica ? `${acao} (${metrica}).` : `${acao}.`;
}
