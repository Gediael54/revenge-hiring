import { normalizar, paraTexto, type PerfilEstruturado } from "./perfil";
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

const MAX_PERFIL = 200_000; // caracteres do JSON do Meu Perfil

/** JSON do Meu Perfil vindo do campo escondido. Ausente/vazio = null (perfil só com texto). */
export function perfilEstruturado(valor: FormDataEntryValue | null): { valor: PerfilEstruturado | null } | { erro: string } {
  const bruto = String(valor ?? "").trim();
  if (!bruto) return { valor: null };
  if (bruto.length > MAX_PERFIL) return { erro: "O Meu Perfil ficou grande demais. Resuma alguns textos e salve de novo." };
  let lido: unknown;
  try {
    lido = JSON.parse(bruto);
  } catch {
    return { erro: "Não foi possível ler o Meu Perfil. Recarregue a página e tente de novo." };
  }
  if (!lido || typeof lido !== "object" || Array.isArray(lido))
    return { erro: "Não foi possível ler o Meu Perfil. Recarregue a página e tente de novo." };
  return { valor: normalizar(lido) };
}

/** Lê o formulário de perfil e devolve os campos já validados, ou a mensagem de erro. */
export function perfilDoFormulario(fd: FormData): { dados: DadosPerfil } | { erro: string } {
  const nome = String(fd.get("nome") ?? "").trim();
  if (!nome || nome.length > 80) return { erro: "Dê um nome ao perfil (até 80 caracteres)." };
  const modalidades = fd
    .getAll("modalidades")
    .map(String)
    .filter((m): m is Modalidade => (MODALIDADES as readonly string[]).includes(m));
  if (!modalidades.length) return { erro: "Escolha pelo menos uma modalidade." };
  const estruturado = perfilEstruturado(fd.get("perfil_estruturado"));
  if ("erro" in estruturado) return { erro: estruturado.erro };
  return {
    dados: {
      nome,
      ativo: fd.get("ativo") === "on",
      // com as seções, o texto do robô é gerado aqui mesmo: as duas colunas nunca divergem
      perfil: estruturado.valor ? paraTexto(estruturado.valor) : String(fd.get("perfil") ?? ""),
      perfil_estruturado: estruturado.valor,
      cargos: String(fd.get("cargos") ?? ""),
      nao_quero: String(fd.get("nao_quero") ?? ""),
      modalidades,
      salario_minimo: inteiro(fd.get("salario_minimo"), 0, 1_000_000, 0),
      beneficios_desejados: String(fd.get("beneficios_desejados") ?? ""),
      termos_busca: lista(fd.get("termos_busca")),
      palavras_incluir: lista(fd.get("palavras_incluir")),
      palavras_excluir: lista(fd.get("palavras_excluir")),
      max_vagas_dia: inteiro(fd.get("max_vagas_dia"), 0, 200, 0),
      cidades_aceitas: lista(fd.get("cidades_aceitas")),
      grupos_afirmativos: [...new Set(fd.getAll("grupos_afirmativos").map(String).filter(Boolean))],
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
