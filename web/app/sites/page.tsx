import FormSite from "@/components/FormSite";
import { apagarSite } from "@/app/acoes";
import { Canteiro } from "@/components/Floresta";
import { supabaseServidor } from "@/lib/supabase/server";

export default async function Sites() {
  const supabase = await supabaseServidor();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  const { data: sites } = await supabase.from("sites_carreira").select("id, empresa, url, criado_por").order("empresa");
  return (
    <div className="grid items-start gap-7 lg:grid-cols-[minmax(0,1fr)_280px]">
    <div className="space-y-5">
      <div>
        <h1 className="titulo-pagina">Sites de carreira</h1>
        <p className="suave text-sm">
          Páginas de vagas de empresas que não estão nas fontes automáticas (ex.: a página “Trabalhe conosco” de uma
          consultoria). O robô abre cada uma todo dia e lista as vagas. A lista vale para todos os perfis.
        </p>
      </div>
      <FormSite />
      <ul className="space-y-2">
        {(sites ?? []).map((s) => (
          <li key={s.id} className="painel-leve flex flex-wrap items-center gap-3.5 p-3.5 text-sm">
            <span className="font-medium">{s.empresa}</span>
            <a href={s.url} target="_blank" rel="noreferrer" className="suave min-w-0 flex-1 truncate hover:underline">
              {s.url}
            </a>
            {s.criado_por === user?.id && (
              <form action={apagarSite.bind(null, s.id)}>
                <button className="botao botao-perigo text-sm">Remover</button>
              </form>
            )}
          </li>
        ))}
      </ul>
      <p className="suave text-xs">
        Já monitorados sem precisar cadastrar: Gupy, LinkedIn, Solides, InHire, Greenhouse, Lever, Ashby, SmartRecruiters,
        Workday (Accenture, Santander, PwC…), Mercado Livre, Microsoft, Amazon, Capgemini, IBM, Onetopia, Implanta, NTT
        DATA, EY e Globant.
      </p>
    </div>
    <aside className="overflow-hidden rounded-[18px] border-[3px]" style={{ borderColor: "var(--borda)" }}>
      <Canteiro />
    </aside>
    </div>
  );
}
