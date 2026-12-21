import {
  adicionarSkills,
  chave,
  historiaDaFrase,
  MES,
  nomeExp,
  pareceHistoria,
  perguntasDaBase,
  repetida,
  tecnologiasEm,
  termosDoPerfil,
  type Relatorio,
} from "./organizar";
import { ehHistoria, pareceCargo, type ExperienciaPerfil, type PerfilEstruturado } from "./perfil";
import type { TechDictionary } from "./technologies";

/**
 * A whole resume (pasted or read from a .docx / PDF) into the profile, by rules (no AI): the section headings say
 * what each part is (summary, experience, education, skills, languages, certifications, projects); the lines before
 * the first heading carry the name and the contacts. Nothing is overwritten: empty fields are filled, lists get
 * what they do not have yet, and the experience lines become stories (or plain lines) like in "Minha base".
 */

type Secao = "resumo" | "experiencia" | "formacao" | "competencias" | "idiomas" | "certificacoes" | "projetos" | "outros";

const SECOES: [Secao, RegExp][] = [
  ["resumo", /^(resumo( profissional)?|sobre( mim)?|perfil( profissional)?|summary|about( me)?|objetivo)$/],
  ["experiencia", /^(experiencias?( profissionais?| profissional)?|historico profissional|(work |professional )?experience)$/],
  ["formacao", /^(formacao( academica)?|educacao|escolaridade|education)$/],
  ["competencias", /^(competencias( de destaque| tecnicas)?|habilidades( tecnicas)?|conhecimentos( tecnicos)?|skills|tecnologias|stack|hard skills|soft skills)$/],
  ["idiomas", /^(idiomas|linguas|languages)$/],
  ["certificacoes", /^(certificacoes|certificados|cursos( complementares)?|certifications|licenses( & certifications)?)$/],
  ["projetos", /^(projetos( pessoais)?|projects|portfolio)$/],
  ["outros", /^(informacoes adicionais|outras informacoes|voluntariado|premios|publicacoes|atividades|interesses)$/],
];

const plano = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
const LIMPA_MARCADOR = /^\s*(?:[-•*·–—▪●◦]|\d{1,2}[.)])\s+/;

function secaoDa(linha: string): Secao | null {
  const l = plano(linha).replace(/[:#*_]+/g, "").trim();
  if (l.length > 40) return null;
  return SECOES.find(([, r]) => r.test(l))?.[0] ?? null;
}

/** A text is a document when it has two or more section headings ("Experiência", "Formação"…). */
export function ehDocumento(texto: string): boolean {
  return new Set(texto.split(/\r?\n/).map(secaoDa).filter(Boolean)).size >= 2;
}

// ------------------------------------------------------------------ dates and entry lines
const DATA = new RegExp(`(?:${MES}\\s*(?:de\\s+)?/?\\s*)?\\b(?:19|20)\\d{2}\\b|\\b(?:atual|presente|hoje|o momento|current|present|cursando|em andamento)\\b`, "i");
const SEP = /\s+[-–—|]\s+|\s*\|\s*|\s+·\s+/;

type Entrada = { nomes: string[]; periodo: string; local: string };

/** "Unimed Caruaru - Janeiro de 2024 - Presente - Caruaru, PE" -> names, period and place; null without a date. */
function entrada(linha: string): Entrada | null {
  const l = linha.replace(LIMPA_MARCADOR, "").trim();
  if (l.length > 160 || (/[.!?]$/.test(l) && !/\d{4}\.?$/.test(l))) return null;
  const partes = l.split(SEP).map((x) => x.trim()).filter(Boolean);
  // "(2019 – 2025)" glued to a name
  const expandidas = partes.flatMap((x) => {
    const m = /^(.*?)\s*\(([^)]*\d{4}[^)]*)\)\s*$/.exec(x);
    return m ? [m[1], m[2]] : [x];
  });
  const ehData = (x: string) => DATA.test(x) && x.replace(DATA, "").replace(/[\s/–—-]|\bde\b|\ba\b|\bate\b|\bto\b/gi, "").length <= 3;
  const i = expandidas.findIndex(ehData);
  if (i < 0) return null;
  let j = i;
  while (j + 1 < expandidas.length && ehData(expandidas[j + 1])) j++;
  const periodo = expandidas.slice(i, j + 1).join(" – ").replace(/\s*[–—-]\s*/g, " – ").replace(/( – )+/g, " – ");
  return { nomes: expandidas.slice(0, i), periodo, local: expandidas.slice(j + 1).join(", ") };
}

