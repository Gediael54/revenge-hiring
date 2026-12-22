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
