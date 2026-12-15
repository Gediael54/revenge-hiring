import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// Contrast and other WCAG checks on every screen. Logs in with a session made by the local Supabase admin API.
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

async function check(page: Page, path: string) {
  await page.goto(path);
  await page.waitForLoadState("networkidle");
  const result = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).disableRules(["region"]).analyze();
  const problems = result.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).slice(0, 3).join(" | ")}`);
  expect(problems, `${path}\n${problems.join("\n")}`).toEqual([]);
}

test("login screen has no accessibility or contrast problems", async ({ page }) => {
  await check(page, "/login");
});

test("logged-in screens have no accessibility or contrast problems", async ({ page }) => {
  test.skip(!process.env.SUPABASE_SERVICE_ROLE_KEY || !process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY, "needs local Supabase keys");
  await loggedIn(page);
  for (const path of ["/", "/perfis", "/perfis/aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa", "/adicionar", "/sites"]) {
    await check(page, path);
  }
  const first = await page.goto("/").then(() => page.locator("main a[href^='/vagas/']").first().getAttribute("href"));
  await check(page, first!);
});
