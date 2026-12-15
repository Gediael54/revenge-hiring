import { MODALIDADES, STATUS, type Modalidade, type Perfil, type Status } from "./tipos";

/** "python, go\njava" -> ["python", "go", "java"] (vírgula ou quebra de linha, sem repetidos). */
export function lista(texto: FormDataEntryValue | null): string[] {
  return [
    ...new Set(
      String(texto ?? "")
        .split(/[\n,]/)
        .map((s) => s.trim())
        .filter(Boolean),
    ),
  ];
}

export function inteiro(valor: FormDataEntryValue | null, min: number, max: number, padrao: number): number {
  const n = Number.parseInt(String(valor ?? ""), 10);
  if (Number.isNaN(n)) return padrao;
  return Math.min(max, Math.max(min, n));
}

export type DadosPerfil = Omit<Perfil, "id">;

/** Lê o formulário de perfil e devolve os campos já validados, ou a mensagem de erro. */
export function perfilDoFormulario(fd: FormData): { dados: DadosPerfil } | { erro: string } {
  const nome = String(fd.get("nome") ?? "").trim();
  if (!nome || nome.length > 80) return { erro: "Dê um nome ao perfil (até 80 caracteres)." };
  const modalidades = fd
    .getAll("modalidades")
    .map(String)
    .filter((m): m is Modalidade => (MODALIDADES as readonly string[]).includes(m));
  if (!modalidades.length) return { erro: "Escolha pelo menos uma modalidade." };
  return {
    dados: {
      nome,
      ativo: fd.get("ativo") === "on",
      perfil: String(fd.get("perfil") ?? ""),
      cargos: String(fd.get("cargos") ?? ""),
      nao_quero: String(fd.get("nao_quero") ?? ""),
      modalidades,
      salario_minimo: inteiro(fd.get("salario_minimo"), 0, 1_000_000, 0),
      beneficios_desejados: String(fd.get("beneficios_desejados") ?? ""),
      termos_busca: lista(fd.get("termos_busca")),
      palavras_incluir: lista(fd.get("palavras_incluir")),
      palavras_excluir: lista(fd.get("palavras_excluir")),
      max_vagas_dia: inteiro(fd.get("max_vagas_dia"), 0, 200, 30),
    },
  };
}

export function statusValido(s: unknown): s is Status {
  return typeof s === "string" && (STATUS as readonly string[]).includes(s);
}

export function urlValida(texto: string): boolean {
  try {
    const u = new URL(texto);
    return u.protocol === "http:" || u.protocol === "https:";
  } catch {
    return false;
  }
}

/** Pedido de vaga manual: precisa de link ou de uma descrição com algum corpo. */
export function pedidoDoFormulario(fd: FormData) {
  const url = String(fd.get("url") ?? "").trim();
  const descricao = String(fd.get("descricao") ?? "").trim();
  if (url && !urlValida(url)) return { erro: "O link precisa começar com http:// ou https://." } as const;
  if (!url && descricao.length < 50)
    return { erro: "Cole o link da vaga ou a descrição completa (pelo menos 50 caracteres)." } as const;
  return {
    dados: {
      perfil_id: String(fd.get("perfil_id") ?? ""),
      url,
      descricao,
      titulo: String(fd.get("titulo") ?? "").trim(),
      empresa: String(fd.get("empresa") ?? "").trim(),
      observacoes: String(fd.get("observacoes") ?? "").trim(),
    },
  } as const;
}