/** Lines like "Analista de dados" right before an entry line: a title, not a sentence. */
const pareceTitulo = (l: string) => l.length <= 90 && !/[.!?;:]$/.test(l) && l.split(/\s+/).length <= 12;

type Bloco = { titulo: string; entrada: Entrada; linhas: string[] };

/** Splits a section into entries: an optional title line, the line with the dates, then its description. */
function blocos(linhas: string[]): Bloco[] {
  const out: Bloco[] = [];
  for (let i = 0; i < linhas.length; i++) {
    const e = entrada(linhas[i]);
    if (e) {
      // the title above belongs to this entry when it is not a description line of the previous one
      const anterior = out.at(-1);
      let titulo = "";
      if (i > 0 && pareceTitulo(linhas[i - 1]) && !entrada(linhas[i - 1])) {
        titulo = linhas[i - 1];
        // the title line was just added as the last line of the previous block: it moves to this entry
        anterior!.linhas.pop();
        // the title was the only line before the first entry: no empty entry is left behind
        if (!anterior!.linhas.length && !anterior!.entrada.periodo && !anterior!.titulo) out.pop();
      }
      out.push({ titulo, entrada: e, linhas: [] });
    } else if (out.length) out.at(-1)!.linhas.push(linhas[i]);
    else out.push({ titulo: "", entrada: { nomes: [], periodo: "", local: "" }, linhas: [linhas[i]] });
  }
  return out;
}

// ------------------------------------------------------------------ the reader
export function lerDocumento(texto: string, perfil: PerfilEstruturado, dictionary: TechDictionary): { perfil: PerfilEstruturado; relatorio: Relatorio } {
  const p: PerfilEstruturado = structuredClone(perfil);
  const rel: Relatorio = { preenchidos: [], historias: [], completadas: [], experienciasNovas: [], skillsNovas: [], repetidas: 0, naoEntendidas: [], perguntas: [] };
  const termos = termosDoPerfil(p, dictionary);

  const partes = new Map<Secao | "topo", string[]>([["topo", []]]);
  let atual: Secao | "topo" = "topo";
  for (const bruta of texto.split(/\r?\n/)) {
    const linha = bruta.replace(/\s+/g, " ").trim();
    if (!linha) continue;
    const s = secaoDa(linha);
    if (s) {
      atual = s;
      if (!partes.has(s)) partes.set(s, []);
      continue;
    }
    partes.get(atual)!.push(linha);
  }

  contatos(p, partes.get("topo")!, texto, termos, rel);

  const resumo = (partes.get("resumo") ?? []).join(" ").trim();
  if (resumo) {
    if (!p.resumo.trim()) {
      p.resumo = resumo;
      rel.preenchidos!.push("Resumo");
    } else if (chave(p.resumo) !== chave(resumo)) rel.naoEntendidas.push(`Resumo do documento (o seu foi mantido): ${resumo}`);
  }

  for (const b of blocos(partes.get("experiencia") ?? [])) experiencia(p, b, termos, rel);
  formacao(p, partes.get("formacao") ?? [], rel);
  competencias(p, partes.get("competencias") ?? [], termos, rel);
  idiomas(p, partes.get("idiomas") ?? [], rel);
  listaSimples(p, partes.get("certificacoes") ?? [], rel);
  projetos(p, partes.get("projetos") ?? [], rel);
  const outros = (partes.get("outros") ?? []).join("\n");
  if (outros && !chave(p.preferencias_texto).includes(chave(outros))) {
    p.preferencias_texto = [p.preferencias_texto.trim(), outros].filter(Boolean).join("\n");
    rel.preenchidos!.push("Outras informações");
  }

  for (const e of p.experiencias) e.conquistas = e.conquistas.filter((c) => ehHistoria(c) || c.trim());
  rel.perguntas = perguntasDaBase(p);
  return { perfil: p, relatorio: rel };
}

