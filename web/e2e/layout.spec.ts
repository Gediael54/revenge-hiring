import { mkdirSync } from "node:fs";
import { expect, test, type Page } from "@playwright/test";

// Layout sweep: every screen at the sizes that count (docs/ui-rules.md: phone, laptop, Full HD, ultrawide), plus the
// states that open things (help card, a filter's list, "Todos os filtros", the phone's bottom sheet and menu). Fails on:
//  - horizontal scroll (page wider than the window)
//  - something sticking out of the window sideways
//  - text cut inside its own box (button, label, select, tag)
//  - text, buttons or fields lying on top of each other
//  - a box with its own scrollbar (overflow auto/scroll and more content than room): the page scrolls, nothing else
//  - a button, link or field nobody can reach: covered by something else, or cut off, at every scroll position of
//    the page and of any box that scrolls (checked by clicking its middle: elementFromPoint)
// With SCREENSHOTS=1 it also saves a full-page picture of every screen and state (npm run visual builds a gallery).
const SUPABASE = "http://127.0.0.1:54321";
const SIZES = [
  [390, 844],
  [1280, 720],
  [1440, 900],
  [1920, 1080],
  [3440, 1440],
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

  // one scroll only, the page's: no element scrolls on its own (docs/ui-rules.md, rule 1)
  for (const el of document.querySelectorAll("body *")) {
    if (!shown(el)) continue;
    // the one exception: the "Todos os filtros" panel scrolls its filters (marked data-own-scroll)
    if (el.closest("[data-own-scroll]")) continue;
    const s = getComputedStyle(el);
    const y = /(auto|scroll)/.test(s.overflowY) && el.scrollHeight > el.clientHeight + 1;
    const x = /(auto|scroll)/.test(s.overflowX) && el.scrollWidth > el.clientWidth + 1;
    if (x || y) out.push(`${name(el)} has its own scrollbar (${x ? `${el.scrollWidth}px of content in ${el.clientWidth}px wide` : `${el.scrollHeight}px of content in ${el.clientHeight}px tall`})`);
  }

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
  const layers = new Map<Element, Element>(); // once per element: many pairs share an element
  const layer = (el: Element): Element => {
    if (layers.has(el)) return layers.get(el)!;
    let found: Element = document.body;
    for (let p: Element | null = el; p && p !== document.body; p = p.parentElement) {
      const pos = getComputedStyle(p).position;
      if (p.matches("[role='dialog'], dialog") || pos === "fixed" || pos === "sticky") {
        found = p;
        break;
      }
    }
    layers.set(el, found);
    return found;
  };
  const seen = new Set<string>();
  // sweep line instead of every pair (issue #11): sorted by top, the boxes that can touch box i come right after it,
  // and the first one that starts below its bottom ends the search; a long page goes from O(n²) to about O(n log n)
  boxes.sort((p, q) => p.r.top - q.r.top);
  for (let i = 0; i < boxes.length; i++) {
    for (let j = i + 1; j < boxes.length; j++) {
      const a = boxes[i],
        b = boxes[j];
      if (b.r.top > a.r.bottom) break;
      // side by side cannot overlap: skip the costly checks
      if (a.r.right < b.r.left || b.r.right < a.r.left) continue;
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


/** Runs in the page; one line per control that cannot be seen and clicked at any scroll position. */
function findUnreachable(): string[] {
  const name = (el: Element) => {
    const text = (el.textContent ?? "").trim().replace(/\s+/g, " ").slice(0, 28);
    const label = el.getAttribute("aria-label") ?? el.getAttribute("placeholder");
    return `${el.tagName.toLowerCase()}${label ? `[${label}]` : ""}${text ? ` "${text}"` : ""}`;
  };
  const shown = (el: Element) => {
    if (el.closest("[data-decoracao], [aria-hidden='true'], nextjs-portal, .sr-only, .-translate-x-full")) return false;
    const closed = el.closest("details:not([open])");
    if (closed && !el.closest("summary")) return false;
    const s = getComputedStyle(el);
    if (s.visibility === "hidden" || s.display === "none" || Number(s.opacity) === 0) return false;
    const r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  };
  const scrolls = (el: Element) => {
    const s = getComputedStyle(el);
    return /(auto|scroll)/.test(s.overflowY) && el.scrollHeight > el.clientHeight + 1;
  };
  // the part of the box on screen: cut by the window and by every clipping ancestor
  const onScreen = (el: Element): DOMRect | null => {
    const r = el.getBoundingClientRect();
    let [left, top, right, bottom] = [Math.max(r.left, 0), Math.max(r.top, 0), Math.min(r.right, innerWidth), Math.min(r.bottom, innerHeight)];
    for (let p = el.parentElement; p && p !== document.body; p = p.parentElement) {
      const s = getComputedStyle(p);
      if (s.overflow === "visible" && s.overflowX === "visible" && s.overflowY === "visible") continue;
      const c = p.getBoundingClientRect();
      [left, top, right, bottom] = [Math.max(left, c.left), Math.max(top, c.top), Math.min(right, c.right), Math.min(bottom, c.bottom)];
    }
    return right - left > 2 && bottom - top > 2 ? new DOMRect(left, top, right - left, bottom - top) : null;
  };
  const opened = (el: Element): Element | null => {
    const layer = el.closest("[role='dialog'], dialog[open], [role='tooltip']");
    if (layer) return layer;
    // a full-screen backdrop (the dimmed page behind a phone sheet)
    for (let p: Element | null = el; p && p !== document.body; p = p.parentElement) {
      const r = p.getBoundingClientRect();
      if (getComputedStyle(p).position === "fixed" && r.width * r.height >= innerWidth * innerHeight * 0.9) return p;
    }
    return null;
  };
  const controls = [
    ...document.querySelectorAll("button, a[href], input:not([type='hidden']), select, textarea, summary"),
  ].filter(shown);
  const reached = new Set<Element>();
  const coveredBy = new Map<Element, Element>();
  const check = () => {
    for (const el of controls) {
      if (reached.has(el)) continue;
      const v = onScreen(el);
      if (!v) continue;
      const hit = document.elementFromPoint(v.left + v.width / 2, v.top + v.height / 2);
      const label = hit?.closest("label");
      if (hit && (hit === el || el.contains(hit) || (label && (label.contains(el) || (el as HTMLInputElement).labels?.[0] === label))))
        reached.add(el);
      // under a layer opened on purpose (help card, dialog, the dimmed backdrop of the phone menu): not a defect
      else if (hit && opened(hit) && !opened(hit)!.contains(el)) reached.add(el);
      else if (hit) coveredBy.set(el, hit);
    }
  };
  // every scroll position of the page, then of each box that scrolls on its own (none should: see the scrollbar check)
  const scrollers = [document.scrollingElement!, ...[...document.querySelectorAll("body *")].filter((el) => shown(el) && scrolls(el))];
  for (const sc of scrollers) {
    const start = sc.scrollTop;
    const pageStart = scrollY;
    // an inner list is scrolled where it sits: the page first brings it on screen
    if (sc !== document.scrollingElement) sc.scrollIntoView({ block: "nearest", behavior: "instant" as ScrollBehavior });
    const step = Math.max(sc === document.scrollingElement ? innerHeight * 0.6 : sc.clientHeight * 0.6, 40);
    for (let y = 0; ; y += step) {
      sc.scrollTo({ top: y, behavior: "instant" as ScrollBehavior });
      check();
      if (y >= sc.scrollHeight - sc.clientHeight) break;
    }
    sc.scrollTo({ top: start, behavior: "instant" as ScrollBehavior });
    scrollTo({ top: pageStart, behavior: "instant" as ScrollBehavior });
  }
  return controls
    .filter((el) => !reached.has(el))
    .map((el) => (coveredBy.has(el) ? `${name(el)} is covered by ${name(coveredBy.get(el)!)}` : `${name(el)} can never be seen (cut off)`));
}

const SHOTS = "e2e-screens";

async function sweep(page: Page, label: string) {
  // the sweep checks the layout, not the network: a link prefetch that never settles (a route that only exists on
  // another branch, like /publicacoes) must not hang it
  await page.waitForLoadState("networkidle", { timeout: 10_000 }).catch(() => undefined);
  await page.waitForTimeout(900); // cards fade in
  if (process.env.SCREENSHOTS) {
    mkdirSync(SHOTS, { recursive: true });
    await page.screenshot({ path: `${SHOTS}/${label.replace(/[^\w.-]+/g, "_")}.png`, fullPage: true });
  }
  const problems = [...(await page.evaluate(findProblems)), ...(await page.evaluate(findUnreachable))];
  // soft: one run lists the problems of every screen, not only the first one
  expect.soft(problems, `${label}\n${problems.join("\n")}`).toEqual([]);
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
    test.setTimeout(300_000); // every screen and every open state, at one size
    await page.setViewportSize({ width, height });
    await loggedIn(page);
    const where = (p: string) => `${p} ${width}x${height}`;
    for (const path of [
      "/",
      "/perfil",
      "/perfil/base",
      "/perfil/traducoes",
      "/adicionar",
      "/sites",
      "/regras",
      "/tecnologias",
      "/publicacoes",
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

    // things that open: help in the flow, a filter's list, "Todos os filtros", the phone's sheet and menu
    await page.goto("/");
    await page.getByRole("button", { name: "Ajuda: Como buscar" }).click();
    await sweep(page, where("/ help card open"));
    await page.keyboard.press("Escape");
    if (width >= 768) {
      await page.getByRole("button", { name: "Stack", exact: true }).click();
      await sweep(page, where("/ stack list open"));
      // "Mostrar mais" exists only past 6 options: the small seed has fewer, the volume seed (semear-volume.sql) more
      const more = page.getByRole("button", { name: /^Mostrar mais/ });
      if (await more.count()) {
        await more.first().click();
        await sweep(page, where("/ stack list expanded"));
      }
      await page.keyboard.press("Escape");
      await page.getByRole("button", { name: "Modalidade", exact: true }).click();
      await page.getByRole("dialog", { name: "Modalidade" }).getByText("Remoto", { exact: true }).click();
      await page.getByRole("button", { name: /^Ver \d+ vagas?$/ }).click();
      await sweep(page, where("/ chips of the applied filters"));
    } else {
      await page.getByRole("button", { name: "Ordenar" }).click();
      await sweep(page, where("/ bottom sheet open"));
      await page.keyboard.press("Escape");
      await page.getByRole("button", { name: "☰ Menu" }).click();
      await sweep(page, where("/ phone menu open"));
      await page.getByRole("button", { name: "✕ Fechar" }).click();
    }
    await page.getByRole("button", { name: /^Todos os filtros/ }).click();
    await sweep(page, where("/ all filters open"));
  });
}

// the filter bar is sticky: an open filter list must stay under its pill while the page scrolls (it floated away)
test("an open filter list follows its pill when the page scrolls", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 700 });
  await loggedIn(page);
  await page.goto("/");
  // needs a list long enough for the bar to stick: run after semear-volume.sql (as CI does for this file)
  const pill = page.getByRole("button", { name: "Stack", exact: true });
  const gap = async () => {
    const p = (await pill.boundingBox())!;
    const l = (await page.getByRole("dialog", { name: "Stack" }).boundingBox())!;
    return l.y - (p.y + p.height);
  };
  await expect(pill).toBeVisible();
  const tall = await page.evaluate(() => document.documentElement.scrollHeight > 4 * window.innerHeight);
  test.skip(!tall, "the small seed: runs again after semear-volume.sql");
  await page.mouse.move(800, 400);
  await page.mouse.wheel(0, 1500);
  await expect.poll(() => page.evaluate(() => window.scrollY)).toBeGreaterThan(1000);
  // the bar is stuck at the top
  expect((await pill.boundingBox())!.y).toBeLessThan(60);
  await pill.click();
  expect(await gap()).toBeCloseTo(8, 0);
  await page.mouse.wheel(0, -600);
  await expect.poll(gap).toBeCloseTo(8, 0);
  await page.mouse.wheel(0, -2000);
  await expect.poll(() => page.evaluate(() => window.scrollY)).toBe(0);
  await expect.poll(gap).toBeCloseTo(8, 0);
});

