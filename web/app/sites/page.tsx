import FormSite from "@/components/FormSite";
import { apagarSite } from "@/app/acoes";
import { Canteiro } from "@/components/Floresta";
import { agruparSites, type Site } from "@/lib/sites";
import { supabaseServidor } from "@/lib/supabase/server";

export default async function Sites() {
  const supabase = await supabaseServidor();
  const [{ data: claims }, { data: sites }] = await Promise.all([
    supabase.auth.getClaims(),
    supabase.from("sites_carreira").select("id, empresa, url, criado_por, sistema, da_base").order("empresa"),
  ]);
  const meuId = claims?.claims?.sub;
  const grupos = agruparSites((sites ?? []) as Site[]);
  const total = sites?.length ?? 0;

  return (
    <div className="grid items-start gap-7 lg:grid-cols-[minmax(0,1fr)_280px]">
      <div className="space-y-6">
        <div>
          <h1 className="titulo-pagina">Sites de carreira</h1>
          <p className="suave mt-1.5 max-w-3xl text-[15px]">
            Tudo o que o robô visita todo dia: {total} empresas e páginas. As de sistemas com API (Greenhouse, InHire,
            Gupy, Workday…) são lidas direto; as “Página (Claude)” o Claude abre e lê. Cadastre aqui uma página “Trabalhe
            conosco” que falte: vale para todos os perfis.
          </p>
        </div>
        <FormSite />
        {grupos.map((g) => (
          <section key={g.sistema} className="space-y-2.5">
            <h2 className="m-0 flex items-baseline gap-2 text-xl font-semibold">
              {g.sistema} <span className="etiqueta">{g.sites.length}</span>
            </h2>
            <ul className="grid gap-2.5 sm:grid-cols-2">
              {g.sites.map((s) => (
                <li key={s.id} className="painel-leve flex items-center gap-3 p-3 text-sm">
                  <div className="min-w-0 flex-1">
                    <div className="font-semibold">{s.empresa}</div>
                    <a href={s.url} target="_blank" rel="noreferrer" className="suave block truncate hover:underline">
                      {s.url.replace(/^https?:\/\//, "")}
                    </a>
                  </div>
                  {s.da_base ? (
                    <span className="etiqueta etiqueta-verde">base</span>
                  ) : s.criado_por === meuId ? (
                    <form action={apagarSite.bind(null, s.id)}>
                      <button className="botao botao-perigo text-xs">Remover</button>
                    </form>
                  ) : (
                    <span className="etiqueta">de outra pessoa</span>
                  )}
                </li>
              ))}
            </ul>
          </section>
        ))}
        <p className="suave text-xs">
          Além destas: LinkedIn, Gupy (busca geral), Solides e a busca web do Claude (Remotar, Nerdin, Indeed, posts do
          LinkedIn…). Sem página de vagas acessível hoje: TOTVS, Bradesco e Avenue Code (ficam na busca web).
        </p>
      </div>
      <aside className="overflow-hidden rounded-[18px] border-[3px] lg:sticky lg:top-6" style={{ borderColor: "var(--borda)" }}>
        <Canteiro />
      </aside>
    </div>
  );
}
