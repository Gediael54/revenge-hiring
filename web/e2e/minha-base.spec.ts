import { expect, test, type Page } from "@playwright/test";

// Minha base: raw text becomes stories right away (no AI), the interview asks for what is missing, an answer
// completes that story, and the profile editor shows the stories as cards.
const SUPABASE = "http://127.0.0.1:54321";

async function loggedIn(page: Page) {
  const service = process.env.SUPABASE_SERVICE_ROLE_KEY!;
  const anon = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!;
  const link = await (
    await fetch(`${SUPABASE}/auth/v1/admin/generate_link`, {
      method: "POST",
      headers: { apikey: service, Authorization: `Bearer ${service}`, "Content-Type": "application/json" },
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

test("raw text becomes stories, a question gets answered, the editor shows the cards", async ({ page }) => {
  test.skip(!process.env.SUPABASE_SERVICE_ROLE_KEY || !process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY, "needs local Supabase keys");
  await loggedIn(page);
  await page.goto("/perfil");
  await page.getByRole("link", { name: /Colar texto bruto na Minha base/ }).click();
  // the page must finish loading (chunks, RSC payload, hydration) before a form is used: on the slow CI runner a
  // submit right after a navigation was sometimes lost
  await page.waitForLoadState("networkidle");
  await expect(page.getByRole("heading", { name: "Minha base" })).toBeVisible();

  await page.getByLabel("Texto bruto").fill(
    "Beta Pagamentos — Engenheiro de Dados\n2021 – 2023\nAs conciliações eram feitas à mão toda semana.\nAutomatizei a conciliação de pagamentos com Python e Airflow.\nGosto de café.",
  );
  await page.getByRole("button", { name: "Organizar na minha base" }).click();
  const relatorio = page.getByRole("region", { name: "O que foi organizado" });
  await expect(relatorio.getByText("1 história nova")).toBeVisible();
  await expect(relatorio.getByText(/Automatizei a conciliação de pagamentos com Python e Airflow/)).toBeVisible();
  await expect(relatorio.getByText(/Experiências novas: Beta Pagamentos — Engenheiro de Dados/)).toBeVisible();
  // the problem line before the story becomes its context; "Gosto de café." is kept in the text, not made a story
  await expect(relatorio.getByText("1 trecho não virou história", { exact: false })).toBeVisible();

  // the story has no number: the interview asks for it; the answer fills that field
  const interview = page.getByRole("region", { name: "Entrevista" });
  await expect(interview.getByText(/^Teve número em "Automatizei a conciliação/)).toBeVisible();
  await interview.getByLabel("Sua resposta").fill("de 2 dias para 20 minutos por semana");
  await interview.getByRole("button", { name: "Responder" }).click();
  await expect(interview.getByRole("list", { name: "Respostas desta visita" })).toContainText("1 história completada");
  // the history keeps the question; the form asks the next one
  await expect(interview.locator("form").getByText(/^Teve número em "Automatizei a conciliação/)).toHaveCount(0);

  // the same text again adds nothing
  await page.getByLabel("Texto bruto").fill("Automatizei a conciliação de pagamentos com Python e Airflow.");
  await page.getByRole("button", { name: "Organizar na minha base" }).click();
  await expect(relatorio.getByText("1 já estava na base e foi pulada.")).toBeVisible();

  // the editor shows the story as a card with the XYZ line, marked for review
  await page.getByRole("link", { name: /Revisar e editar no Meu Perfil/ }).click();
  const cartao = page.getByRole("group", { name: /História/ }).first();
  await expect(cartao.getByText("nova, revise")).toBeVisible();
  await expect(cartao.getByText(/de 2 dias para 20 minutos por semana/i)).toBeVisible();
});

test("a resume file fills the box and each part goes to its place", async ({ page }) => {
  test.skip(!process.env.SUPABASE_SERVICE_ROLE_KEY || !process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY, "needs local Supabase keys");
  const { strToU8, zipSync } = await import("fflate");
  const linhas = [
    "Joana Teste",
    "Recife, PE | joana@teste.local",
    "Experiência",
    "Analista de Dados",
    "Gama Saúde - Janeiro de 2023 - Presente - Recife, PE",
    "Criei os painéis de leitos em Power BI.",
    "Formação Acadêmica",
    "Bacharelado em Estatística",
    "Universidade Teste - 2018 - 2022",
    "Idiomas",
    "Inglês (Avançado)",
  ];
  const xml = `<w:document><w:body>${linhas.map((l) => `<w:p><w:r><w:t>${l}</w:t></w:r></w:p>`).join("")}</w:body></w:document>`;
  const docx = Buffer.from(zipSync({ "word/document.xml": strToU8(xml) }));

  await loggedIn(page);
  await page.goto("/perfil/base");
  await page.waitForLoadState("networkidle"); // the file input works only once the page is hydrated
  await page.locator("input[type=file]").setInputFiles({ name: "cv.docx", mimeType: "application/octet-stream", buffer: docx });
  await expect(page.getByText(/Texto de “cv.docx” na caixa/)).toBeVisible();
  await expect(page.getByLabel("Texto bruto")).toHaveValue(/Gama Saúde - Janeiro de 2023/);
  await page.getByRole("button", { name: "Organizar na minha base" }).click();
  const relatorio = page.getByRole("region", { name: "O que foi organizado" });
  await expect(relatorio.getByText(/Preenchido: .*1 formação.*1 idioma/)).toBeVisible();
  await expect(relatorio.getByText(/Experiências novas: Gama Saúde — Analista de Dados/)).toBeVisible();
});
