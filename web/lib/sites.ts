export type Site = {
  id: number;
  company: string;
  url: string;
  /** added by the person signed in, who can remove it */
  mine: boolean;
  system: string;
  built_in: boolean;
  last_checked_at?: string | null;
  last_found_count?: number | null;
  last_error?: string | null;
};

export const PAGINA = "Página (Claude)";

/** Ordem dos grupos na tela: primeiro as páginas cadastradas, depois os sistemas com API, do maior para o menor. */
export function agruparSites(sites: Site[]): { system: string; sites: Site[] }[] {
  const mapa = new Map<string, Site[]>();
  for (const s of sites) {
    const chave = s.system || PAGINA;
    mapa.set(chave, [...(mapa.get(chave) ?? []), s]);
  }
  return [...mapa.entries()]
    .map(([system, lista]) => ({
      system,
      sites: [...lista].sort((a, b) => a.company.localeCompare(b.company, "pt-BR")),
    }))
    .sort((a, b) =>
      a.system === PAGINA ? -1 : b.system === PAGINA ? 1 : b.sites.length - a.sites.length || a.system.localeCompare(b.system),
    );
}
