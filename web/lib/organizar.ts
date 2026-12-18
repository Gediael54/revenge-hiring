/**
 * "Minha base": turns raw text about one's work (an old resume, loose notes, a LinkedIn post, an answer to a
 * question) into stories, experiences and skills of the structured profile, with rules only: no AI.
 *
 * - Lines that name a job ("Unimed Caruaru — Engenheiro de Software", "mai/2026 – atual") open an experience.
 * - A sentence is a story when it says what the person did (1st person past: "migrei", "reduzi"…) or carries a
 *   number. Its parts come from the wording: a result verb ("reduzi", "evitei"…) leads the result; the "how"
 *   starts at "com", "usando", "trocando", "reescrevendo"…; the situation is a "quando/porque/num cenário em que"
 *   clause or a problem sentence right before.
 * - Technologies come from the same dictionary the resume engine uses (lib/tecnologias.json, generated from
 *   the catalog tables by scripts/gerar_tecnologias.py) plus the profile's own skills.
 * - Nothing is deleted and nothing is invented: new stories are added (repeated ones are skipped), lines that did
 *   not become anything are listed back, and the gaps become questions. An answer to a question
 *   ("[#id metrica] …") fills that field of that story.
 */
import dicionario from "./tecnologias.json";
import { ehHistoria, type ExperienciaPerfil, type GrupoSkills, type Historia, novoId, pareceCargo, type PerfilEstruturado } from "./perfil";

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

const MAX_PERGUNTAS = 6;