// the checks themselves: a page with planted defects must be reported, a clean one must not
test("the sweep catches covered, cut off and overlapping things", async ({ page }) => {
  await page.setViewportSize({ width: 600, height: 400 });
  await page.setContent(`
    <main style="font:16px sans-serif">
      <button id="covered" style="position:absolute;left:10px;top:10px">Covered</button>
      <div style="position:absolute;left:0;top:0;width:200px;height:60px;background:#ccc">Cover</div>
      <div style="position:absolute;left:10px;top:100px;width:120px;height:30px;overflow:hidden">
        <span style="display:block;height:40px"></span><button>Cut off</button>
      </div>
      <p style="position:absolute;left:300px;top:100px;margin:0">First text</p>
      <p style="position:absolute;left:310px;top:104px;margin:0">Second text</p>
      <button style="position:absolute;left:300px;top:300px">Fine</button>
      <div id="scroller" style="position:absolute;left:400px;top:200px;width:100px;height:40px;overflow:auto"><p style="height:90px;margin:0">Long</p></div>
    </main>`);
  const problems = [...(await page.evaluate(findProblems)), ...(await page.evaluate(findUnreachable))].join("\n");
  expect(problems).toContain('button "Covered" is covered by div "Cover"');
  expect(problems).toContain('button "Cut off" can never be seen (cut off)');
  expect(problems).toMatch(/overlap: p "First text" \/ p "Second text"/);
  expect(problems).toMatch(/div "Long" has its own scrollbar \(90px of content in \d+px tall\)/);
  expect(problems).not.toContain("Fine");
});
