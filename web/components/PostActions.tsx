"use client";

import { useState } from "react";
import { slidesZip } from "@/lib/posts/zip";

type Download = { href: string; name: string };

/** A file from Supabase: ?download=<name> answers with an attachment, so the browser saves it instead of opening it. */
function DownloadLink({ file, label }: { file: Download | null; label: string }) {
  return file ? (
    <a className="botao" href={`${file.href}?download=${encodeURIComponent(file.name)}`} download={file.name}>
      {label}
    </a>
  ) : (
    <button type="button" className="botao" disabled>
      {label}
    </button>
  );
}

/**
 * "Copiar texto" and the downloads: the person publishes by hand on LinkedIn. A single post has "Baixar imagem"; a
 * carousel has "Baixar carrossel (PDF)" (LinkedIn's document post) and "Baixar imagens" (the slides in a ZIP).
 */
export default function PostActions({
  text,
  download,
  carousel,
}: {
  text: string;
  /** left out for a carousel post with its own downloads (CarouselStudio) */
  download?: Download | null;
  carousel?: { pdf: Download | null; slides: string[] | null; zipName: string };
}) {
  const [copied, setCopied] = useState<"" | "ok" | "fail">("");
  const [zipping, setZipping] = useState<"" | "busy" | "fail">("");
  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setCopied("ok");
    } catch {
      setCopied("fail");
    }
  }
  async function saveSlides(urls: string[], name: string) {
    setZipping("busy");
    try {
      const href = URL.createObjectURL(new Blob([(await slidesZip(urls)) as BlobPart], { type: "application/zip" }));
      const a = document.createElement("a");
      a.href = href;
      a.download = name;
      a.click();
      URL.revokeObjectURL(href);
      setZipping("");
    } catch {
      setZipping("fail");
    }
  }
  const slides = carousel?.slides?.length ? carousel.slides : null;
  return (
    <div className="flex flex-wrap items-center gap-2">
      <button type="button" className="botao botao-primario" onClick={copy}>
        {copied === "ok" ? "Texto copiado" : "Copiar texto"}
      </button>
      {carousel ? (
        <>
          <DownloadLink file={carousel.pdf} label="Baixar carrossel (PDF)" />
          <button type="button" className="botao" disabled={!slides || zipping === "busy"} onClick={() => void saveSlides(slides!, carousel.zipName)}>
            {zipping === "busy" ? "Preparando imagens…" : "Baixar imagens"}
          </button>
        </>
      ) : download !== undefined ? (
        <DownloadLink file={download} label="Baixar imagem" />
      ) : null}
      {copied === "fail" && (
        <span role="alert" className="erro text-sm">
          Não consegui copiar. Selecione o texto e use Ctrl+C.
        </span>
      )}
      {zipping === "fail" && (
        <span role="alert" className="erro text-sm">
          Não consegui baixar as imagens. Tente de novo.
        </span>
      )}
    </div>
  );
}