// ------------------------------------------------------------------ text helpers
const semAcento = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "");
export const chave = (s: string) => semAcento(s).toLowerCase().replace(/[^a-z0-9+#/.]+/g, " ").trim();
const escapar = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
const primeiraMaiuscula = (s: string) => (s ? s[0].toUpperCase() + s.slice(1) : s);
const MARCADOR = /^\s*(?:[-•*·–—▪●◦]|\d{1,2}[.)])\s+/;

/** Sentences: one per line or list item, and long lines split at ". " / "; " before a capital letter. */
export function frases(texto: string): string[] {
  return texto
    .split(/\n+/)
    .flatMap((l) => l.replace(MARCADOR, "").split(/(?<!\b(?:ex|aprox|p|sr|sra|dr|dra|obs|etc|vs|n|nº)\.)(?<=[.;!?])\s+(?=[A-Za-zÁÉÍÓÚÂÊÔÃÕÇáéíóúâêôãõç"“(])/i))
    .map((f) => f.trim().replace(/\s+/g, " "))
    .filter((f) => f.length > 2);
}

// ------------------------------------------------------------------ technologies
type Termo = { nome: string; formas: string[]; area: string };
const SENSIVEL = new Set(["go", "rest", "r", "c", "ai", "ia", "ml", "bi", "dax"]); // only with the same capitalization

const PADROES = new Map<string, RegExp>();
function padrao(forma: string): RegExp {
  const pronto = PADROES.get(forma);
  if (pronto) return pronto;
  const r = criarPadrao(forma);
  PADROES.set(forma, r);
  return r;
}
function criarPadrao(forma: string): RegExp {
  const sensivel = SENSIVEL.has(forma.toLowerCase());
  const corpo = escapar(sensivel ? forma : semAcento(forma).toLowerCase());
  return new RegExp(`(?<![A-Za-z0-9])${corpo}(?![A-Za-z0-9])`, sensivel ? "" : "");
}

/** The dictionary alone (lib/tecnologias.json), for reading jobs. */
export const termosDoDicionario = (): Termo[] => dicionario.termos as Termo[];

/** Dictionary terms plus each atom of the profile's skills ("Python (Pandas, Polars)" -> Python, Pandas, Polars). */
export function termosDoPerfil(p: PerfilEstruturado): Termo[] {
  const base = (dicionario.termos as Termo[]).map((t) => ({ ...t, formas: [...t.formas] }));
  const conhecidas = new Set(base.flatMap((t) => t.formas.map(chave)));
  for (const g of p.skills)
    for (const atomo of g.itens.split(/[,;|()]/).map((x) => x.trim()).filter((x) => x.length > 1 && x.length < 40)) {
      if (!conhecidas.has(chave(atomo))) base.push({ nome: atomo, formas: [atomo], area: "" });
      conhecidas.add(chave(atomo));
    }
  return base;
}

/** Technologies the sentence names, in the order they appear, written as the dictionary/profile writes them. */
export function tecnologiasEm(texto: string, termos: Termo[]): string[] {
  const frase = texto.normalize("NFC");
  const plano = semAcento(frase).toLowerCase();
  const achados: { nome: string; pos: number; tam: number }[] = [];
  for (const t of termos) {
    for (const f of t.formas) {
      const sensivel = SENSIVEL.has(f.toLowerCase());
      const m = padrao(f).exec(sensivel ? semAcento(frase) : plano);
      if (m) {
        // as the person wrote it ("Airflow", not the dictionary's "Apache Airflow")
        achados.push({ nome: frase.slice(m.index, m.index + m[0].length), pos: m.index, tam: m[0].length });
        break;
      }
    }
  }
  // "Apache Airflow" beats "Airflow" at the same place; keep one name per place
  achados.sort((a, b) => a.pos - b.pos || b.tam - a.tam);
  const out: string[] = [];
  let fim = -1;
  for (const a of achados) {
    if (a.pos < fim) continue;
    if (!out.some((x) => chave(x) === chave(a.nome))) out.push(a.nome);
    fim = a.pos + a.tam;
  }
  return out;
}

// ------------------------------------------------------------------ stories
// 1st person past: "-ei" anywhere ("na Unimed automatizei…"); other forms ("construí", "fiz") at the start of the
// sentence, after a leading clause or after "eu"
const VERBO_EI = /(?<![a-zà-ú0-9])([a-zà-ú]{3,}ei)(?![a-zà-ú0-9])/i;
const VERBO_OUTRO =
  /(?:^|[,:;]\s*|\beu\s+)(fiz|fui|tive|pus|trouxe|mantive|conduzi|produzi|reduzi|constru[ií]|substitu[ií]|inclu[ií]|distribu[ií]|contribu[ií]|desenvolvi|resolvi|escrevi|defini|atendi|vendi|aprendi|mantive|corrigi|dirigi|exigi|unifiquei|investi|assumi|construi)(?![a-zà-ú0-9])/i;
const NAO_VERBO = /^(?:sei|lei|rei|bei|dei|hei|vei|mei)$/i; // short words that end in "ei" but say nothing here

export function temVerboFeito(frase: string): boolean {
  const m = VERBO_EI.exec(frase);
  return Boolean((m && !NAO_VERBO.test(m[1])) || VERBO_OUTRO.test(frase));
}
const VERBO_RESULTADO =
  /^(?:reduzi|diminu[ií]|cortei|economizei|evitei|aumentei|acelerei|dobrei|tripliquei|multipliquei|ganhei|garanti|eliminei|melhorei|otimizei|levei|subi|baixei|zerei|recuperei|poupei|salvei|evitamos|reduzimos|aumentamos|levamos)\b/i;
const CONECTOR_ACAO =
  /(?:,\s*|\s)(?=(?:com|usando|utilizando|via|atrav[eé]s d[eoa]s?|por meio d[eoa]s?|trocando|reescrevendo|migrando|criando|implementando|automatizando|adotando|aplicando|substituindo|corrigindo|separando|particionando|paralelizando|reestruturando|refatorando|unificando|introduzindo|montando|levando)\b)/i;
const CONTEXTO_INICIO = /^(?:quando|como|num cenário em que|num cenario em que|em um cenário em que|em um cenario em que|diante d[eoa]|com o problema d[eoa]|porque|já que|ja que|antes,?)\b[^,]*,\s*/i;
const CONTEXTO_FIM = /,?\s+(?:porque|pois|já que|ja que|quando)\s+(.+)$/i;
const PROBLEMA =
  /\b(?:problema|lento|lenta|demorava|levava|atrasav|falhava|falhas?|parad[oa]|travav|manual|manualmente|gargalo|custava|caro|instável|instavel|represad|erro|erros|duplicad|reenvios?|sem)\b/i;
const PROBLEMA_A_MAO = /(?:^|\s)(?:à|a) m[ãa]o\b/i; // "feitas à mão": \b does not work before "à"
const NUMERO = /\d|\b(?:metade|dobro|triplo|zero)\b/i;
const METRICA_SOLTA = /\s*\(([^)]*\d[^)]*)\)\s*\.?$/; // a trailing "(−40%)" or "(de 12 h para 11 min)"

export function pareceHistoria(frase: string): boolean {
  if (frase.length < 12) return false;
  if (temVerboFeito(frase.replace(CONTEXTO_INICIO, ""))) return true;
  // or a number that measures something: "1.735 reenvios evitados", not "Atendi9"
  return /(?<![A-Za-z])\d[\d.,]*\s*(?:%|ms|s|min|h|horas?|dias?|x|mil|k|reais|R\$)?(?![A-Za-z0-9])/.test(frase) && frase.split(" ").length >= 6;
}

/** Splits one sentence into the story fields. `contextoAntes` is a problem sentence that came right before. */
export function historiaDaFrase(frase: string, termos: Termo[], contextoAntes = ""): Historia {
  let texto = frase.trim().replace(/[.;]+$/, "");
  let contexto = "";
  const ini = CONTEXTO_INICIO.exec(texto);
  if (ini) {
    contexto = ini[0].replace(/,\s*$/, "").replace(/^(?:quando|como|porque|já que|ja que|antes,?)\s+/i, "").replace(/^n?um cen[aá]rio em que\s+|^em um cen[aá]rio em que\s+/i, "");
    texto = texto.slice(ini[0].length);
  } else {
    const fim = CONTEXTO_FIM.exec(texto);
    if (fim) {
      contexto = fim[1];
      texto = texto.slice(0, fim.index);
    }
  }
  if (!contexto && contextoAntes) contexto = contextoAntes.replace(/[.;]+$/, "");

  let metrica = "";
  const solta = METRICA_SOLTA.exec(texto);
  if (solta) {
    metrica = solta[1].trim();
    texto = texto.slice(0, solta.index);
  }

  texto = primeiraMaiuscula(texto.trim());
  let resultado = "";
  let acao = texto;
  if (VERBO_RESULTADO.test(texto)) {
    const corte = CONECTOR_ACAO.exec(texto);
    if (corte && corte.index > 8) {
      resultado = texto.slice(0, corte.index).replace(/[,\s]+$/, "");
      acao = texto.slice(corte.index).replace(/^[,\s]+/, "");
    } else {
      resultado = texto;
      acao = "";
    }
  }
  return {
    id: novoId(),
    contexto: primeiraMaiuscula(contexto.trim()),
    acao,
    resultado,
    metrica,
    tecnologias: tecnologiasEm(frase, termos),
    novo: true,
  };
}

export const temNumero = (h: Historia) => NUMERO.test(`${h.resultado} ${h.metrica} ${h.acao}`);
const assinatura = (h: Historia) => chave(`${h.resultado} ${h.acao}`).replace(/\s+/g, " ");

export function repetida(nova: Historia, existentes: Historia[]): boolean {
  const a = assinatura(nova);
  return existentes.some((h) => {
    const b = assinatura(h);
    return b === a || (a.length > 25 && b.includes(a)) || (b.length > 25 && a.includes(b));
  });
}

// ------------------------------------------------------------------ experiences
const SEP_CABECALHO = /\s+(?:—|–|-|\||@|\bna\b|\bno\b|\bat\b|\bem\b)\s+/i;
export const MES = "(?:jan|fev|feb|mar|abr|apr|mai|may|jun|jul|ago|aug|set|sep|out|oct|nov|dez|dec)[a-zç]*\\.?";
export const PERIODO_TEXTO = new RegExp(
  `((?:${MES}\\s*(?:de\\s+)?/?\\s*)?\\d{4}\\s*(?:–|-|—|a|até|to)\\s*(?:(?:${MES}\\s*(?:de\\s+)?/?\\s*)?\\d{4}|atual|presente|hoje|o momento|current|present))`,
  "i",
);

type Cabecalho = { empresa: string; cargo: string; periodo: string };

/** "Unimed Caruaru — Engenheiro de Software (mai/2026 – atual)" and similar; null for a normal sentence. */
export function cabecalho(linha: string, empresas: string[]): Cabecalho | null {
  const l = linha.replace(MARCADOR, "").trim();
  if (l.length > 120 || /[.!?]$/.test(l) && !PERIODO_TEXTO.test(l)) return null;
  if (temVerboFeito(l) && !PERIODO_TEXTO.test(l)) return null;
  const periodo = PERIODO_TEXTO.exec(l)?.[1] ?? "";
  const resto = l.replace(PERIODO_TEXTO, "").replace(/[()|,·•]+/g, " ").replace(/\s+/g, " ").trim().replace(/[\s—–-]+$/, "");
  const conhecida = empresas.find((e) => e && chave(resto).includes(chave(e)));
  const partes = resto.split(SEP_CABECALHO).map((x) => x.trim()).filter(Boolean);
  if (!periodo && !conhecida && partes.length < 2) return null;
  if (!periodo && partes.length >= 2 && !partes.some(pareceCargo) && !conhecida) return null;
  if (!resto && !periodo) return null;
  let empresa = conhecida ?? "";
  let cargo = "";
  if (partes.length >= 2) {
    const [a, b] = partes;
    if (conhecida) cargo = chave(a).includes(chave(conhecida)) ? b : a;
    else [cargo, empresa] = pareceCargo(a) && !pareceCargo(b) ? [a, b] : pareceCargo(b) ? [b, a] : [b, a];
  } else if (!conhecida) {
    if (pareceCargo(resto)) cargo = resto;
    else empresa = resto;
  }
  return { empresa: empresa.trim(), cargo: cargo.trim(), periodo: periodo.trim() };
}

export const nomeExp = (e: ExperienciaPerfil) => [e.empresa, e.cargo].filter(Boolean).join(" — ") || "Experiência sem nome";

function acharOuCriar(p: PerfilEstruturado, c: Cabecalho, rel: Relatorio): ExperienciaPerfil {
  const existente = p.experiencias.find(
    (e) => (c.empresa && e.empresa && chave(e.empresa) === chave(c.empresa)) || (!c.empresa && c.cargo && chave(e.cargo) === chave(c.cargo)),
  );
  if (existente) {
    if (!existente.periodo && c.periodo) existente.periodo = c.periodo;
    if (!existente.cargo && c.cargo) existente.cargo = c.cargo;
    return existente;
  }
  const nova: ExperienciaPerfil = { empresa: c.empresa, cargo: c.cargo, periodo: c.periodo, local: "", conquistas: [] };
  // newest first, like a resume: a job that is still "atual" goes on top
  if (/atual|presente|hoje|current|present|momento/i.test(c.periodo)) p.experiencias.unshift(nova);
  else p.experiencias.push(nova);
  rel.experienciasNovas.push(nomeExp(nova));
  return nova;
}

/** The experience a sentence talks about when no heading came before: a company it names, else the newest one. */
function experienciaCitada(p: PerfilEstruturado, frase: string): ExperienciaPerfil | undefined {
  const f = chave(frase);
  return p.experiencias.find((e) => e.empresa && f.includes(chave(e.empresa)));
}

// ------------------------------------------------------------------ skills
export function adicionarSkills(p: PerfilEstruturado, tecnologias: string[], termos: Termo[], rel: Relatorio) {
  const tem = new Set(p.skills.flatMap((g) => g.itens.split(/[,;|()]/).map(chave)).filter(Boolean));
  const areas = dicionario.areas as Record<string, string>;
  for (const t of tecnologias) {
    if (tem.has(chave(t))) continue;
    const area = termos.find((x) => x.formas.some((f) => chave(f) === chave(t)))?.area ?? "";
    const rotulo = areas[area] ?? "Outras ferramentas";
    // a group that already holds another term of the same area, else one named after the area
    const irmaos = new Set(termos.filter((x) => x.area && x.area === area).flatMap((x) => x.formas.map(chave)));
    let grupo: GrupoSkills | undefined = area ? p.skills.find((g) => g.itens.split(/[,;|]/).some((i) => irmaos.has(chave(i)))) : undefined;
    grupo ??= p.skills.find((g) => chave(g.categoria) === chave(rotulo));
    if (!grupo) {
      grupo = { categoria: rotulo, itens: "" };
      p.skills.push(grupo);
    }
    grupo.itens = grupo.itens ? `${grupo.itens}, ${t}` : t;
    tem.add(chave(t));
    rel.skillsNovas.push(t);
  }
}

// ------------------------------------------------------------------ questions (the interview)
const TEXTO_PERGUNTA: Record<CampoPergunta, (alvo: string) => string> = {
  metrica: (a) => `Teve número em "${a}"? Tempo antes e depois, %, volume, R$, pessoas atendidas…`,
  contexto: (a) => `Qual era a situação ou o problema antes de "${a}"?`,
  tecnologias: (a) => `Com quais ferramentas ou tecnologias você fez "${a}"?`,
  resultado: (a) => `O que mudou depois de "${a}"? Para o time, o cliente ou o negócio.`,
  periodo: (a) => `Qual o período em ${a}? Ex.: jan/2024 – atual.`,
  cargo: (a) => `Qual era o seu cargo em ${a}?`,
};

export const resumo = (h: Historia) => {
  const t = (h.resultado || h.acao).replace(/[.;]+$/, "");
  return t.length > 70 ? `${t.slice(0, 67).trim()}…` : t;
};

export function perguntasDa(h: Historia, experiencia: string): Pergunta[] {
  const out: Pergunta[] = [];
  const alvo = resumo(h);
  if (!temNumero(h)) out.push({ historia: h.id, experiencia, campo: "metrica", texto: TEXTO_PERGUNTA.metrica(alvo) });
  if (!h.contexto) out.push({ historia: h.id, experiencia, campo: "contexto", texto: TEXTO_PERGUNTA.contexto(alvo) });
  if (!h.resultado) out.push({ historia: h.id, experiencia, campo: "resultado", texto: TEXTO_PERGUNTA.resultado(alvo) });
  if (!h.tecnologias.length) out.push({ historia: h.id, experiencia, campo: "tecnologias", texto: TEXTO_PERGUNTA.tecnologias(alvo) });
  return out;
}

/** Open questions over the whole base: stories with gaps (newest first) and experiences without period/role. */
export function perguntasDaBase(p: PerfilEstruturado, limite = MAX_PERGUNTAS): Pergunta[] {
  const out: Pergunta[] = [];
  for (const e of p.experiencias) {
    const nome = nomeExp(e);
    if (e.empresa && !e.periodo) out.push({ experiencia: nome, campo: "periodo", texto: TEXTO_PERGUNTA.periodo(e.empresa) });
    if (e.empresa && !e.cargo) out.push({ experiencia: nome, campo: "cargo", texto: TEXTO_PERGUNTA.cargo(e.empresa) });
  }
  const historias = p.experiencias.flatMap((e) => e.conquistas.filter(ehHistoria).map((h) => ({ h, nome: nomeExp(e) })));
  // a missing number first (it weighs most in a resume), then the situation, the result and the tools
  const ordem: CampoPergunta[] = ["metrica", "contexto", "resultado", "tecnologias"];
  const todas = historias.flatMap(({ h, nome }) => perguntasDa(h, nome));
  todas.sort((a, b) => ordem.indexOf(a.campo) - ordem.indexOf(b.campo));
  // at most one question per story, so the list reaches several stories
  const vistas = new Set<string>();
  for (const q of todas) {
    if (q.historia && vistas.has(q.historia)) continue;
    if (q.historia) vistas.add(q.historia);
    out.push(q);
  }
  return out.slice(0, limite);
}

/** The line the site puts in the box when a question is clicked; the organizer reads it back. */
export const marcaResposta = (q: Pergunta) => `[#${q.historia ?? `exp:${q.experiencia}`} ${q.campo}] `;
// the target is a story id or "exp:<name>", and an experience name has spaces ("Alfa — Analista")
const RESPOSTA = /^\s*\[#(.+?)\s+(metrica|contexto|tecnologias|resultado|periodo|cargo)\]\s*/;

function aplicarResposta(p: PerfilEstruturado, alvo: string, campo: CampoPergunta, texto: string, termos: Termo[], rel: Relatorio): boolean {
  const valor = texto.trim().replace(/\s+/g, " ");
  if (!valor) return false;
  if (alvo.startsWith("exp:")) {
    const e = p.experiencias.find((x) => nomeExp(x) === alvo.slice(4));
    if (!e || (campo !== "periodo" && campo !== "cargo")) return false;
    e[campo] = valor;
    return true;
  }
  for (const e of p.experiencias)
    for (const h of e.conquistas.filter(ehHistoria)) {
      if (h.id !== alvo) continue;
      if (campo === "tecnologias") {
        const achadas = tecnologiasEm(valor, termos);
        const novas = achadas.length ? achadas : valor.split(/[,;]| e /).map((x) => x.trim()).filter(Boolean);
        h.tecnologias = [...new Set([...h.tecnologias, ...novas])];
        adicionarSkills(p, novas, termos, rel);
      } else if (campo === "metrica" || campo === "contexto" || campo === "resultado") {
        h[campo] = h[campo] ? `${h[campo]}; ${valor}` : primeiraMaiuscula(valor);
        adicionarSkills(p, tecnologiasEm(valor, termos), termos, rel);
      } else return false;
      h.novo = true;
      rel.completadas.push({ experiencia: nomeExp(e), historia: h, campo });
      return true;
    }
  return false;
}

// ------------------------------------------------------------------ entry point
/**
 * Organizes `bruto` into a copy of `perfil`. Returns the new profile and what happened, for the user to review.
 * Pure: the same input always gives the same profile (story ids aside).
 */
export type Destino = { experiencia?: number; nova?: { empresa: string; cargo: string; periodo?: string } };

/**
 * `destino`: what the text is about when it has no heading, as chosen next to the box (an experience of the
 * profile by index, or a new one). Without it, a sentence goes to the company it names, else the newest job.
 */
export function organizar(bruto: string, perfil: PerfilEstruturado, destino: Destino = {}): { perfil: PerfilEstruturado; relatorio: Relatorio } {
  const p: PerfilEstruturado = structuredClone(perfil);
  const rel: Relatorio = { historias: [], completadas: [], experienciasNovas: [], skillsNovas: [], repetidas: 0, naoEntendidas: [], perguntas: [] };
  const termos = termosDoPerfil(p);

  // answers to questions: "[#id campo] texto" up to the next answer mark
  const blocos = bruto.split(/\n(?=\s*\[#)/);
  const soltos: string[] = [];
  for (const b of blocos) {
    const m = RESPOSTA.exec(b);
    if (m && aplicarResposta(p, m[1], m[2] as CampoPergunta, b.slice(m[0].length), termos, rel)) continue;
    soltos.push(m ? b.slice(m[0].length) : b);
  }

  let atual: ExperienciaPerfil | undefined =
    destino.nova && (destino.nova.empresa.trim() || destino.nova.cargo.trim())
      ? acharOuCriar(p, { empresa: destino.nova.empresa.trim(), cargo: destino.nova.cargo.trim(), periodo: destino.nova.periodo?.trim() ?? "" }, rel)
      : destino.experiencia !== undefined
        ? p.experiencias[destino.experiencia]
        : undefined;
  const escolhida = atual;
  let contextoAntes = "";
  for (const linha of soltos.join("\n").split(/\n+/)) {
    const cab = cabecalho(linha, p.experiencias.map((e) => e.empresa));
    if (cab && atual && cab.periodo && !cab.cargo && !p.experiencias.some((e) => e !== atual && cab.empresa && chave(e.empresa) === chave(cab.empresa))) {
      // "mai/2026 – atual | Caruaru, PE" under a heading: the period (and the place) of that job
      if (!atual.periodo) atual.periodo = cab.periodo;
      if (!atual.local && cab.empresa && chave(cab.empresa) !== chave(atual.empresa)) atual.local = cab.empresa;
      continue;
    }
    if (cab) {
      atual = acharOuCriar(p, cab, rel);
      contextoAntes = "";
      continue;
    }
    for (const f of frases(linha)) {
      if (!pareceHistoria(f)) {
        // a problem sentence becomes the situation of the story that follows it
        if ((PROBLEMA.test(f) || PROBLEMA_A_MAO.test(f)) && f.length < 240) contextoAntes = f;
        else rel.naoEntendidas.push(f);
        continue;
      }
      const h = historiaDaFrase(f, termos, contextoAntes);
      contextoAntes = "";
      // a heading in the text wins; then a company the sentence names; then the one chosen next to the box
      const alvo =
        (atual !== escolhida ? atual : undefined) ?? experienciaCitada(p, f) ?? atual ?? p.experiencias[0] ?? acharOuCriar(p, { empresa: "", cargo: "", periodo: "" }, rel);
      // repeated anywhere in the base, not only in the target: pasting the same text again must add nothing
      const todas = p.experiencias.flatMap((e) => e.conquistas);
      const existentes = todas.filter(ehHistoria);
      const textos = todas.filter((c): c is string => !ehHistoria(c)).map((t) => historiaDaFrase(t, termos));
      if (repetida(h, [...existentes, ...textos])) {
        rel.repetidas++;
        continue;
      }
      alvo.conquistas.push(h);
      rel.historias.push({ experiencia: nomeExp(alvo), historia: h });
      adicionarSkills(p, h.tecnologias, termos, rel);
    }
  }
  if (contextoAntes) rel.naoEntendidas.push(contextoAntes);
  // empty placeholder lines the editor leaves behind do not count as achievements
  for (const e of p.experiencias) e.conquistas = e.conquistas.filter((c) => ehHistoria(c) || c.trim());
  rel.perguntas = perguntasDaBase(p);
  return { perfil: p, relatorio: rel };
}
