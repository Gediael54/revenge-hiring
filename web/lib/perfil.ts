/**
 * "Meu Perfil" em seções (o que o formulário edita) e a conversão para o texto que o robô lê.
 *
 * O robô (src/vagas/enriquecer.py) coloca a coluna perfis.perfil, texto, no prompt do Claude. O site guarda as
 * seções em perfis.perfil_estruturado (jsonb) e gera o texto com paraTexto. Perfis antigos só têm o texto:
 * deTexto lê os formatos com "|" (o nosso e o da planilha importada) e o que não reconhece vai para
 * "Outras informações", para nada se perder.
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

export function vazio(): PerfilEstruturado {
  return {
    contatos: { nome: "", email: "", telefone: "", cidade: "", linkedin: "", github: "", portfolio: "" },
    resumo: "",
    skills: [],
    experiencias: [],
    formacao: [],
    certificacoes: [],
    idiomas: [],
    projetos: [],
    preferencias_texto: "",
  };
}

export const novaExperiencia = (): ExperienciaPerfil => ({ empresa: "", cargo: "", periodo: "", local: "", conquistas: [""] });
export const novaFormacao = (): FormacaoPerfil => ({ curso: "", instituicao: "", periodo: "", status: "" });
export const novoIdioma = (): IdiomaPerfil => ({ idioma: "", nivel: "" });
export const novoProjeto = (): ProjetoPerfil => ({ nome: "", descricao: "", link: "" });
export const novoGrupoSkills = (): GrupoSkills => ({ categoria: "", itens: "" });

// ------------------------------------------------------------------ normalização (JSON vindo do formulário)
const txt = (v: unknown): string => (typeof v === "string" ? v : typeof v === "number" ? String(v) : "");
const obj = (v: unknown): Record<string, unknown> => (v && typeof v === "object" && !Array.isArray(v) ? (v as Record<string, unknown>) : {});
const arr = (v: unknown): unknown[] => (Array.isArray(v) ? v : []);

export const ehHistoria = (c: Conquista): c is Historia => typeof c === "object";

let contador = 0;
export const novoId = () => `h${Date.now().toString(36)}${(contador++).toString(36)}${Math.random().toString(36).slice(2, 6)}`;

export function historia(entrada: unknown): Historia {
  const o = obj(entrada);
  return {
    id: txt(o.id) || novoId(),
    contexto: txt(o.contexto),
    acao: txt(o.acao),
    resultado: txt(o.resultado),
    metrica: txt(o.metrica),
    tecnologias: arr(o.tecnologias).map(txt).filter(Boolean),
    ...(o.novo === true ? { novo: true } : {}),
  };
}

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

/** Text of an achievement for the robot's prompt: the XYZ line plus the situation, when there is one. */
export function textoConquista(c: Conquista): string {
  if (!ehHistoria(c)) return c;
  const ctx = semPonto(c.contexto);
  return [linhaXYZ(c), ctx ? `Contexto: ${ctx}.` : ""].filter(Boolean).join(" ");
}

/** Garante o formato completo, com strings em todos os campos (aceita qualquer JSON). */
export function normalizar(entrada: unknown): PerfilEstruturado {
  const e = obj(entrada);
  const c = obj(e.contatos);
  return {
    contatos: {
      nome: txt(c.nome), email: txt(c.email), telefone: txt(c.telefone), cidade: txt(c.cidade),
      linkedin: txt(c.linkedin), github: txt(c.github), portfolio: txt(c.portfolio),
    },
    resumo: txt(e.resumo),
    skills: arr(e.skills).map((s) => ({ categoria: txt(obj(s).categoria), itens: txt(obj(s).itens) })),
    experiencias: arr(e.experiencias).map((x) => {
      const o = obj(x);
      return {
        empresa: txt(o.empresa), cargo: txt(o.cargo), periodo: txt(o.periodo), local: txt(o.local),
        conquistas: arr(o.conquistas).map((c) => (c && typeof c === "object" ? historia(c) : txt(c))),
      };
    }),
    formacao: arr(e.formacao).map((x) => {
      const o = obj(x);
      return { curso: txt(o.curso), instituicao: txt(o.instituicao), periodo: txt(o.periodo), status: txt(o.status) };
    }),
    certificacoes: arr(e.certificacoes).map(txt),
    idiomas: arr(e.idiomas).map((x) => ({ idioma: txt(obj(x).idioma), nivel: txt(obj(x).nivel) })),
    projetos: arr(e.projetos).map((x) => {
      const o = obj(x);
      return { nome: txt(o.nome), descricao: txt(o.descricao), link: txt(o.link) };
    }),
    preferencias_texto: txt(e.preferencias_texto),
  };
}