function contatos(p: PerfilEstruturado, topo: string[], texto: string, termos: ReturnType<typeof termosDoPerfil>, rel: Relatorio) {
  const c = p.contatos;
  const feitos: string[] = [];
  const pega = (campo: keyof typeof c, valor: string | undefined, rotulo: string) => {
    if (valor && !c[campo].trim()) {
      c[campo] = valor.trim();
      feitos.push(rotulo);
    }
  };
  pega("email", /[\w.+-]+@[\w-]+\.[\w.-]+/.exec(texto)?.[0], "e-mail");
  pega("telefone", /(?:\+?55\s?)?\(?\d{2}\)?\s?9?\d{4}[-\s]?\d{4}/.exec(texto)?.[0], "telefone");
  pega("linkedin", /(?:https?:\/\/)?(?:www\.)?linkedin\.com\/in\/[\w%-]+\/?/i.exec(texto)?.[0], "LinkedIn");
  pega("github", /(?:https?:\/\/)?(?:www\.)?github\.com\/[\w-]+\/?/i.exec(texto)?.[0], "GitHub");
  const segmentos = topo.flatMap((l) => l.split(SEP).map((x) => x.trim()));
  pega("cidade", segmentos.find((s) => /^[A-ZÀ-Ú][\p{L} .'-]+(?:,\s*|\s*\/\s*|\s+-\s+)[A-Z]{2}$/u.test(s)), "cidade");
  // the name: the first top line that is not a contact line nor a title full of separators
  const nome = topo.find((l) => !/[@|•\d]/.test(l) && l.split(/\s+/).length <= 6 && !pareceCargo(l));
  pega("nome", nome, "nome");
  // the headline ("Data Analyst & Data Engineer | DataViz • BI…"): its technologies become skills
  for (const l of topo) {
    if (l === nome || /@|\d{4}-?\d{4}/.test(l)) continue;
    adicionarSkills(p, tecnologiasEm(l, termos), termos, rel);
    const titulo = l.split(/\s*[|•]\s*/)[0];
    if (titulo && !chave(p.preferencias_texto).includes(chave(titulo))) {
      p.preferencias_texto = [p.preferencias_texto.trim(), `Título: ${l}`].filter(Boolean).join("\n");
      feitos.push("título");
    }
  }
  if (feitos.length) rel.preenchidos!.push(`Contatos (${feitos.join(", ")})`);
}

function experiencia(p: PerfilEstruturado, b: Bloco, termos: ReturnType<typeof termosDoPerfil>, rel: Relatorio) {
  const [a = "", b2 = ""] = b.entrada.nomes;
  let empresa = "";
  let cargo = "";
  if (b.titulo && a) [cargo, empresa] = pareceCargo(a) && !pareceCargo(b.titulo) ? [a, b.titulo] : [b.titulo, a];
  else if (a && b2) [cargo, empresa] = pareceCargo(a) && !pareceCargo(b2) ? [a, b2] : [b2, a];
  else if (a) [cargo, empresa] = pareceCargo(a) ? [a, ""] : ["", a];
  else if (b.titulo) cargo = b.titulo;
  let alvo: ExperienciaPerfil | undefined =
    p.experiencias.find((e) => empresa && e.empresa && chave(e.empresa) === chave(empresa)) ??
    (empresa || cargo || b.entrada.periodo ? undefined : p.experiencias[0]);
  if (!alvo) {
    alvo = { empresa, cargo, periodo: b.entrada.periodo, local: b.entrada.local, conquistas: [] };
    p.experiencias.push(alvo);
    rel.experienciasNovas.push(nomeExp(alvo));
  } else {
    if (!alvo.cargo && cargo) alvo.cargo = cargo;
    if (!alvo.periodo && b.entrada.periodo) alvo.periodo = b.entrada.periodo;
    if (!alvo.local && b.entrada.local) alvo.local = b.entrada.local;
  }
  // a document line is the person's own wording: a story when it reads like one, else kept as a plain line
  const todas = () => p.experiencias.flatMap((e) => e.conquistas);
  for (const bruta of b.linhas) {
    // lines arrive trimmed and non-empty, and a bullet needs a space after it: never empty after cleaning
    const linha = bruta.replace(LIMPA_MARCADOR, "").trim();
    if (pareceHistoria(linha)) {
      const h = historiaDaFrase(linha, termos);
      const existentes = todas().filter(ehHistoria);
      const textos = todas().filter((c): c is string => !ehHistoria(c)).map((t) => historiaDaFrase(t, termos));
      if (repetida(h, [...existentes, ...textos])) {
        rel.repetidas++;
        continue;
      }
      alvo.conquistas.push(h);
      rel.historias.push({ experiencia: nomeExp(alvo), historia: h });
      adicionarSkills(p, h.tecnologias, termos, rel);
    } else if (!todas().some((c) => !ehHistoria(c) && chave(c) === chave(linha))) {
      alvo.conquistas.push(linha);
      adicionarSkills(p, tecnologiasEm(linha, termos), termos, rel);
    } else rel.repetidas++;
  }
}

function formacao(p: PerfilEstruturado, linhas: string[], rel: Relatorio) {
  let n = 0;
  const ano = new Date().getFullYear();
  for (const b of blocos(linhas)) {
    const curso = b.titulo || b.entrada.nomes[1] || "";
    const instituicao = b.titulo ? b.entrada.nomes[0] ?? "" : b.entrada.nomes[0] ?? "";
    if (!curso && !instituicao) {
      // a section without dates: each line is a course
      for (const l of b.linhas) n += addFormacao(p, l, "", "", "");
      continue;
    }
    const fim = Math.max(0, ...(b.entrada.periodo.match(/\b(?:19|20)\d{2}\b/g) ?? []).map(Number));
    const status = /cursando|andamento|atual|presente/i.test(b.entrada.periodo) || fim > ano ? "Em andamento" : fim ? "Concluído" : "";
    n += addFormacao(p, curso || instituicao, curso ? instituicao : "", b.entrada.periodo, status);
    for (const l of b.linhas) n += addFormacao(p, l, "", "", "");
  }
  if (n) rel.preenchidos!.push(n === 1 ? "1 formação" : `${n} formações`);
}
function addFormacao(p: PerfilEstruturado, curso: string, instituicao: string, periodo: string, status: string): number {
  const c = curso.replace(LIMPA_MARCADOR, "").trim();
  if (!c || p.formacao.some((f) => chave(f.curso) === chave(c))) return 0;
  p.formacao.push({ curso: c, instituicao, periodo, status });
  return 1;
}

function competencias(p: PerfilEstruturado, linhas: string[], termos: ReturnType<typeof termosDoPerfil>, rel: Relatorio) {
  const itens = linhas.flatMap((l) => l.replace(LIMPA_MARCADOR, "").split(/\s*[,;•|]\s*/)).map((x) => x.trim()).filter(Boolean);
  const soltos: string[] = [];
  for (const item of itens) {
    const conhecidas = tecnologiasEm(item, termos);
    if (conhecidas.length) adicionarSkills(p, conhecidas, termos, rel);
    else soltos.push(item.replace(/:$/, ""));
  }
  // what the dictionary does not know ("SQL Avançado", "Liderança") still goes in, in its own group
  const tem = new Set(p.skills.flatMap((g) => g.itens.split(/[,;|]/).map(chave)));
  const novos = soltos.filter((x) => !tem.has(chave(x)));
  if (novos.length) {
    let g = p.skills.find((x) => chave(x.categoria) === chave("Competências"));
    if (!g) p.skills.push((g = { categoria: "Competências", itens: "" }));
    g.itens = [g.itens.trim(), ...novos].filter(Boolean).join(", ");
    rel.skillsNovas.push(...novos);
  }
}

function idiomas(p: PerfilEstruturado, linhas: string[], rel: Relatorio) {
  let n = 0;
  for (const bruta of linhas.flatMap((l) => l.split(/\s*[,;•|]\s*/))) {
    const l = bruta.replace(LIMPA_MARCADOR, "").trim();
    const m = /^([\p{L} ]+?)\s*(?:\(([^)]+)\)|[-–:]\s*(.+))?$/u.exec(l);
    if (!m) continue;
    const idioma = m[1].trim();
    const nivel = (m[2] ?? m[3] ?? "").trim();
    if (!idioma || p.idiomas.some((x) => chave(x.idioma) === chave(idioma))) continue;
    p.idiomas.push({ idioma, nivel });
    n++;
  }
  if (n) rel.preenchidos!.push(n === 1 ? "1 idioma" : `${n} idiomas`);
}

function listaSimples(p: PerfilEstruturado, linhas: string[], rel: Relatorio) {
  let n = 0;
  for (const bruta of linhas) {
    const l = bruta.replace(LIMPA_MARCADOR, "").trim();
    if (!l || p.certificacoes.some((c) => chave(c) === chave(l))) continue;
    p.certificacoes.push(l);
    n++;
  }
  if (n) rel.preenchidos!.push(n === 1 ? "1 certificação" : `${n} certificações`);
}

function projetos(p: PerfilEstruturado, linhas: string[], rel: Relatorio) {
  let n = 0;
  for (const bruta of linhas) {
    const l = bruta.replace(LIMPA_MARCADOR, "").trim();
    const link = /https?:\/\/\S+|(?:github|gitlab)\.com\/\S+/i.exec(l)?.[0] ?? "";
    const semLink = l.replace(link, "").trim().replace(/[-–:|]\s*$/, "").trim();
    const [nome, ...resto] = semLink.split(/\s*[:–—]\s+|\s+-\s+/);
    if (!nome || p.projetos.some((x) => chave(x.nome) === chave(nome))) continue;
    p.projetos.push({ nome, descricao: resto.join(" - "), link });
    n++;
  }
  if (n) rel.preenchidos!.push(n === 1 ? "1 projeto" : `${n} projetos`);
}
