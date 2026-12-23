export type Site = {
  id: number;
  empresa: string;
  url: string;
  /** added by the person signed in, who can remove it */
  mine: boolean;
  sistema: string;
  da_base: boolean;
  last_checked_at?: string | null;
  last_found_count?: number | null;
  last_error?: string | null;
};

export const PAGINA = "Página (Claude)";

/** Ordem dos grupos na tela: primeiro as páginas cadastradas, depois os sistemas com API, do maior para o menor. */
export function agruparSites(sites: Site[]): { sistema: string; sites: Site[] }[] {
  const mapa = new Map<string, Site[]>();
  for (const s of sites) {
    const chave = s.sistema || PAGINA;
    mapa.set(chave, [...(mapa.get(chave) ?? []), s]);
  }
  return [...mapa.entries()]
    .map(([sistema, lista]) => ({
      sistema,
      sites: [...lista].sort((a, b) => a.empresa.localeCompare(b.empresa, "pt-BR")),
    }))
    .sort((a, b) =>
      a.sistema === PAGINA ? -1 : b.sistema === PAGINA ? 1 : b.sites.length - a.sites.length || a.sistema.localeCompare(b.sistema),
    );
}
