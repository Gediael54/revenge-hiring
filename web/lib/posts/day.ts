/** "2026-12-16" -> "16/12/2026" (date only, no time zone shift). */
export function postDate(isoDay: string): string {
  const [y, m, d] = isoDay.slice(0, 10).split("-");
  return `${d}/${m}/${y}`;
}
