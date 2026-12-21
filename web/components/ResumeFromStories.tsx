"use client";

import { useState } from "react";
import { buildResumeForJob } from "@/app/acoes";
import ConfirmButton from "@/components/ConfirmButton";
import Notice from "@/components/Notice";
import { SEND_FAILED } from "@/components/useServerForm";
import type { Curriculo } from "@/lib/tipos";

/**
 * "Montar das minhas histórias" (#17): the resume for this job from the stories of Minha base, without AI
 * (by the API: api/app/modules/resumes). It becomes the job's edited resume, so the editor and the PDF below show it; an
 * edited resume is only replaced after confirming. The built resume goes to `onBuilt` (JobResume hands it to the
 * editor); plain state, no transition, so nothing waits for the router (issue #37).
 */
export default function ResumeFromStories({
  vagaId,
  replaces,
  onBuilt,
}: {
  vagaId: number;
  replaces: boolean;
  onBuilt: (curriculo: Curriculo) => void;
}) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const label = busy ? "Montando…" : "Montar currículo das minhas histórias";

  async function build() {
    setBusy(true);
    // a failed request must not leave the button on "Montando…" (issue #37)
    const r = await buildResumeForJob(vagaId).catch(() => ({ erro: SEND_FAILED, curriculo: undefined }));
    setBusy(false);
    if (r.curriculo) onBuilt(r.curriculo);
    setMessage(r.erro ? { ok: false, text: r.erro } : { ok: true, text: "Currículo montado das suas histórias, com as palavras da vaga. Revise abaixo." });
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