// ------------------------------------------------------------------ texto que o robô lê
const PLACEHOLDER = /\[[^\]]*PREENCHER[^\]]*\]/gi;

/** Valor numa linha só: sem placeholder, sem "|" (separador) e sem quebras. */
function limpo(v: string): string {
  return v.replace(PLACEHOLDER, "").replace(/\s*\|\s*/g, " / ").replace(/\s+/g, " ").trim();
}

function linha(secao: string, ...campos: string[]): string | null {
  const cheios = campos.map(limpo).filter(Boolean);
  return cheios.length ? [secao, ...cheios].join(" | ") : null;
}

const rotulado = (rotulo: string, v: string) => (limpo(v) ? `${rotulo}: ${limpo(v)}` : "");

const ROTULOS_CONTATO: [keyof Contatos, string][] = [
  ["nome", "Nome"], ["email", "E-mail"], ["telefone", "Telefone"], ["cidade", "Cidade"],
  ["linkedin", "LinkedIn"], ["github", "GitHub"], ["portfolio", "Portfólio"],
];

/** Gera o texto do perfil: um fato por linha, campos vazios omitidos, conquistas em linhas recuadas. */
export function paraTexto(p: PerfilEstruturado): string {
  const l: (string | null)[] = [];
  for (const [chave, rotulo] of ROTULOS_CONTATO) if (limpo(p.contatos[chave])) l.push(linha("Contatos", rotulo, p.contatos[chave]));
  for (const par of p.resumo.split(/\n+/)) l.push(linha("Resumo", par));
  for (const s of p.skills) l.push(linha("Skills", s.categoria, s.itens));
  for (const e of p.experiencias) {
    const conquistas = e.conquistas.map(textoConquista).map(limpo).filter(Boolean);
    const cab = linha("Experiência", rotulado("Empresa", e.empresa), rotulado("Cargo", e.cargo), rotulado("Período", e.periodo), rotulado("Local", e.local));
    if (!cab && !conquistas.length) continue;
    l.push(cab ?? "Experiência");
    for (const c of conquistas) l.push(`  - ${c}`);
  }
  for (const f of p.formacao)
    l.push(linha("Formação", rotulado("Curso", f.curso), rotulado("Instituição", f.instituicao), rotulado("Período", f.periodo), rotulado("Situação", f.status)));
  for (const c of p.certificacoes) l.push(linha("Certificações", c));
  for (const i of p.idiomas) l.push(limpo(i.idioma) ? linha("Idiomas", i.idioma, rotulado("Nível", i.nivel)) : linha("Idiomas", rotulado("Nível", i.nivel)));
  for (const pr of p.projetos) l.push(linha("Projetos", rotulado("Nome", pr.nome), rotulado("Descrição", pr.descricao), rotulado("Link", pr.link)));
  for (const o of p.preferencias_texto.split("\n")) {
    const t = o.replace(PLACEHOLDER, "").trim();
    if (!t) continue;
    // linhas antigas não reconhecidas ("Preferências | Remoto | …") voltam como estavam
    l.push(t.includes("|") && !t.startsWith("-") ? t : `${ROTULO_OUTRAS} | ${t.replace(/\s+/g, " ")}`);
  }
  return l.filter((x): x is string => Boolean(x)).join("\n");
}

const ROTULO_OUTRAS = "Outras informações";

// ------------------------------------------------------------------ leitura do texto antigo
type Secao = "contatos" | "resumo" | "skills" | "experiencias" | "formacao" | "certificacoes" | "idiomas" | "projetos" | "outras";

const semAcento = (s: string) => s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().trim();

function secaoDe(campo: string): Secao | null {
  const s = semAcento(campo);
  if (/^outras informacoes/.test(s)) return "outras";
  if (/^contato/.test(s)) return "contatos";
  if (/^(resumo|objetivo|sobre mim|perfil profissional)/.test(s)) return "resumo";
  if (/^(skills?|habilidade|competencia|tecnologia|conhecimento|hard skill|soft skill)/.test(s)) return "skills";
  if (/^(experiencia|trajetoria|historico profissional)/.test(s)) return "experiencias";
  if (/^(certifica|cursos? complementar)/.test(s)) return "certificacoes";
  if (/^(idioma|lingua)/.test(s)) return "idiomas";
  if (/^(formacao|educacao|escolaridade)/.test(s)) return "formacao";
  if (/^projeto/.test(s)) return "projetos";
  return null;
}

