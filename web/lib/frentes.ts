import dicionario from "./tecnologias.json";
import type { Vaga } from "./tipos";
import { tecnologiasEm, termosDoDicionario } from "./organizar";

/**
 * The "frente" (area) of a job, by deterministic rules over the title (no AI), so every job has one, old ones too.
 * The robot's own column only knew four values (Backend, Dados, IA, Misto) and left many jobs empty.
 * Order matters: the more specific rule first ("Full Stack" before "Front-end" and "Backend").
 */
import regrasJson from "./frentes.json";

/**
 * The "frente" (area) of a job, by deterministic rules over the title (no AI), so every job has one, old ones too.
 * The rules live in config/frentes.yaml (web/lib/frentes.json is generated from it); the robot reads the same file
 * in src/vagas/engines/frentes.py, so the site and the match decision agree.
 */
type Regra = { frente: string; titulo: string; exclusiva?: boolean };
type Regras = { regras: Regra[]; genericas?: Regra[]; back_no_titulo: string; cargo_de_tecnologia: string; outras: string; areas_do_catalogo: Record<string, string> };
const R = regrasJson as Regras;

export const FRENTES = [...R.regras.map((r) => r.frente), ...(R.genericas ?? []).map((r) => r.frente), R.outras].filter((x, i, a) => a.indexOf(x) === i);
export type Frente = string;

const REGRAS: [Frente, RegExp][] = R.regras.map((r) => [r.frente, new RegExp(r.titulo)]);
const GENERICAS: [Frente, RegExp][] = (R.genericas ?? []).map((r) => [r.frente, new RegExp(r.titulo)]);
const BACK_NO_TITULO = new RegExp(R.back_no_titulo);
const TECH = new RegExp(R.cargo_de_tecnologia);
const EXCLUSIVAS = new Set(R.regras.filter((r) => r.exclusiva).map((r) => r.frente));
const AREA_PARA_FRENTE: Record<string, Frente> = R.areas_do_catalogo;
const AREA_DO_TERMO = new Map((dicionario.termos as { nome: string; area: string }[]).map((t) => [plano(t.nome), t.area]));

function plano(s: string): string {
  return s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

const CACHE = new Map<number, Frente>();

/** The area of a job: rules over the title; for a vague title, the stack it asks for; otherwise "Outras áreas". */
export function frenteDaVaga(v: Pick<Vaga, "id" | "titulo" | "requisitos">): Frente {
  const pronta = CACHE.get(v.id);
  if (pronta) return pronta;
  // "Engenheiro(a)" -> "engenheiro"; spaces collapsed so "engenheiro de software" matches
  const titulo = plano(v.titulo ?? "").replace(/\((a|o|as|os)\)/g, "").replace(/\s+/g, " ");
  // the title without its notes first: "Java/.NET (foco em SRE)" is a backend job; the notes only break a tie
  const nucleo = titulo.replace(/\([^)]*\)|\[[^\]]*\]/g, " ");
  // an exclusive (non-tech) rule does not win when the title also names a tech role
  const regras = TECH.test(titulo) ? REGRAS.filter(([n]) => !EXCLUSIVAS.has(n)) : REGRAS;
  let f: Frente | undefined = regras.find(([, r]) => r.test(nucleo))?.[0] ?? regras.find(([, r]) => r.test(titulo))?.[0];
  // "Java / Angular", ".NET / React": a backend language and a front-end framework in the title is full stack
  if (f === "Front-end" && BACK_NO_TITULO.test(nucleo)) f = "Full Stack";
  if (!f) {
    const votos = new Map<string, number>();
    for (const t of tecnologiasEm(`${v.titulo ?? ""}. ${v.requisitos ?? ""}`, termosDoDicionario())) {
      const area = AREA_DO_TERMO.get(plano(t));
      if (area && AREA_PARA_FRENTE[area]) votos.set(area, (votos.get(area) ?? 0) + 1);
    }
    const [melhor] = [...votos.entries()].sort((a, b) => b[1] - a[1]);
    f = melhor && melhor[1] >= 2 ? AREA_PARA_FRENTE[melhor[0]] : (GENERICAS.find(([, r]) => r.test(titulo))?.[0] ?? R.outras);
  }
  CACHE.set(v.id, f);
  return f;
}
