import { defineConfig } from "@playwright/test";

// Ponta a ponta contra o Supabase local (npx supabase start) e o site em modo de produção.
export default defineConfig({
  testDir: "e2e",
  timeout: 90_000,
  // a hung suite stops here instead of running for the job's whole time limit
  globalTimeout: 15 * 60_000,
  workers: 1,
  // one retry on CI while issue #37 (form stays on "Enviando…") is open: a retried test is reported as flaky, not hidden
  retries: process.env.CI ? 1 : 0,
  // server actions answer in under 1 s locally; on the CI runner (2 vCPUs shared with the Supabase containers, the
  // Next server and Chromium) some took over the default 5 s, so the CI waits up to 15 s for a result to show
  expect: { timeout: process.env.CI ? 15_000 : 5_000 },
  // an element that never shows fails a click in 15 s, not after the whole test timeout (300 s in the layout sweep)
  use: {
    baseURL: "http://127.0.0.1:3000",
    acceptDownloads: true,
    actionTimeout: 15_000,
    navigationTimeout: 30_000,
    // a failing test keeps its trace (network timeline, DOM, console) in the CI artifact: open with `npx playwright show-trace`
    trace: "retain-on-failure",
  },
  webServer: {
    command: "npx next start -p 3000 -H 127.0.0.1",
    url: "http://127.0.0.1:3000/login",
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
  },
});