/** Grupos da planilha que só agrupam: a seção de verdade vem no campo seguinte. */
const GRUPO = /^(extras|informacoes adicionais|adicionais|outros)$/;

function contatoDe(rotulo: string, valor: string): keyof Contatos | null {
  const s = semAcento(rotulo);
  if (/linkedin/.test(s)) return "linkedin";
  const gh = /github/.test(s);
  const port = /portfolio|site/.test(s);
  if (gh && port) return /github\.com/i.test(valor) ? "github" : "portfolio";
  if (gh) return "github";
  if (port) return "portfolio";
  if (/mail/.test(s)) return "email";
  if (/telefone|whatsapp|celular|fone/.test(s)) return "telefone";
  if (/cidade|estado|localiza|endereco|onde mora/.test(s)) return "cidade";
  if (/^nome/.test(s)) return "nome";
  return null;
}

export const PERIODO = /(\d{4}|\batual\b|\bpresente\b|\bhoje\b|\bcurrent\b|\bpresent\b)/i;
const CARGO =
  /\b(analista|desenvolvedor|developer|engenheir|engineer|cientista|scientist|arquitet|architect|estagiari|intern|trainee|coordenador|gerente|manager|diretor|lider|lead|head|especialista|specialist|consultor|consultant|programador|tecnico|assistente|auxiliar|analyst|designer|pleno|senior|junior|socio|fundador|founder|cto|ceo|dev\b|devops|sre\b|dba\b|qa\b|tester|product owner|scrum master|tech lead)/;
export const pareceCargo = (s: string) => CARGO.test(semAcento(s));
const ROTULO = /^(empresa|cargo|per[ií]odo|local|curso|institui[cç][aã]o|situa[cç][aã]o|status|nome|descri[cç][aã]o|link|n[ií]vel)\s*:\s*/i;
const MARCADOR = /^\s*[-•*–]\s+/;

/** Divide em ";" fora de parênteses. */
function porPontoEVirgula(s: string): string[] {
  const partes: string[] = [];
  let nivel = 0;
  let atual = "";
  for (const ch of s) {
    if (ch === "(") nivel++;
    if (ch === ")") nivel = Math.max(0, nivel - 1);
    if (ch === ";" && nivel === 0) {
      partes.push(atual);
      atual = "";
    } else atual += ch;
  }
  partes.push(atual);
  return partes.map((x) => x.trim()).filter(Boolean);
}

/** Campos "Rótulo: valor" viram um mapa; os sem rótulo ficam em `soltos`. */
function rotulos(campos: string[]): { mapa: Record<string, string>; soltos: string[]; algum: boolean } {
  const mapa: Record<string, string> = {};
  const soltos: string[] = [];
  for (const c of campos) {
    const m = c.match(ROTULO);
    if (m) mapa[semAcento(m[1])] = c.slice(m[0].length).trim();
    else soltos.push(c);
  }
  return { mapa, soltos, algum: Object.keys(mapa).length > 0 };
}

const IDIOMAS_CONHECIDOS = /^(portugues|ingles|espanhol|frances|alemao|italiano|mandarim|chines|japones|coreano|russo|arabe|libras|english|spanish|portuguese|french|german)$/;

function idiomaDe(s: string): IdiomaPerfil {
  const p = s.match(/^(.+?)\s*\((.+)\)$/) ?? s.match(/^(.+?)\s*[:–-]\s*(.+)$/);
  if (p) return { idioma: p[1].trim(), nivel: p[2].trim() };
  const [primeira, ...resto] = s.split(/\s+/);
  if (resto.length && IDIOMAS_CONHECIDOS.test(semAcento(primeira))) return { idioma: primeira, nivel: resto.join(" ") };
  return { idioma: s, nivel: "" };
}

const STATUS_FORMACAO = /(andamento|conclu|previs|prev\.|cursando|trancad|incomplet|complet)/i;

function formacaoDeTexto(s: string): FormacaoPerfil {
  const f = novaFormacao();
  let resto = s;
  const par = resto.match(/\s*\(([^()]+)\)\s*$/);
  if (par && STATUS_FORMACAO.test(par[1])) {
    f.status = par[1].trim();
    resto = resto.slice(0, par.index).trim();
  }
  const [curso, ...inst] = resto.split(/\s+[–—-]\s+/);
  f.curso = curso.trim();
  f.instituicao = inst.join(" - ").trim();
  return f;
}

const URL_RE = /https?:\/\/\S+/;

