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
    coverage: {
      provider: "v8",
      // regras e componentes; páginas e server actions são cobertas pelo e2e (Playwright)
      include: ["lib/**", "components/AccountMenu.tsx", "components/ListaVagas.tsx", "components/SeletorPerfil.tsx", "components/HelpTip.tsx", "components/EditorMeuPerfil.tsx", "components/PecasEditor.tsx"],
      exclude: ["lib/supabase/**"],
      thresholds: { lines: 90, functions: 90, branches: 85, statements: 90 },
    },
  },
});
