import { defineConfig } from "@playwright/test";

// Ponta a ponta contra o Supabase local (npx supabase start) e o site em modo de produção.
export default defineConfig({
  testDir: "e2e",
  timeout: 90_000,
  // a hung suite stops here instead of running for the job's whole time limit
  globalTimeout: 15 * 60_000,
  workers: 1,
  // an element that never shows fails a click in 15 s, not after the whole test timeout (300 s in the layout sweep)
  use: { baseURL: "http://127.0.0.1:3000", acceptDownloads: true, actionTimeout: 15_000, navigationTimeout: 30_000 },
  webServer: {
    command: "npx next start -p 3000 -H 127.0.0.1",
    url: "http://127.0.0.1:3000/login",
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
  },
});
