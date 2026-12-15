/**
 * Dispara o robô no GitHub Actions (workflow_dispatch). Usado quando alguém adiciona uma vaga à mão,
 * para não esperar a busca das 8h. Precisa de GITHUB_TOKEN (fine-grained, só "Actions: write" no repositório)
 * e GITHUB_REPOSITORIO ("dono/repo") nas variáveis da Vercel; sem eles, não faz nada.
 */
export async function dispararRobo(entradas: Record<string, string>, f: typeof fetch = fetch): Promise<boolean> {
  const token = process.env.GITHUB_TOKEN;
  const repo = process.env.GITHUB_REPOSITORIO;
  if (!token || !repo) return false;
  const r = await f(`https://api.github.com/repos/${repo}/actions/workflows/robo.yml/dispatches`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${token}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
    },
    body: JSON.stringify({ ref: "main", inputs: entradas }),
  });
  return r.status === 204;
}
