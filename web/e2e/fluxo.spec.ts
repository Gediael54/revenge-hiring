import { expect, test, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";

// Usuário e dados semeados por e2e/semear.sql (rodado antes, no CI e localmente).
const EMAIL = "e2e@teste.local";
const MAILPIT = process.env.MAILPIT_URL ?? "http://127.0.0.1:54324";

async function linkDoEmail(desde: number): Promise<string> {
  for (let i = 0; i < 30; i++) {
    const lista = await (await fetch(`${MAILPIT}/api/v1/search?query=to:${EMAIL}`)).json();
    const msg = (lista.messages ?? []).find((m: { Created: string }) => Date.parse(m.Created) >= desde - 2000);
    if (msg) {
      const corpo = await (await fetch(`${MAILPIT}/api/v1/message/${msg.ID}`)).json();
      const link = String(corpo.Text ?? corpo.HTML).match(/https?:\/\/\S+verify\S+/)?.[0];
      if (link) return link.replace(/&amp;/g, "&").replace(/[)\]>"]+$/, "");
    }
    await new Promise((r) => setTimeout(r, 1000));
  }
  throw new Error("e-mail com o link não chegou");
}

async function entrar(page: Page) {
  await page.goto("/");
  await expect(page).toHaveURL(/\/login/);
  const desde = Date.now();
  await page.getByLabel("E-mail").fill(EMAIL);
  await page.getByRole("button", { name: "Receber link de acesso" }).click();
  await expect(page.getByText("Enviamos um link de acesso")).toBeVisible();
  await page.goto(await linkDoEmail(desde));
  await expect(page.getByRole("heading", { name: "Vagas" })).toBeVisible();
}

test("e-mail não convidado não recebe link", async ({ page }) => {
  await page.goto("/login");
  await page.getByLabel("E-mail").fill("intruso@teste.local");
  await page.getByRole("button", { name: "Receber link de acesso" }).click();
  await expect(page.getByText("Confira se o seu e-mail foi convidado")).toBeVisible();
});

test("fluxo completo: vagas, currículo editado, PDF, status, perfil, pedido e site", async ({ page }) => {
  await entrar(page);

  // lista e filtro
  await expect(page.getByRole("link", { name: "Engenheiro de Dados Pleno" })).toBeVisible();
  await expect(page.getByText("Vaga Não Aderente")).toHaveCount(0); // escondida em "Ativas"
  await page.getByLabel("Buscar", { exact: true }).fill("airflow");
  await expect(page.getByText("1 vaga", { exact: true })).toBeVisible();
  await page.getByLabel("Buscar", { exact: true }).fill("vagas de airflow sem estágio");
  await expect(page).toHaveURL(/q=vagas/);
  await expect(page.getByText("1 vaga", { exact: true })).toBeVisible();
  await page.getByLabel("Buscar", { exact: true }).fill("");

  // detalhe da vaga
  await page.getByRole("link", { name: "Engenheiro de Dados Pleno" }).click();
  await expect(page.getByRole("heading", { name: "Sobre Mim" })).toBeVisible();
  await expect(page.getByTitle("Pré-visualização do currículo")).toBeVisible({ timeout: 30_000 });

  // edita o currículo e salva
  await page.getByLabel("Subtítulo (foco da vaga)").fill("Engenheiro de Dados | Python e Airflow");
  await expect(page.getByText("alterações não salvas")).toBeVisible();
  await page.getByRole("button", { name: "Salvar edições" }).click();
  await expect(page.getByText("Currículo salvo.")).toBeVisible();
  await page.reload();
  await expect(page.getByText("editado por você")).toBeVisible();
  await expect(page.getByLabel("Subtítulo (foco da vaga)")).toHaveValue("Engenheiro de Dados | Python e Airflow");

  // baixa o PDF
  const [download] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Baixar PDF" }).click()]);
  expect(download.suggestedFilename()).toMatch(/^Curriculo_Empresa_Teste_Engenheiro_de_Dados_Pleno_\d{4}-\d{2}-\d{2}\.pdf$/);
  expect(readFileSync(await download.path()).subarray(0, 4).toString()).toBe("%PDF");

  // restaura o original
  await page.getByRole("button", { name: "Restaurar original" }).click();
  await page.getByRole("dialog", { name: "Restaurar o currículo original?" }).getByRole("button", { name: "Restaurar", exact: true }).click();
  await expect(page.getByText("Currículo original restaurado.")).toBeVisible();
  await expect(page.getByLabel("Subtítulo (foco da vaga)")).toHaveValue("Engenheiro de Dados");

  // status
  await page.getByRole("combobox").first().selectOption("Entrevista");
  await page.waitForTimeout(500);
  await page.reload();
  await expect(page.getByRole("combobox").first()).toHaveValue("Entrevista");

  // perfil
  // the account's only profile, from the account row of the menu square: nothing to create or delete
  await page.getByRole("link", { name: "Meu perfil" }).click();
  await expect(page).toHaveURL(/\/perfil$/);
  await expect(page.getByRole("heading", { name: "E2E" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Apagar" })).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Publicações do LinkedIn" })).toBeVisible();
  await page.locator("textarea[name=cargos]").fill("Engenheiro de Dados, Backend Python");
  // Meu Perfil em seções: o perfil antigo ("Nome | Pessoa Teste") abre já lido
  await expect(page.getByLabel("Nome", { exact: true })).toHaveValue("Pessoa Teste");
  await page.getByLabel("Resumo profissional").fill("Engenheiro de dados com Airflow.");
  await page.getByRole("button", { name: "+ Adicionar experiência" }).click();
  await page.getByLabel("Empresa", { exact: true }).fill("Empresa A");
  await page.getByLabel("Conquista 1", { exact: true }).fill("Reduzi o SLA de 12h para 11 min");
  // a barra de salvar de baixo acompanha a rolagem
  await page.getByRole("region", { name: "Salvar perfil" }).getByRole("button", { name: "Salvar" }).click();
  await expect(page.getByText("Perfil salvo.")).toBeVisible();
  await expect(page.locator("textarea[name=cargos]")).toHaveValue("Engenheiro de Dados, Backend Python");
  await page.reload();
  await expect(page.getByLabel("Resumo profissional")).toHaveValue("Engenheiro de dados com Airflow.");
  await expect(page.getByLabel("Conquista 1", { exact: true })).toHaveValue("Reduzi o SLA de 12h para 11 min");
  await page.getByText("Avançado: ver o texto que o robô lê").click();
  await expect(page.getByLabel("Texto que o robô lê")).toContainText("Experiência | Empresa: Empresa A");

  // pedido manual: validação e envio
  await page.getByRole("link", { name: "Vagas" }).click();
  await page.getByRole("link", { name: "+ Adicionar vaga" }).click();
  await expect(page.getByRole("heading", { name: "Adicionar vaga" })).toBeVisible();
  await page.waitForLoadState("networkidle"); // see minha-base.spec.ts: a submit right after navigating can be lost
  await page.getByRole("button", { name: "Enviar para o robô" }).click();
  await expect(page.getByText("Cole o link da vaga ou a descrição")).toBeVisible();
  await page.getByLabel("Link da vaga").fill("https://exemplo.com/vagas/123");
  await page.getByRole("button", { name: "Enviar para o robô" }).click();
  await expect(page.getByText("Vaga enviada.")).toBeVisible();
  await page.reload();
  await expect(page.getByText("https://exemplo.com/vagas/123")).toBeVisible();

  // site de carreira
  await page.getByRole("link", { name: "Sites de carreira" }).click();
  await expect(page.getByRole("heading", { name: "Sites de carreira" })).toBeVisible();
  await page.locator("input[name=empresa]").fill("Empresa Teste");
  // the seeded "Empresa Teste" page is listed; the same company again is refused
  await expect(page.getByText("exemplo.com/carreiras")).toBeVisible();
  await page.locator("input[name=url]").fill("https://exemplo.com/outra-pagina");
  await page.getByRole("button", { name: "Adicionar" }).click();
  await expect(page.getByText(/Já monitorada: Empresa Teste/)).toBeVisible();
  // internal addresses are refused before any request (SSRF guard); opening real pages is covered by unit tests
  await page.locator("input[name=empresa]").fill("Inexistente");
  await page.locator("input[name=url]").fill("http://127.0.0.1:9/vagas");
  await page.getByRole("button", { name: "Adicionar" }).click();
  await expect(page.getByText(/esse endereço não é permitido/)).toBeVisible();
});
