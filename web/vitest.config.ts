import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  resolve: { alias: { "@": fileURLToPath(new URL(".", import.meta.url)) } },
  test: {
    environment: "jsdom",
    globals: true, // o Testing Library limpa o DOM entre testes quando acha afterEach global
    include: ["tests/**/*.test.{ts,tsx}"],
    // component tests render whole forms; on a busy CI runner 5 s is too tight
    testTimeout: 20_000,
    coverage: {
      provider: "v8",
      // regras e componentes; páginas e server actions são cobertas pelo e2e (Playwright)
      include: ["lib/**", "components/**"],
      exclude: ["lib/supabase/**"],
      thresholds: { lines: 100, functions: 100, branches: 100, statements: 100 },
    },
  },
});
