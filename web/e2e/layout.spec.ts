import { expect, test, type Page } from "@playwright/test";

// Layout sweep: every screen, at phone/tablet/laptop/desktop sizes, plus the states that open things on top
// (help card, benefits list, filters on small screens, mobile menu). Fails on:
//  - horizontal scroll (page wider than the window)
//  - something sticking out of the window sideways
//  - text cut inside its own box (button, label, select, tag)
//  - text, buttons or fields lying on top of each other
const SUPABASE = "http://127.0.0.1:54321";
const SIZES = [
  [360, 740],
  [390, 844],
  [768, 1024],
  [1024, 560],
  [1280, 720],
  [1440, 900],
  [1920, 1080],
] as const;

async function loggedIn(page: Page) {
  const service = process.env.SUPABASE_SERVICE_ROLE_KEY!;
  const anon = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!;
  const link = await (
    await fetch(`${SUPABASE}/auth/v1/admin/generate_link`, {
      method: "POST",
      headers: {
        apikey: service,
        Authorization: `Bearer ${service}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ type: "magiclink", email: "e2e@teste.local" }),
    })
  ).json();
  const session = await (
    await fetch(`${SUPABASE}/auth/v1/verify`, {
      method: "POST",
      headers: { apikey: anon, "Content-Type": "application/json" },
      body: JSON.stringify({
        type: "magiclink",
        token_hash: link.hashed_token,
      }),
    })
  ).json();
  await page
    .context()
    .addCookies([
      {
        name: "sb-127-auth-token",
        value:
          "base64-" +
          Buffer.from(JSON.stringify(session)).toString("base64url"),
        domain: "127.0.0.1",
        path: "/",
      },
    ]);
}

/** Runs in the page; returns one line per problem. */
function findProblems(): string[] {
  const W = window.innerWidth;
  const out: string[] = [];
  const name = (el: Element) => {
    const text = (el.textContent ?? "")
      .trim()
      .replace(/\s+/g, " ")
      .slice(0, 28);
    const label = el.getAttribute("aria-label");
    return `${el.tagName.toLowerCase()}${label ? `[${label}]` : ""}${text ? ` "${text}"` : ""}`;
  };
  // ignore what is not really on screen: hidden, closed drawer, screen-reader-only, decorations, Next dev badge
  const shown = (el: Element) => {
    if (
      el.closest(
        "[data-decoracao], [aria-hidden='true'], nextjs-portal, .sr-only, .-translate-x-full",
      )
    )
      return false;
    // what is inside a closed <details> (other than its summary) is not shown, even if the browser still lays it out
    const closed = el.closest("details:not([open])");
    if (closed && !el.closest("summary")) return false;
    const s = getComputedStyle(el);
    if (s.visibility === "hidden" || s.display === "none") return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };

  if (document.documentElement.scrollWidth > W + 1)
    out.push(
      `page scrolls sideways: ${document.documentElement.scrollWidth}px in a ${W}px window`,
    );

  const controls = [
    ...document.querySelectorAll(
      "button, a, input, select, textarea, summary, label, .etiqueta, h1, h2, h3",
    ),
  ].filter(shown);
  for (const el of controls) {
    const r = el.getBoundingClientRect();
    if (r.right > W + 1 || r.left < -1)
      out.push(
        `${name(el)} sticks out of the window (${Math.round(r.left)}–${Math.round(r.right)} of ${W})`,
      );
    // text cut inside its box (only when the box hides overflow and is not an ellipsis on purpose)
    const s = getComputedStyle(el);
    const clips = s.overflow !== "visible" || s.overflowX !== "visible";
    if (
      clips &&
      s.textOverflow !== "ellipsis" &&
      !["INPUT", "TEXTAREA", "SELECT"].includes(el.tagName) &&
      el.scrollWidth > el.clientWidth + 2
    )
      out.push(
        `${name(el)} text is cut (${el.scrollWidth}px of text in ${el.clientWidth}px)`,
      );
  }

  // text lines (one rect per line of each text node) and controls must not lie on each other
  type Box = { el: Element; r: DOMRect; kind: "text" | "control" };
  // the part of a box really visible: cut by every scrolling/clipping ancestor (a list that scrolls inside its box)
  const visible = (el: Node, r: DOMRect): DOMRect | null => {
    let { left, top, right, bottom } = r;
    for (
      let p = el.parentElement;
      p && p !== document.body;
      p = p.parentElement
    ) {
      const s = getComputedStyle(p);
      if (
        s.overflow === "visible" &&
        s.overflowX === "visible" &&
        s.overflowY === "visible"
      )
        continue;
      const c = p.getBoundingClientRect();
      left = Math.max(left, c.left);
      top = Math.max(top, c.top);
      right = Math.min(right, c.right);
      bottom = Math.min(bottom, c.bottom);
    }
    return right - left > 1 && bottom - top > 1
      ? new DOMRect(left, top, right - left, bottom - top)
      : null;
  };
  const boxes: Box[] = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  for (let n = walker.nextNode(); n; n = walker.nextNode()) {
    if (!n.textContent?.trim() || !n.parentElement || !shown(n.parentElement))
      continue;
    if (n.parentElement.closest("option, script, style, select")) continue;
    const range = document.createRange();
    range.selectNodeContents(n);
    for (const raw of range.getClientRects()) {
      const r = visible(n, raw); // from the text node up: its own element clips it too (truncate)
      if (r) boxes.push({ el: n.parentElement, r, kind: "text" });
    }
  }
  for (const el of [
    ...document.querySelectorAll("button, input, select, textarea, a.botao"),
  ].filter(shown)) {
    const r = visible(el, el.getBoundingClientRect());
    if (r) boxes.push({ el, r, kind: "control" });
  }

  // floating cards, drawers and bars that stay put while the page scrolls under them are layers of their own
  const layer = (el: Element): Element => {
    for (
      let p: Element | null = el;
      p && p !== document.body;
      p = p.parentElement
    ) {
      if (p.matches("[role='dialog'], dialog, #barra-lateral")) return p;
      const pos = getComputedStyle(p).position;
      if (pos === "fixed" || pos === "sticky") return p;
    }
    return document.body;
  };
  const seen = new Set<string>();
  for (let i = 0; i < boxes.length; i++) {
    for (let j = i + 1; j < boxes.length; j++) {
      const a = boxes[i],
        b = boxes[j];
      if (a.el === b.el || a.el.contains(b.el) || b.el.contains(a.el)) continue;
      // a floating card or open drawer is meant to sit on top of the page
      if (layer(a.el) !== layer(b.el)) continue;
      const x = Math.min(a.r.right, b.r.right) - Math.max(a.r.left, b.r.left);
      const y = Math.min(a.r.bottom, b.r.bottom) - Math.max(a.r.top, b.r.top);
      if (x > 2 && y > 2) {
        const key = [name(a.el), name(b.el)].sort().join(" / ");
        if (!seen.has(key)) out.push(`overlap: ${key}`);
        seen.add(key);
      }
    }
  }
  return out;
}

async function sweep(page: Page, label: string) {
  await page.waitForLoadState("networkidle");
  await page.waitForTimeout(900); // cards fade in
  const problems = await page.evaluate(findProblems);
  expect(problems, `${label}\n${problems.join("\n")}`).toEqual([]);
}

for (const [width, height] of SIZES) {
  test(`login at ${width}x${height}`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await page.goto("/login");
    await sweep(page, `/login ${width}x${height}`);
  });

  test(`signed-in screens at ${width}x${height}`, async ({ page }) => {
    test.skip(
      !process.env.SUPABASE_SERVICE_ROLE_KEY ||
        !process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY,
      "needs local Supabase keys",
    );
    await page.setViewportSize({ width, height });
    await loggedIn(page);
    const where = (p: string) => `${p} ${width}x${height}`;
    for (const path of [
      "/",
      "/perfis",
      "/perfis/aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa",
      "/perfis/aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa/base",
      "/adicionar",
      "/sites",
    ]) {
      await page.goto(path);
      await sweep(page, where(path));
    }
    await page.goto("/");
    const job = await page
      .locator("main a[href^='/vagas/']")
      .first()
      .getAttribute("href");
    await page.goto(job!);
    await sweep(page, where(job!));

    // things that open on top
    await page.goto("/");
    const toggle = page.getByRole("button", { name: /Filtros/ });
    if (width < 1024) {
      await toggle.click();
      await sweep(page, where("/ filters open"));
    }
    await page.getByRole("button", { name: "Ajuda: Como buscar" }).click();
    await sweep(page, where("/ help card open"));
    await page.keyboard.press("Escape");
    await page.locator("summary", { hasText: "benefícios" }).click();
    await sweep(page, where("/ benefits open"));
    if (width < 768) {
      await page.getByRole("button", { name: /Menu/ }).click();
      await page.waitForTimeout(300);
      await sweep(page, where("/ mobile menu open"));
    }
  });
}
