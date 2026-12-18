"use client";

import Link from "next/link";
import { useState } from "react";
import EditorCurriculo from "@/components/EditorCurriculo";
import ResumeFromStories from "@/components/ResumeFromStories";
import type { Vaga } from "@/lib/tipos";

/**
 * The job page's resume: "Montar das minhas histórias" and the editor. A resume built from the stories goes straight
 * to the editor; the page revalidated later still wins, being the newest (issue #37: nothing waits for the router).
 */
export default function JobResume({ vaga, canBuild }: { vaga: Vaga; canBuild: boolean }) {
  const [shown, setShown] = useState(vaga);
  const [seen, setSeen] = useState(vaga);
  if (vaga !== seen) {
    setSeen(vaga);
    setShown(vaga);
  }
  return (
    <>
      {canBuild && (
        <ResumeFromStories
          vagaId={vaga.id}
          replaces={Boolean(shown.curriculo_editado)}
          onBuilt={(curriculo) => setShown((v) => ({ ...v, curriculo_editado: curriculo }))}
        />
      )}
      {shown.curriculo || shown.curriculo_editado ? (
        <EditorCurriculo vaga={shown} />
      ) : (
        <p className="painel suave p-4 text-sm">
          Esta vaga não tem currículo gerado pelo robô{shown.status === "Não aderente" ? " (foi considerada não aderente)" : ""}.
          Monte um das suas histórias acima ou, para o robô gerar, adicione o link em{" "}
          <Link href="/adicionar" className="underline">
            Adicionar vaga
          </Link>
          .
        </p>
      )}
    </>
  );
}
