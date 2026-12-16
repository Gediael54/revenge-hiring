"use client";

import { useState } from "react";

/** "Copiar texto" and "Baixar imagem": the person publishes by hand on LinkedIn. */
export default function PostActions({ text, download }: { text: string; download: { href: string; name: string } | null }) {
  const [copied, setCopied] = useState<"" | "ok" | "fail">("");
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied("ok");
    } catch {
      setCopied("fail");
    }
  }
  return (
    <div className="flex flex-wrap items-center gap-2">
      <button type="button" className="botao botao-primario" onClick={copy}>
        {copied === "ok" ? "Texto copiado" : "Copiar texto"}
      </button>
      {download ? (
        // Supabase answers ?download=<name> with an attachment, so the browser saves the file instead of opening it
        <a className="botao" href={`${download.href}?download=${encodeURIComponent(download.name)}`} download={download.name}>
          Baixar imagem
        </a>
      ) : (
        <button type="button" className="botao" disabled>
          Baixar imagem
        </button>
      )}
      {copied === "fail" && (
        <span role="alert" className="erro text-sm">
          Não consegui copiar. Selecione o texto e use Ctrl+C.
        </span>
      )}
    </div>
  );
}
