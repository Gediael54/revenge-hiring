"use client";

import { useState, useTransition } from "react";
import { buildResumeForJob } from "@/app/acoes";
import ConfirmButton from "@/components/ConfirmButton";
import Notice from "@/components/Notice";

/**
 * "Montar das minhas histórias" (#17): the resume for this job from the stories of Minha base, without AI
 * (lib/resumeFromStories.ts). It becomes the job's edited resume, so the editor and the PDF below show it; an
 * edited resume is only replaced after confirming.
 */
export default function ResumeFromStories({ vagaId, replaces }: { vagaId: number; replaces: boolean }) {
  const [busy, start] = useTransition();
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const label = busy ? "Montando…" : "Montar currículo das minhas histórias";

  function build() {
    start(async () => {
      const r = await buildResumeForJob(vagaId);
      setMessage(r.erro ? { ok: false, text: r.erro } : { ok: true, text: "Currículo montado das suas histórias, com as palavras da vaga. Revise abaixo." });
    });
  }

  return (
    <div className="space-y-2">
      {replaces ? (
        <ConfirmButton
          label={label}
          title="Substituir o currículo editado?"
          message="O currículo desta vaga volta a ser montado das suas histórias; as edições feitas nele se perdem."
          confirmLabel="Montar de novo"
          disabled={busy}
          onConfirm={build}
        />
      ) : (
        <button type="button" className="botao" onClick={build} disabled={busy}>
          {label}
        </button>
      )}
      {message && <Notice tone={message.ok ? "success" : "error"}>{message.text}</Notice>}
    </div>
  );
}