function projetoDeTexto(s: string): ProjetoPerfil {
  const p = novoProjeto();
  let resto = s;
  const url = resto.match(URL_RE);
  if (url) {
    p.link = url[0].replace(/[).,;]+$/, "");
    resto = resto.replace(p.link, "").replace(/\s{2,}/g, " ").replace(/\(\s*\)/g, "").trim();
  }
  const m = resto.match(/^([^:]{2,80}?):\s+(.+)$/);
  if (m) {
    p.nome = m[1].trim();
    p.descricao = m[2].trim();
  } else p.descricao = resto;
  return p;
}

/** Lê o texto antigo do perfil em seções. O que não reconhece vai para "Outras informações". */
export function deTexto(texto: string): PerfilEstruturado {
  const p = vazio();
  const outras: string[] = [];
  let ultima: Secao | null = null;
  const emLinhas = new Set<ExperienciaPerfil>(); // experiências com tópicos em linhas separadas

  const addOutras = (s: string) => {
    outras.push(s);
    ultima = "outras";
  };
  const addContato = (rotulo: string, valor: string, original: string) => {
    const chave = contatoDe(rotulo, valor);
    if (!valor) return;
    if (chave && !p.contatos[chave]) p.contatos[chave] = valor;
    else addOutras(original);
  };

  for (const bruta of texto.replace(/\r/g, "").split("\n")) {
    const original = bruta.trim();
    const semPh = original.replace(PLACEHOLDER, "").replace(/[ \t]{2,}/g, " ").trim();
    if (!semPh) continue;

    // linha de continuação: tópico ("- …") ou texto solto sem "|"
    if (MARCADOR.test(original) || !semPh.includes("|")) {
      // semPh is trimmed and non-empty, and a bullet needs a space after it: never empty after removing it
      const corpo = semPh.replace(MARCADOR, "").trim();
      const ultimaExp = p.experiencias.at(-1);
      if (ultima === "experiencias" && ultimaExp) {
        ultimaExp.conquistas.push(corpo);
        emLinhas.add(ultimaExp);
      }
      else if (ultima === "projetos") p.projetos.push(projetoDeTexto(corpo));
      else if (ultima === "resumo") p.resumo += `\n${corpo}`;
      else if (ultima === "certificacoes") p.certificacoes.push(...porPontoEVirgula(corpo));
      else outras.push(semPh.replace(new RegExp(`^${ROTULO_OUTRAS}\\s*:?\\s*`, "i"), ""));
      continue;
    }

    const campos = semPh.split("|").map((c) => c.trim());
    let secao = secaoDe(campos[0]);
    let valores = campos.slice(1);

    if (!secao && GRUPO.test(semAcento(campos[0])) && valores.length >= 2 && secaoDe(valores[0])) {
      secao = secaoDe(valores[0]);
      valores = valores.slice(1);
    } else if (secao && secao !== "skills" && secao !== "contatos" && valores.length >= 2) {
      // cabeçalho da planilha no 2º campo: "Experiência 1 (Empresa, Cargo, …)", "Idiomas", "Certificações e Cursos…"
      const sub = secaoDe(valores[0]);
      if (sub) {
        secao = sub;
        valores = valores.slice(1);
      }
    }

    if (!secao) {
      // "Nome | Fulano", "E-mail | x@y" fora de "Contatos"
      if (valores.length && contatoDe(campos[0], valores.join(" | "))) {
        addContato(campos[0], valores.filter(Boolean).join(" | "), original);
        ultima = "contatos";
      } else addOutras(semPh);
      continue;
    }

    const cheios = valores.filter(Boolean);
    switch (secao) {
      case "outras":
        if (cheios.length) outras.push(cheios.join(" | "));
        break;
      case "contatos":
        if (valores.length >= 2) addContato(valores[0], valores.slice(1).filter(Boolean).join(" | "), original);
        else if (cheios.length) addOutras(semPh);
        break;
      case "resumo": {
        const r = cheios.join(" | ");
        if (r) p.resumo = p.resumo ? `${p.resumo}\n${r}` : r;
        break;
      }
      case "skills":
        if (cheios.length === 1) p.skills.push({ categoria: "", itens: cheios[0] });
        else if (cheios.length > 1)
          p.skills.push({ categoria: cheios[0].replace(/\s*\([^)]*etc\.?\)\s*$/i, "").trim(), itens: cheios.slice(1).join(" | ") });
        break;
      case "experiencias":
        lerExperiencia(p, valores, emLinhas);
        break;
      case "formacao": {
        const r = rotulos(cheios);
        if (r.algum) {
          p.formacao.push({
            curso: r.mapa.curso ?? r.soltos.join(" | "), instituicao: r.mapa.instituicao ?? "",
            periodo: r.mapa.periodo ?? "", status: r.mapa.situacao ?? r.mapa.status ?? "",
          });
        } else if (cheios.length === 1) {
          p.formacao.push(...porPontoEVirgula(cheios[0]).map(formacaoDeTexto));
        } else if (cheios.length > 1) {
          const f = formacaoDeTexto(valores[0]);
          f.instituicao = valores[1];
          f.periodo = valores[2] ?? "";
          if (valores[3]) f.status = f.status ? `${f.status}; ${valores.slice(3).join(" | ")}` : valores.slice(3).filter(Boolean).join(" | ");
          p.formacao.push(f);
        }
        break;
      }
      case "certificacoes":
        for (const c of cheios) p.certificacoes.push(...porPontoEVirgula(c));
        break;
      case "idiomas": {
        const r = rotulos(cheios);
        if (r.algum) p.idiomas.push({ idioma: r.soltos.join(" | "), nivel: r.mapa.nivel ?? "" });
        else
          for (const c of cheios)
            for (const i of c.split(/\s*[;,]\s*|\s+e\s+/).filter(Boolean)) p.idiomas.push(idiomaDe(i));
        break;
      }
      case "projetos": {
        const r = rotulos(cheios);
        if (r.algum) {
          p.projetos.push({ nome: r.mapa.nome ?? "", descricao: r.mapa.descricao ?? r.soltos.join(" | "), link: r.mapa.link ?? "" });
        } else if (cheios.length === 1) p.projetos.push(projetoDeTexto(cheios[0]));
        else if (cheios.length > 1) {
          const link = cheios.find((c) => URL_RE.test(c) && !/\s/.test(c)) ?? "";
          const outrosCampos = cheios.filter((c) => c !== link);
          p.projetos.push({ nome: outrosCampos[0] ?? "", descricao: outrosCampos.slice(1).join(" | "), link });
        }
        break;
      }
    }
    if (secao !== "outras" || cheios.length) ultima = secao;
  }

  // "a; b; c" numa linha só (planilha) vira um tópico por frase; quem já escreveu um tópico por linha fica como está
  for (const e of p.experiencias) if (!emLinhas.has(e)) e.conquistas = e.conquistas.flatMap((c): Conquista[] => porPontoEVirgula(c as string)); // text only: deTexto builds no stories
  p.preferencias_texto = outras.join("\n");
  return p;
}

