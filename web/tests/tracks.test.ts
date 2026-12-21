import { describe, expect, it, vi } from "vitest";
import type { SupabaseClient } from "@supabase/supabase-js";
import { buildTrackRules, jobTrack, loadTrackRules, titleTrack, type TrackRows } from "@/lib/tracks";
import { FILTROS_PADRAO, filtrarVagas } from "@/lib/vagas";
import type { Vaga } from "@/lib/tipos";
import { DICTIONARY } from "./support/dictionary";

// a small, synthetic set of rules; the real ones are data, checked in tests/tracks.integration.test.ts
const ROWS: TrackRows = {
  tracks: [
    { id: "other", label: "Other", catalog_area: null, is_fallback: true },
    { id: "front", label: "Front", catalog_area: null, is_fallback: false },
    { id: "full", label: "Full", catalog_area: null, is_fallback: false },
    { id: "data", label: "Data", catalog_area: "engenharia_de_dados", is_fallback: false },
    { id: "bi", label: "BI", catalog_area: null, is_fallback: false },
    { id: "back", label: "Back", catalog_area: "backend", is_fallback: false },
    { id: "unused", label: "Unused", catalog_area: null, is_fallback: false },
  ],
  rules: [
    { track_id: "back", position: 70, kind: "title", exclusive: false, pattern: "back[\\s-]?end|developer|desenvolvedor" },
    { track_id: "other", position: 10, kind: "title", exclusive: true, pattern: "marketing" },
    { track_id: "full", position: 20, kind: "title", exclusive: false, pattern: "full[\\s-]?stack" },
    { track_id: "front", position: 30, kind: "title", exclusive: false, pattern: "front[\\s-]?end|\\breact\\b" },
    { track_id: "data", position: 40, kind: "title", exclusive: false, pattern: "engenh\\w* de dados" },
    { track_id: "bi", position: 900, kind: "generic", exclusive: false, pattern: "dados|\\bdata\\b" },
  ],
  promotions: [{ from_track_id: "front", to_track_id: "full", pattern: "\\bjava\\b|python" }],
  settings: [{ key: "tech_role_pattern", value: "developer" }],
};
const rules = buildTrackRules(ROWS);

describe("buildTrackRules", () => {
  it("lists the labels in rule order, then the tracks without rules, the fallback last", () => {
    expect(rules.labels).toEqual(["Full", "Front", "Data", "Back", "BI", "Unused", "Other"]);
    expect(rules.fallback).toBe("Other");
  });

  it("works without a fallback, a tech role setting or a known track id", () => {
    const bare = buildTrackRules({
      tracks: [],
      rules: [{ track_id: "ghost", position: 1, kind: "title", exclusive: true, pattern: "x" }],
      promotions: [],
      settings: [],
    });
    expect(bare.labels).toEqual(["ghost"]);
    expect(titleTrack("x developer", bare)).toBe("ghost");
    expect(jobTrack({ titulo: "nothing", requisitos: "" }, bare, DICTIONARY)).toBe("");
  });
});

describe("titleTrack", () => {
  it.each([
    ["Desenvolvedora Back-end Sênior", "Back"],
    ["Engenheiro(a) de Dados", "Data"],
    ["Fullstack Developer", "Full"],
    ["React Front-End", "Front"],
    ["Desenvolvedor React e Java", "Full"], // promoted: a back-end language next to a front-end framework
    ["AI Marketing Specialist", "Other"], // exclusive
    ["Marketing Developer", "Back"], // a tech role beats the exclusive rule
    ["Backend (foco em dados de marketing)", "Back"], // the title without its notes decides first
    ["Analista (Marketing)", "Other"], // ...the notes only when the rest matches nothing
    ["Gerente de Negócios", undefined],
  ])("%s -> %s", (title, track) => {
    expect(titleTrack(title, rules)).toBe(track);
  });
});

describe("jobTrack", () => {
  it("a vague title takes the area most of its stack belongs to, with 2 terms or more", () => {
    expect(jobTrack({ titulo: "Especialista I", requisitos: "Airflow, Spark, dbt e Databricks" }, rules, DICTIONARY)).toBe("Data");
    expect(jobTrack({ titulo: "Especialista I", requisitos: "Airflow" }, rules, DICTIONARY)).toBe("Other");
    // a title rule decides before the stack
    expect(jobTrack({ titulo: "Engenheiro de Dados", requisitos: "Java, Spring Boot" }, rules, DICTIONARY)).toBe("Data");
    // two areas vote: the one with more terms wins
    expect(jobTrack({ titulo: "Especialista I", requisitos: "Airflow, Spark, dbt, Databricks, arquitetura hexagonal" }, rules, DICTIONARY)).toBe("Data");
    // a job saved without title or requirements still gets a track
    expect(jobTrack({ titulo: null, requisitos: null } as unknown as Parameters<typeof jobTrack>[0], rules, DICTIONARY)).toBe("Other");
  });

  it("then the generic rules, then the fallback", () => {
    expect(jobTrack({ titulo: "Especialista de Dados", requisitos: "comunicação" }, rules, DICTIONARY)).toBe("BI");
    expect(jobTrack({ titulo: null as unknown as string, requisitos: null as unknown as string }, rules, DICTIONARY)).toBe("Other");
  });
});

describe("loadTrackRules", () => {
  const client = (fail?: string) =>
    ({
      from: (table: string) => ({
        select: vi.fn(async () => {
          if (table === fail) return { data: null, error: { message: "denied" } };
          const key = { tracks: "tracks", track_rules: "rules", track_promotions: "promotions", track_settings: "settings" }[table] as keyof TrackRows;
          return { data: ROWS[key], error: null };
        }),
      }),
    }) as unknown as SupabaseClient;

  it("builds the rules from the four tables", async () => {
    expect((await loadTrackRules(client())).labels).toEqual(rules.labels);
  });

  it("fails loudly when a table cannot be read", async () => {
    await expect(loadTrackRules(client("track_rules"))).rejects.toThrow("track rules: denied");
  });
});

describe("filters", () => {
  const v = (id: number, empresa: string, track = "") => ({ id, empresa, titulo: "Dev", status: "Nova", track }) as Vaga;
  const vagas = [v(1, "Itaú", "Back"), v(2, "Nubank", "Data"), v(3, "")];

  it("shows only the picked companies, or hides them", () => {
    expect(filtrarVagas(vagas, { ...FILTROS_PADRAO, empresas: ["Itaú"], empresasModo: "so" }).map((x) => x.id)).toEqual([1]);
    expect(filtrarVagas(vagas, { ...FILTROS_PADRAO, empresas: ["Itaú", "Não informada"], empresasModo: "sem" }).map((x) => x.id)).toEqual([2]);
  });

  it("filters by the computed track", () => {
    expect(filtrarVagas(vagas, { ...FILTROS_PADRAO, frente: ["Data"] }).map((x) => x.id)).toEqual([2]);
  });
});
