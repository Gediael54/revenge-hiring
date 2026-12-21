/**
 * The resume for one job, assembled from the stories of "Minha base" with the job's words (#17). Deterministic, no
 * AI: the same base and job always give the same resume.
 *
 * It is the site's twin of the robot's engine (src/vagas/engines/resume.py, build_resume and compose_achievement),
 * reduced to what the site has at hand: the technology dictionary (lib/technologies.ts, read from the catalog
 * tables) instead of the robot's whole catalog. The output is the same `Curriculo` the robot writes into vagas.curriculo, so the site
 * keeps one resume path: it is saved as vagas.curriculo_editado, edited in EditorCurriculo and turned into the PDF
 * by CurriculoPdf (gerarPdf), with no new PDF code.
 *
 * - Bullets: each story in Google XYZ form (result and number, then how, with the job's technologies as tags),
 *   the ones naming more of the job's technologies first, at most MAX_BULLETS per experience. A plain line keeps
 *   its text. A technology written another way in the story ("Airflow") takes the job's wording ("Apache Airflow").
 * - Skills: the profile's groups, the job's technologies first in each group and the groups with more of them first.
 * - Nothing is invented: a technology the base does not have never appears.
 */
import { canonical } from "./interview";
import { chave, tecnologiasEm, termosDoPerfil } from "./organizar";
import { ehHistoria, type Conquista, type Historia, type PerfilEstruturado } from "./perfil";
import type { TechDictionary } from "./technologies";
import type { Contato, Curriculo } from "./tipos";

export const MAX_BULLETS = 5;
const MAX_SKILL_GROUPS = 4;
const MAX_SKILLS_PER_GROUP = 8;
const MAX_PROJECTS = 4;
const MAX_TAGS = 3;
const SUMMARY_CHARS = 450;
const SUBTITLE_TERMS = 3;

export type ResumeJob = { titulo: string; requisitos: string; atividades?: string; idioma?: "pt" | "en" };
type Lang = "pt" | "en";

const WORDS = {
  pt: { with: "com", using: "usando", and: " e ", tail: "Experiência prática com" },
  en: { with: "with", using: "using", and: " and ", tail: "Hands-on experience with" },
} as const;

/** ['a', 'b', 'c'] -> 'a, b e c'. */
export function joinList(items: string[], lang: Lang = "pt"): string {
  if (items.length <= 1) return items.join("");
  return `${items.slice(0, -1).join(", ")}${WORDS[lang].and}${items[items.length - 1]}`;
}

/** Cut at a word so the text has at most `limit` characters. */
export function cut(text: string, limit: number): string {
  const t = text.trim().replace(/\s+/g, " ");
  if (t.length <= limit) return t;
  return `${t.slice(0, limit - 1).replace(/\s+\S*$/, "").replace(/[\s,;:.]+$/, "")}…`;
}

const noStop = (t: string) => t.trim().replace(/[.;]+$/, "");

/** What the composer needs about the job: its technologies, in its wording and order, by key. */
type JobWords = { byKey: Map<string, string>; terms: TechDictionary; keyOf: (name: string) => string };

function jobWords(base: PerfilEstruturado, job: ResumeJob, dictionary: TechDictionary): JobWords {
  const terms = termosDoPerfil(base, dictionary);
  const keyOf = (name: string) => chave(canonical(name, dictionary));
  // one name per technology (tecnologiasEm already keeps one), in the job's order
  const named = tecnologiasEm(`${job.titulo}\n${job.requisitos}\n${job.atividades ?? ""}`, terms);
  return { byKey: new Map(named.map((w) => [keyOf(w), w])), terms, keyOf };
}

/** Swaps a technology written another way for the job's wording; never adds words. */
export function inJobWords(text: string, jw: JobWords): string {
  let out = text;
  for (const name of tecnologiasEm(text, jw.terms)) {
    const wanted = jw.byKey.get(jw.keyOf(name));
    if (wanted && wanted !== name) out = out.replace(name, wanted);
  }
  return out;
}

/** How many of the job's technologies the text names; a number breaks ties. */
function relevance(text: string, jw: JobWords): number {
  const named = new Set(tecnologiasEm(text, jw.terms).map(jw.keyOf));
  return [...named].filter((k) => jw.byKey.has(k)).length + (/\d/.test(text) ? 0.1 : 0);
}

const storyText = (c: Conquista) => (ehHistoria(c) ? `${c.resultado} ${c.metrica} ${c.acao} ${c.contexto} ${c.tecnologias.join(", ")}` : c);

/** Stable sort, most relevant first. */
function ranked<T>(items: T[], text: (x: T) => string, jw: JobWords): T[] {
  return items
    .map((x, i) => ({ x, i, r: relevance(text(x), jw) }))
    .sort((a, b) => b.r - a.r || a.i - b.i)
    .map(({ x }) => x);
}

/** Up to MAX_TAGS story technologies the job asks for (job wording, job order); else the first two. */
function tags(h: Historia, jw: JobWords): string[] {
  const own = new Set(h.tecnologias.map(jw.keyOf));
  const asked = [...jw.byKey].filter(([k]) => own.has(k)).map(([, w]) => w);
  return asked.length ? asked.slice(0, MAX_TAGS) : h.tecnologias.slice(0, 2);
}

/** The language of the person's own words, for the words the composer adds: nothing is translated. */
// accents, common short words, or a 1st person past verb ("ajustei")
const PORTUGUESE = /[ãõçáéíóúâêô]|\b(?:de|do|da|dos|das|com|para|em|no|na|os|as|um|uma)\b|\b[a-z]{3,}ei\b/i;
const textLang = (text: string): Lang => (PORTUGUESE.test(text) ? "pt" : "en");

