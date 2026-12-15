/**
 * Busca léxica com operadores, no estilo de uma consulta:
 *   python airflow                 → as duas palavras (AND implícito)
 *   python OR go   |  python OU go → qualquer uma
 *   -estágio   |  NOT estágio      → sem a palavra
 *   "engenheiro de dados"          → frase exata
 *   (python OR go) AND remoto      → parênteses
 *   empresa:itaú  titulo:sênior    → só naquele campo
 * Sem diferenciar acento nem maiúsculas; cada termo casa como trecho do texto.
 */

export const CAMPOS = {
  titulo: ["titulo"],
  empresa: ["empresa"],
  local: ["localizacao", "tipo"],
  fonte: ["origem"],
  requisitos: ["requisitos"],
  frente: ["frente"],
  contrato: ["contrato"],
  salario: ["salario"],
  senioridade: ["senioridade"],
} as const;

type Campo = keyof typeof CAMPOS;

export type No =
  | { tipo: "termo"; valor: string; campo?: Campo }
  | { tipo: "e"; itens: No[] }
  | { tipo: "ou"; itens: No[] }
  | { tipo: "nao"; item: No };

export function normalizar(texto: string): string {
  return texto.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();
}

type Token = { t: "(" | ")" | "ou" | "e" | "nao" } | { t: "termo"; valor: string; campo?: Campo; negado: boolean };

function tokenizar(consulta: string): Token[] {
  const tokens: Token[] = [];
  const re = /\s*(\(|\)|-?(?:[a-zA-ZÀ-ú]+:)?"[^"]*"|[^\s()]+)/gy;
  let m: RegExpExecArray | null;
  while ((m = re.exec(consulta)) !== null) {
    let bruto = m[1];
    if (bruto === "(" || bruto === ")") {
      tokens.push({ t: bruto });
      continue;
    }
    const palavra = normalizar(bruto);
    if (palavra === "or" || palavra === "ou" || palavra === "|") {
      tokens.push({ t: "ou" });
      continue;
    }
    if (palavra === "and" || palavra === "e" || palavra === "&") {
      tokens.push({ t: "e" });
      continue;
    }
    if (palavra === "not" || palavra === "nao") {
      tokens.push({ t: "nao" });
      continue;
    }
    let negado = false;
    if (bruto.startsWith("-") && bruto.length > 1) {
      negado = true;
      bruto = bruto.slice(1);
    }
    let campo: Campo | undefined;
    const c = /^([a-zA-ZÀ-ú]+):(.+)$/.exec(bruto);
    if (c && normalizar(c[1]) in CAMPOS) {
      campo = normalizar(c[1]) as Campo;
      bruto = c[2];
    }
    const valor = normalizar(bruto.replace(/^"|"$/g, "")).trim();
    if (valor) tokens.push({ t: "termo", valor, campo, negado });
  }
  return tokens;
}

/** Analisa a consulta. Parêntese sem par e operador solto são tolerados (a busca nunca quebra). */
export function analisar(consulta: string): No | null {
  // ")" sem "(" correspondente é descartado antes: "python) OR go" vale como "python OR go"
  let profundidade = 0;
  const tokens = tokenizar(consulta).filter((tk) => {
    if (tk.t === "(") profundidade++;
    if (tk.t === ")") {
      if (profundidade === 0) return false;
      profundidade--;
    }
    return true;
  });
  let i = 0;

  function ou(): No | null {
    const itens: No[] = [];
    const primeiro = e();
    if (primeiro) itens.push(primeiro);
    while (i < tokens.length && tokens[i].t === "ou") {
      i++;
      const proximo = e();
      if (proximo) itens.push(proximo);
    }
    if (!itens.length) return null;
    return itens.length === 1 ? itens[0] : { tipo: "ou", itens };
  }

  function e(): No | null {
    const itens: No[] = [];
    while (i < tokens.length && tokens[i].t !== ")" && tokens[i].t !== "ou") {
      if (tokens[i].t === "e") {
        i++;
        continue;
      }
      const u = unario();
      if (u) itens.push(u);
    }
    if (!itens.length) return null;
    return itens.length === 1 ? itens[0] : { tipo: "e", itens };
  }

  function unario(): No | null {
    const tk = tokens[i++];
    if (tk.t === "nao") {
      const alvo = i < tokens.length ? unario() : null;
      return alvo ? { tipo: "nao", item: alvo } : null;
    }
    if (tk.t === "(") {
      const dentro = ou();
      if (i < tokens.length && tokens[i].t === ")") i++;
      return dentro;
    }
    if (tk.t === "termo") {
      const termo: No = { tipo: "termo", valor: tk.valor, ...(tk.campo ? { campo: tk.campo } : {}) };
      return tk.negado ? { tipo: "nao", item: termo } : termo;
    }
    return null; // operador sem termo depois
  }

  return ou();
}

/** Testa a árvore contra um registro (valores já serão normalizados aqui). */
export function casa(no: No | null, registro: Record<string, unknown>): boolean {
  if (!no) return true;
  const cache = new Map<string, string>();
  const texto = (campos: readonly string[]) => {
    const chave = campos.join(",");
    if (!cache.has(chave)) cache.set(chave, normalizar(campos.map((c) => String(registro[c] ?? "")).join(" \u0001 ")));
    return cache.get(chave)!;
  };
  const todos = ["titulo", "empresa", "localizacao", "tipo", "requisitos", "origem", "senioridade", "frente", "contrato", "salario"];
  function avaliar(n: No): boolean {
    switch (n.tipo) {
      case "termo":
        return texto(n.campo ? CAMPOS[n.campo] : todos).includes(n.valor);
      case "e":
        return n.itens.every(avaliar);
      case "ou":
        return n.itens.some(avaliar);
      case "nao":
        return !avaliar(n.item);
    }
  }
  return avaliar(no);
}
