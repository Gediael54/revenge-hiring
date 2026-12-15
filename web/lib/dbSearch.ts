/** Splits the search box text: field filters (empresa:itaú) stay on the page; the rest goes to the database
 *  full-text search (Postgres websearch syntax: "phrase", OR, -word), without accents. */
export function databaseQuery(text: string): string {
  const withoutFields = text.replace(/-?[a-zA-ZÀ-ú]+:("[^"]*"|\S+)/g, " ");
  const withoutParens = withoutFields.replace(/[()]/g, " ");
  return withoutParens
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/\s+/g, " ")
    .replace(/\b(AND|E|OU)\b/gi, (w) => (/^ou$/i.test(w) ? "OR" : ""))
    .replace(/\s+/g, " ")
    .trim();
}
