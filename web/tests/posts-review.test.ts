import { expect, it } from "vitest";
import { metricSummary } from "@/lib/posts/review";

it("the numbers in words: singular and plural, pt-BR thousands", () => {
  expect(metricSummary({ likes: 12, comments: 0, views: 1450 })).toBe("12 curtidas · 0 comentários · 1.450 visualizações");
  expect(metricSummary({ likes: 1, comments: 1, views: 1 })).toBe("1 curtida · 1 comentário · 1 visualização");
});
