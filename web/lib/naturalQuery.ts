/**
 * Turns a free-text request into the search syntax, without AI:
 *   "vagas remotas de python sem estágio no itaú"  →  python -estágio empresa:itaú local:remoto
 * Text that already uses the syntax (OR, -word, "phrase", field:value, parentheses) is kept as is.
 */

const STOPWORDS = new Set(
  (
    "vaga vagas emprego empregos trabalho oportunidade oportunidades quero procuro procurando busco buscar buscando " +
    "preciso de da do das dos para pra com que a o as os um uma uns umas e em no na nos nas por como algo coisa tipo " +
    "me mim eu minha meu tem ter ser area área cargo cargos"
  ).split(" "),
);

const NEGATIONS = new Set(["sem", "exceto", "menos", "nao", "não", "tirando", "fora"]);

const MODES: Record<string, string> = {
  remoto: "remoto", remota: "remoto", remotos: "remoto", remotas: "remoto", "home-office": "remoto", homeoffice: "remoto",
  hibrido: "híbrido", híbrido: "híbrido", hibrida: "híbrido", híbrida: "híbrido",
  presencial: "presencial", presenciais: "presencial",
};

const LEVELS: Record<string, string> = {
  junior: "júnior", júnior: "júnior", jr: "júnior",
  pleno: "pleno", pl: "pleno",
  senior: "sênior", sênior: "sênior", sr: "sênior",
  especialista: "especialista", staff: "staff", lead: "lead",
};

const CONTRACTS: Record<string, string> = { clt: "clt", pj: "pj", cooperado: "cooperado" };

const CITIES = [
  "são paulo", "sao paulo", "rio de janeiro", "recife", "caruaru", "belo horizonte", "curitiba", "porto alegre",
  "florianópolis", "florianopolis", "campinas", "brasília", "brasilia", "salvador", "fortaleza", "joão pessoa",
  "joao pessoa", "campina grande", "goiânia", "goiania", "manaus", "belém", "belem", "natal", "maceió", "maceio",
  "pernambuco", "paraíba", "paraiba",
];

/** True when the text already uses the search syntax: then it is passed through untouched. */
export function usesSyntax(text: string): boolean {
  return /(\bOR\b|(^|\s)-\S|"|[a-zA-ZÀ-ú]+:\S|[()])/.test(text);
}

function quoteIfNeeded(value: string): string {
  return /\s/.test(value) ? `"${value}"` : value;
}

export function buildQuery(text: string): string {
  const raw = text.trim();
  if (!raw || usesSyntax(raw)) return raw;

  let rest = ` ${raw.toLowerCase()} `;
  const fields: string[] = [];

  // cities, before splitting words ("são paulo" is two words)
  for (const city of CITIES) {
    if (rest.includes(` ${city} `)) {
      fields.push(`local:${quoteIfNeeded(city)}`);
      rest = rest.replace(` ${city} `, " ");
    }
  }
  // "na empresa X" / "empresa X"
  rest = rest.replace(/\s(?:na |da |pela )?empresa\s+(\S+)/g, (_, name) => {
    fields.push(`empresa:${name}`);
    return " ";
  });

  const words = rest.split(/\s+/).filter(Boolean);
  const terms: string[] = [];
  for (let i = 0; i < words.length; i++) {
    const w = words[i];
    if (MODES[w]) {
      fields.push(`local:${MODES[w]}`);
      continue;
    }
    if (LEVELS[w]) {
      fields.push(`senioridade:${LEVELS[w]}`);
      continue;
    }
    if (CONTRACTS[w]) {
      fields.push(`contrato:${CONTRACTS[w]}`);
      continue;
    }
    if (NEGATIONS.has(w)) {
      // "sem estágio", "sem ser presencial": skip filler words up to the next real word
      let j = i + 1;
      while (j < words.length && STOPWORDS.has(words[j])) j++;
      if (j < words.length) {
        const target = words[j];
        terms.push(MODES[target] ? `-local:${MODES[target]}` : `-${target}`);
        i = j;
      }
      continue;
    }
    if (w === "ou") {
      if (terms.length && i + 1 < words.length) terms.push("OR");
      continue;
    }
    // "no itaú", "na stone": a name right after no/na/do/da that is not a known word becomes the company
    if ((w === "no" || w === "na") && i + 1 < words.length && !STOPWORDS.has(words[i + 1]) && !MODES[words[i + 1]]) {
      fields.push(`empresa:${words[i + 1]}`);
      i++;
      continue;
    }
    if (STOPWORDS.has(w)) continue;
    terms.push(w);
  }
  // an OR left at the end (e.g. "python ou") is dropped
  while (terms.length && terms[terms.length - 1] === "OR") terms.pop();
  return [...terms, ...fields.filter((f, k) => fields.indexOf(f) === k)].join(" ");
}
