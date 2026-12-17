import { expect, test, type Page } from "@playwright/test";

// The interview without AI (step 4 of docs/plan.md): Minha base asks one question at a time about what the profile
// map is missing, highest priority first; each answer goes through the rules and the next question comes.
const SUPABASE = "http://127.0.0.1:54321";
const PROFILE = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"; // e2e/semear.sql

const service = () => process.env.SUPABASE_SERVICE_ROLE_KEY!;
async function rest(path: string, method: string, body?: object) {
  const r = await fetch(`${SUPABASE}/rest/v1/${path}`, {
    method,
    headers: { apikey: service(), Authorization: `Bearer ${service()}`, "Content-Type": "application/json", Prefer: "return=minimal" },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!r.ok) throw new Error(`${method} ${path}: ${r.status} ${await r.text()}`);
}

/** The seeded profile with nothing mapped yet: no roles, no structured base, no entries. */
async function emptyProfile(roles = "") {
  await rest(`entradas_perfil?perfil_id=eq.${PROFILE}`, "DELETE");
  await rest(`perfis?id=eq.${PROFILE}`, "PATCH", { cargos: roles, perfil: "Nome | Pessoa Teste", perfil_estruturado: null, salario_minimo: 0, modalidades: ["Remoto"] });
}

async function loggedIn(page: Page) {
  const anon = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!;
  const link = await (
    await fetch(`${SUPABASE}/auth/v1/admin/generate_link`, {
      method: "POST",
      headers: { apikey: service(), Authorization: `Bearer ${service()}`, "Content-Type": "application/json" },
      body: JSON.stringify({ type: "magiclink", email: "e2e@teste.local" }),
    })
  ).json();
  const session = await (
    await fetch(`${SUPABASE}/auth/v1/verify`, {
      method: "POST",
      headers: { apikey: anon, "Content-Type": "application/json" },
      body: JSON.stringify({ type: "magiclink", token_hash: link.hashed_token }),
    })
  ).json();
  await page.context().addCookies([
    { name: "sb-127-auth-token", value: "base64-" + Buffer.from(JSON.stringify(session)).toString("base64url"), domain: "127.0.0.1", path: "/" },
  ]);
}

const hasKeys = () => Boolean(process.env.SUPABASE_SERVICE_ROLE_KEY && process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY);
// the other specs expect the seeded roles back
test.afterAll(async () => {
  if (hasKeys()) await emptyProfile("Engenheiro de Dados");
});

test("the interview asks the most valuable question first and each answer adds to the base", async ({ page }) => {
  test.skip(!hasKeys(), "needs local Supabase keys");
  await emptyProfile();
  await loggedIn(page);
  await page.goto("/perfil/base");
  const interview = page.getByRole("region", { name: "Entrevista" });
  const answer = interview.getByLabel("Sua resposta");
  const history = interview.getByRole("list", { name: "Respostas desta visita" });
  await expect(interview.getByRole("list", { name: "Mapa do perfil" })).toContainText("Cargos que você procura: falta 1");

  // 1. missing roles come first
  await expect(interview.getByText("Quais cargos você procura? Separe por vírgula.")).toBeVisible();
  await answer.fill("Engenheiro de Dados, Analytics Engineer");
  await interview.getByRole("button", { name: "Responder" }).click();
  await expect(history).toContainText("Cargos: Engenheiro de Dados, Analytics Engineer");

  // 2. no experience yet: where do you work
  await expect(interview.getByText(/^Onde você trabalha ou trabalhou\?/)).toBeVisible();
  await answer.fill("Beta Pagamentos — Engenheiro de Dados (2021 – 2023)");
  await interview.getByRole("button", { name: "Responder" }).click();
  await expect(history).toContainText("Experiências novas: Beta Pagamentos — Engenheiro de Dados");

  // 3. an experience without stories asks for one; the answer is organized into that experience
  await expect(interview.getByText(/^Conte uma coisa que você fez em Beta Pagamentos — Engenheiro de Dados/)).toBeVisible();
  await answer.fill("Automatizei a conciliação de pagamentos com Python.");
  await interview.getByRole("button", { name: "Responder" }).click();
  await expect(history).toContainText("1 história nova");

  // 4. the story has no number; "não tenho" takes the question out of the queue for good
  await expect(interview.getByText(/^Teve número em "Automatizei a conciliação de pagamentos com Python"/)).toBeVisible();
  await answer.fill("Não tenho");
  await interview.getByRole("button", { name: "Responder" }).click();
  await expect(history).toContainText("Anotado: essa pergunta não volta.");

  // 5. then the technologies the collected jobs ask for and the base lacks (the seeded job asks Python, SQL, Airflow)
  await expect(interview.getByText(/^Você tem história com Apache Airflow\?/)).toBeVisible();
  await expect(interview.getByText("Pedida em 1 vaga coletada.")).toBeVisible();
  await interview.getByRole("button", { name: "Pular" }).click();
  await expect(interview.getByText(/^Você tem história com SQL\?/)).toBeVisible();

  // the raw box stays, and every answer is kept as typed with its question
  await expect(page.getByRole("form", { name: "Colar qualquer coisa" }).getByLabel("Texto bruto")).toBeVisible();
  const sent = page.getByRole("region", { name: "Textos enviados" });
  await expect(sent.getByText("Quais cargos você procura? Separe por vírgula.")).toBeVisible();
  await expect(sent.getByText("Automatizei a conciliação de pagamentos com Python.")).toBeVisible();

  // a new visit: the dismissed question does not come back, the skipped one does
  await page.reload();
  await expect(interview.getByText(/^Teve número em/)).toHaveCount(0);
  await expect(interview.getByText(/^Você tem história com Apache Airflow\?/)).toBeVisible();
  await expect(interview.getByRole("list", { name: "Mapa do perfil" })).toContainText("Cargos que você procura ✓");
});