function lerExperiencia(p: PerfilEstruturado, valores: string[], emLinhas: Set<ExperienciaPerfil>) {
  const r = rotulos(valores.filter(Boolean));
  if (r.algum && !r.mapa.empresa && !r.mapa.cargo && r.soltos.length) {
    // "Experiência | Beta | Dev | 2020 | Local: Recife": posicional com alguns rótulos
    lerExperiencia(p, r.soltos, emLinhas);
    const e = p.experiencias.at(-1)!;
    e.local = r.mapa.local ?? e.local;
    e.periodo = r.mapa.periodo ?? e.periodo;
    return;
  }
  if (r.algum) {
    p.experiencias.push({
      empresa: r.mapa.empresa ?? "", cargo: r.mapa.cargo ?? "", periodo: r.mapa.periodo ?? "", local: r.mapa.local ?? "",
      conquistas: r.soltos,
    });
    return;
  }
  // posicional: [empresa|cargo, cargo|empresa, período, conquistas…]
  const [a = "", b = "", terceiro = "", ...resto] = valores;
  // sem período reconhecível, o 3º campo já é tópico
  const ehPeriodo = PERIODO.test(terceiro) && terceiro.length <= 40;
  const periodo = ehPeriodo ? terceiro : "";
  const conquistas = (ehPeriodo ? resto : [terceiro, ...resto]).filter(Boolean);
  const anterior = p.experiencias.at(-1);
  // "Experiência | Unimed | | | outro tópico": continua a experiência anterior
  if (anterior && !b && !periodo && conquistas.length && (!a || a === anterior.empresa || a === anterior.cargo)) {
    anterior.conquistas.push(...conquistas);
    emLinhas.add(anterior);
    return;
  }
  const [empresa, cargo] = pareceCargo(a) && !pareceCargo(b) ? [b, a] : [a, b];
  p.experiencias.push({ empresa, cargo, periodo, local: "", conquistas });
}
