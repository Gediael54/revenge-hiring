import { defineConfig } from "@playwright/test";

// Ponta a ponta contra o Supabase local (npx supabase start) e o site em modo de produção.
export default defineConfig({
  testDir: "e2e",
  timeout: 90_000,
  workers: 1,
  use: { baseURL: "http://127.0.0.1:3000", acceptDownloads: true },
  webServer: {
    command: "npx next start -p 3000 -H 127.0.0.1",
    url: "http://127.0.0.1:3000/login",
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
  },
});
