import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// Contrast and other WCAG checks on every screen. Logs in with a session made by the local Supabase admin API.
const SUPABASE = "http://127.0.0.1:54321";

// a link prefetch that never settles (/publicacoes is built on another branch) must not hang the checks
const settled = (page: Page) => page.waitForLoadState("networkidle", { timeout: 10_000 }).catch(() => undefined);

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
  await settled(page);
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
  for (const path of ["/", "/perfis", "/perfis/aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa", "/perfis/aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa/base", "/adicionar", "/sites"]) {
    await check(page, path);
  }
  const first = await page.goto("/").then(() => page.locator("main a[href^='/vagas/']").first().getAttribute("href"));
  await check(page, first!);
});

// Decorations ([data-decoracao]) must never sit behind text, buttons or fields, at any window size.
async function noOverlap(page: Page, path: string) {
  for (const [width, height] of [[1440, 900], [1280, 680], [1024, 560]]) {
    await page.setViewportSize({ width, height });
    await page.goto(path);
    await settled(page);
    const hits = await page.evaluate(() => {
      const decor = [...document.querySelectorAll("[data-decoracao]")].map((d) => d.getBoundingClientRect());
      const content = [...document.querySelectorAll("a, button, input, select, textarea, h1, h2, p, label, nav, form")].filter(
        (el) => !el.closest("[data-decoracao]") && el.getBoundingClientRect().height > 0,
      );
      const out: string[] = [];
      for (const el of content) {
        const r = el.getBoundingClientRect();
        for (const d of decor) {
          const x = Math.min(r.right, d.right) - Math.max(r.left, d.left);
          const y = Math.min(r.bottom, d.bottom) - Math.max(r.top, d.top);
          if (x > 1 && y > 1) out.push(`${el.tagName.toLowerCase()} "${(el.textContent ?? "").trim().slice(0, 30)}"`);
        }
      }
      return out;
    });
    expect(hits, `${path} at ${width}x${height}: decoration behind ${hits.join(", ")}`).toEqual([]);
  }
}

test("login illustration never covers the text", async ({ page }) => {
  await noOverlap(page, "/login");
});

test("decorations never cover the menu square or the page", async ({ page }) => {
  test.skip(!process.env.SUPABASE_SERVICE_ROLE_KEY || !process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY, "needs local Supabase keys");
  await loggedIn(page);
  await noOverlap(page, "/");
});
