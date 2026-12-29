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
  await rest(`profile_entries?profile_id=eq.${PROFILE}`, "DELETE");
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

/**
 * Waits until the page has had no request in flight for a moment. After an answer the page refreshes and prefetches
 * its links again; a submit in the middle of that is sometimes lost (the same thing PR #36 saw after navigations).
 */
function settled(page: Page) {
  let inFlight = 0;
  let last = Date.now();
  const start = () => ((inFlight += 1), (last = Date.now()));
  const end = () => ((inFlight -= 1), (last = Date.now()));
  page.on("request", start);
  page.on("requestfinished", end);
  page.on("requestfailed", end);
  return async () => {
    await expect.poll(() => inFlight <= 0 && Date.now() - last > 300, { intervals: [100] }).toBe(true);
  };
}

// Known and not specific to this spec (PR #36, also minha-base.spec.ts): now and then a server action answers 200 with
// the full payload and the page never applies it. Each test starts from emptyProfile, so a retry is safe.
test.describe.configure({ retries: 2 });

const hasKeys = () => Boolean(process.env.SUPABASE_SERVICE_ROLE_KEY && process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY);
// the other specs expect the seeded roles back and the seeded job without an edited resume
test.afterAll(async () => {
  if (!hasKeys()) return;
  await emptyProfile("Engenheiro de Dados");
  await rest("vagas?chave_url=eq.exemplo.com/1", "PATCH", { curriculo_editado: null });
});

test("the interview asks the most valuable question first and each answer adds to the base", async ({ page }) => {
  test.skip(!hasKeys(), "needs local Supabase keys");
  await emptyProfile();
  await loggedIn(page);
  const idle = settled(page);
  await page.goto("/perfil/base");
  // the page must finish loading (chunks, RSC payload, hydration) before a form is used (PR #36)
  await page.waitForLoadState("networkidle");
  const interview = page.getByRole("region", { name: "Entrevista" });
  const answer = interview.getByLabel("Sua resposta");
  const history = interview.getByRole("list", { name: "Respostas desta visita" });
  await expect(interview.getByRole("list", { name: "Mapa do perfil" })).toContainText("Cargos que você procura: falta 1");

  // 1. missing roles come first
  await expect(interview.getByText("Quais cargos você procura? Separe por vírgula.")).toBeVisible();
  await idle();
  await answer.fill("Engenheiro de Dados, Analytics Engineer");
  await interview.getByRole("button", { name: "Responder" }).click();
  await expect(history).toContainText("Cargos: Engenheiro de Dados, Analytics Engineer");

  // 2. no experience yet: where do you work
  await expect(interview.getByText(/^Onde você trabalha ou trabalhou\?/)).toBeVisible();
  await idle();
  await answer.fill("Beta Pagamentos — Engenheiro de Dados (2021 – 2023)");
  await interview.getByRole("button", { name: "Responder" }).click();
  await expect(history).toContainText("Experiências novas: Beta Pagamentos — Engenheiro de Dados");

  // 3. an experience without stories asks for one; the answer is organized into that experience
  await expect(interview.getByText(/^Conte uma coisa que você fez em Beta Pagamentos — Engenheiro de Dados/)).toBeVisible();
  await idle();
  await answer.fill("Automatizei a conciliação de pagamentos com Python.");
  await interview.getByRole("button", { name: "Responder" }).click();
  await expect(history).toContainText("1 história nova");

  // 4. the story has no number; "não tenho" takes the question out of the queue for good
  await expect(interview.getByText(/^Teve número em "Automatizei a conciliação de pagamentos com Python"/)).toBeVisible();
  await idle();
  await answer.fill("Não tenho");
  await interview.getByRole("button", { name: "Responder" }).click();
  await expect(history).toContainText("Anotado: essa pergunta não volta.");

  // 5. then the technologies the collected jobs ask for and the base lacks (the seeded job asks Python, SQL, Airflow)
  await expect(interview.getByText(/^Você tem história com Apache Airflow\?/)).toBeVisible();
  await expect(interview.getByText("Pedida em 1 vaga coletada.")).toBeVisible();
  await idle();
  await interview.getByRole("button", { name: "Pular" }).click();
  await expect(interview.getByText(/^Você tem história com SQL\?/)).toBeVisible();

  // the raw box stays, and every answer is kept as typed with its question
  await expect(page.getByRole("form", { name: "Colar qualquer coisa" }).getByLabel("Texto bruto")).toBeVisible();
  const sent = page.getByRole("region", { name: "Textos enviados" });
  await expect(sent.getByText("Quais cargos você procura? Separe por vírgula.")).toBeVisible();
  await expect(sent.getByText("Automatizei a conciliação de pagamentos com Python.")).toBeVisible();

  // a new visit: the dismissed question does not come back, the skipped one does
  await page.reload();
  await page.waitForLoadState("networkidle");
  await expect(interview.getByText(/^Teve número em/)).toHaveCount(0);
  await expect(interview.getByText(/^Você tem história com Apache Airflow\?/)).toBeVisible();
  await expect(interview.getByRole("list", { name: "Mapa do perfil" })).toContainText("Cargos que você procura ✓");
});

