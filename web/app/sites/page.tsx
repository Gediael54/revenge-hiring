import FormSite from "@/components/FormSite";
import HelpTip from "@/components/HelpTip";
import PageHeader from "@/components/PageHeader";
import { apagarSite } from "@/app/acoes";
import { agruparSites, type Site } from "@/lib/sites";
import { supabaseServidor } from "@/lib/supabase/server";

export default async function Sites() {
  const supabase = await supabaseServidor();
  const [{ data: claims }, { data: sites }] = await Promise.all([
    supabase.auth.getClaims(),
    supabase
      .from("sites_carreira")
      .select("id, empresa, url, criado_por, sistema, da_base, last_checked_at, last_found_count, last_error")
      .order("empresa"),
  ]);
  const meuId = claims?.claims?.sub;
  const grupos = agruparSites((sites ?? []) as Site[]);
  const total = sites?.length ?? 0;

  return (
    <div>
      <div className="space-y-5">
        <PageHeader
          title="Sites de carreira"
          context={`${total} empresas e páginas visitadas todo dia pelo robô.`}
          help={<HelpTip label="Sites de carreira">Falta alguma empresa? Cadastre a página de vagas dela aqui embaixo. O robô passa a visitá-la todo dia.</HelpTip>}
        >
          <FormSite empresas={[...new Set((sites ?? []).map((s) => s.empresa))].sort()} />
        </PageHeader>
        {grupos.map((g) => (
          <details key={g.sistema} className="painel-leve p-3" open={g.sistema === "Página (Claude)"}>
            <summary className="flex cursor-pointer items-baseline gap-2 text-lg font-semibold" style={{ fontFamily: "var(--fonte-titulo)" }}>
              {g.sistema} <span className="etiqueta">{g.sites.length}</span>
            </summary>
            <ul className="grade mt-3 list-none p-0">
              {g.sites.map((s) => (
                <li key={s.id} className="painel-leve flex items-center gap-3 p-3 text-sm">
                  <div className="min-w-0 flex-1">
                    <div className="font-semibold">{s.empresa}</div>
                    <a href={s.url} target="_blank" rel="noreferrer" className="suave block truncate hover:underline">
                      {s.url.replace(/^https?:\/\//, "")}
                    </a>
                    <SiteStatus site={s} />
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
          </details>
        ))}
        <p className="suave text-xs">
          Além destas: LinkedIn, Gupy (busca geral), Solides e a busca web do Claude (Remotar, Nerdin, Indeed, posts do
          LinkedIn…). Sem página de vagas acessível hoje: TOTVS, Bradesco e Avenue Code (ficam na busca web).
        </p>
      </div>

    </div>
  );
}

/** What the robot managed to read from the page the last time it ran. */
function SiteStatus({ site }: { site: Site }) {
  if (!site.last_checked_at) return <span className="suave text-xs">Ainda não lida pelo robô</span>;
  const when = new Date(site.last_checked_at).toLocaleDateString("pt-BR");
  const pill = (bg: string, color: string, text: string) => (
    <span className="mt-1 inline-block rounded-full border px-2 py-0.5 text-[11px] font-semibold" style={{ background: bg, borderColor: color, color }}>
      {text}
    </span>
  );
  if (site.last_error) return pill("#f8e1da", "#a3402a", `⚠ ${site.last_error} (${when})`);
  if (site.last_found_count === null || site.last_found_count === undefined) return pill("#e2efed", "#2c7a74", `✓ página abre (${when})`);
  return pill("#e3f1dc", "#2f6b3a", `✓ ${site.last_found_count} vagas lidas em ${when}`);
}