/** One bullet: "resultado métrica, ação com <tags>." (XYZ); without a result the action leads; no words, no bullet. */
export function composeStory(h: Historia, jw: JobWords): string {
  const result = inJobWords(noStop(h.resultado), jw);
  const measure = noStop(h.metrica);
  let action = inJobWords(noStop(h.acao), jw);
  if (!result && !action) return "";
  const lang = textLang(`${result} ${action}`);
  const w = WORDS[lang];
  const said = new Set(tecnologiasEm(`${result} ${action}`, jw.terms).map(jw.keyOf));
  const extra = tags(h, jw).filter((t) => !said.has(jw.keyOf(t)));
  if (extra.length) {
    const list = joinList(extra, lang);
    action = !action ? `${w.using} ${list}` : ` ${action} `.includes(` ${w.with} `) ? `${action}, ${w.using} ${list}` : `${action} ${w.with} ${list}`;
  }
  if (result) return `${[[result, measure].filter(Boolean).join(" "), action].filter(Boolean).join(", ")}.`;
  return measure ? `${action} (${measure}).` : `${action}.`;
}

const bullet = (c: Conquista, jw: JobWords) => (ehHistoria(c) ? composeStory(c, jw) : inJobWords(c.trim(), jw));

// ------------------------------------------------------------------ sections
function contacts(c: PerfilEstruturado["contatos"]): Contato[] {
  const link = (v: string) => (/^https?:\/\//i.test(v) ? v : `https://${v.replace(/^\/+/, "")}`);
  const short = (v: string) => v.replace(/^https?:\/\/(www\.)?/i, "").replace(/\/$/, "");
  const out: Contato[] = [];
  if (c.email) out.push({ texto: c.email, url: `mailto:${c.email}` });
  if (c.telefone) out.push({ texto: c.telefone });
  if (c.cidade) out.push({ texto: c.cidade });
  for (const v of [c.linkedin, c.github, c.portfolio]) if (v) out.push({ texto: short(v), url: link(v) });
  return out;
}

function skills(base: PerfilEstruturado, jw: JobWords) {
  const groups = base.skills
    .map((g, i) => {
      const atoms = g.itens.split(/[,;|]/).map((x) => x.trim()).filter(Boolean);
      const asked = atoms.filter((a) => jw.byKey.has(jw.keyOf(a)));
      const items = [...asked.map((a) => jw.byKey.get(jw.keyOf(a))!), ...atoms.filter((a) => !asked.includes(a))];
      return { categoria: g.categoria, itens: items.slice(0, MAX_SKILLS_PER_GROUP).join(", "), asked: asked.length, i };
    })
    .filter((g) => g.itens);
  groups.sort((a, b) => b.asked - a.asked || a.i - b.i);
  return groups.slice(0, MAX_SKILL_GROUPS).map(({ categoria, itens }) => ({ categoria, itens }));
}

/** The resume for `job` from `base`, in the `Curriculo` shape the editor and the PDF use. */
export function buildResumeFromStories(base: PerfilEstruturado, job: ResumeJob, dictionary: TechDictionary): Curriculo {
  const lang: Lang = job.idioma === "en" ? "en" : "pt";
  const jw = jobWords(base, job, dictionary);
  const all = base.experiencias.flatMap((e) => e.conquistas.map(storyText)).join("\n");
  const skillText = base.skills.map((g) => g.itens).join(", ");
  const have = new Set(tecnologiasEm(`${all}\n${skillText}`, jw.terms).map(jw.keyOf));
  const shown = [...jw.byKey].filter(([k]) => have.has(k)).map(([, w]) => w);
  const summary = cut(base.resumo, SUMMARY_CHARS);
  return {
    nome: base.contatos.nome,
    subtitulo: [job.titulo.trim(), shown.slice(0, SUBTITLE_TERMS).join(" · ")].filter(Boolean).join(" | "),
    contatos: contacts(base.contatos),
    resumo: [summary, shown.length ? `${WORDS[lang].tail} ${joinList(shown.slice(0, 5), lang)}.` : ""].filter(Boolean).join(" "),
    competencias: skills(base, jw),
    experiencias: base.experiencias
      .filter((e) => e.empresa.trim() || e.cargo.trim())
      .map((e) => ({
        cargo: e.cargo,
        empresa: e.empresa,
        periodo: e.periodo,
        local: e.local,
        topicos: ranked(e.conquistas.filter((c) => storyText(c).trim()), storyText, jw)
          .map((c) => bullet(c, jw))
          .filter(Boolean)
          .slice(0, MAX_BULLETS),
      })),
    projetos: ranked(base.projetos.filter((p) => p.nome || p.descricao), (p) => `${p.nome} ${p.descricao}`, jw)
      .slice(0, MAX_PROJECTS)
      .map((p) => ({ nome: p.nome || cut(p.descricao, 40), descricao: [inJobWords(p.descricao, jw), p.link && `(${p.link})`].filter(Boolean).join(" ") })),
    formacao: base.formacao
      .filter((f) => f.curso || f.instituicao)
      .map((f) => ({ curso: f.curso, instituicao: f.instituicao, periodo: [f.periodo, f.status && `(${f.status})`].filter(Boolean).join(" ") })),
    certificacoes: base.certificacoes.filter((c) => c.trim()),
    idiomas: base.idiomas.filter((i) => i.idioma || i.nivel).map((i) => [i.idioma, i.nivel].filter(Boolean).join(" — ")),
  };
}