test("the job page asks about the job's missing technologies and builds the resume from the stories", async ({ page }) => {
  test.skip(!hasKeys(), "needs local Supabase keys");
  await emptyProfile("Engenheiro de Dados");
  await rest("vagas?chave_url=eq.exemplo.com/1", "PATCH", { curriculo_editado: null });
  // a base with one story that uses Python; the seeded job asks Python, SQL and Airflow
  await rest(`perfis?id=eq.${PROFILE}`, "PATCH", {
    perfil_estruturado: {
      contatos: { nome: "Pessoa Teste", cidade: "Recife" },
      experiencias: [
        {
          empresa: "Beta Pagamentos", cargo: "Engenheiro de Dados", periodo: "2021 – 2023", local: "",
          conquistas: [{ id: "e2e1", contexto: "", acao: "reescrevendo a conciliação em Python", resultado: "Reduzi o fechamento", metrica: "de 2 dias para 20 min", tecnologias: ["Python"] }],
        },
      ],
    },
  });
  const r = await fetch(`${SUPABASE}/rest/v1/vagas?chave_url=eq.exemplo.com/1&select=id`, { headers: { apikey: service(), Authorization: `Bearer ${service()}` } });
  const [{ id }] = await r.json();

  await loggedIn(page);
  const idle = settled(page);
  await page.goto(`/vagas/${id}`);
  await page.waitForLoadState("networkidle");
  const questions = page.getByRole("region", { name: "Termos da vaga que faltam na sua base" });
  await expect(questions.getByText(/^Você tem história com SQL\?/)).toBeVisible();
  await expect(questions.getByText("2 perguntas")).toBeVisible();
  await idle();
  await questions.getByLabel("Sua resposta").fill("Montei as consultas de conciliação em 40 tabelas.");
  await questions.getByRole("button", { name: "Responder" }).click();
  await expect(questions.getByRole("list", { name: "Respostas desta visita" })).toContainText("1 história nova · Skills novas: SQL");
  await expect(questions.locator("form").getByText(/^Você tem história com Airflow\?/)).toBeVisible();

  // the resume for this job, assembled from the stories with the job's words, opens in the usual editor
  await idle();
  await page.getByRole("button", { name: "Montar currículo das minhas histórias" }).click();
  await expect(page.getByText(/Currículo montado das suas histórias/)).toBeVisible();
  await expect(page.getByText("editado por você")).toBeVisible();
  await expect
    .poll(() => page.locator("textarea, input").evaluateAll((els) => els.map((e) => (e as HTMLInputElement).value)))
    .toContain("Reduzi o fechamento de 2 dias para 20 min, reescrevendo a conciliação em Python.");
});
