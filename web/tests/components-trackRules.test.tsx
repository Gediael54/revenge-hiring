import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { TrackRulesCheck, TrackRulesDraft } from "@/lib/trackRules";

const checkTrackRules = vi.fn();
const saveTrackRules = vi.fn();
vi.mock("@/app/acoes", () => ({
  checkTrackRules: (...a: unknown[]) => checkTrackRules(...a),
  saveTrackRules: (...a: unknown[]) => saveTrackRules(...a),
}));

import TrackRules from "@/components/TrackRules";
import * as edit from "@/lib/trackRules";

const DRAFT: TrackRulesDraft = {
  tracks: [
    { id: "back", label: "Backend", is_fallback: false },
    { id: "full", label: "Full Stack", is_fallback: false },
    { id: "other", label: "Outras", is_fallback: true },
  ],
  rules: [
    { track_id: "full", kind: "title", exclusive: false, pattern: "full" },
    { track_id: "back", kind: "title", exclusive: false, pattern: "java" },
    { track_id: "back", kind: "generic", exclusive: false, pattern: "dev" },
  ],
  neighbors: [{ track_id: "full", neighbor_id: "back", closeness: "serves" }],
  promotions: [{ from_track_id: "back", to_track_id: "full", pattern: "react" }],
  tech_role_pattern: "developer",
  related_penalty: 15,
};
const result = (extra: Partial<TrackRulesCheck> = {}): TrackRulesCheck => ({ compared: 10, changed: 0, changes: [], title_track: null, ...extra });

const button = (name: string | RegExp) => screen.getByRole("button", { name, hidden: true }) as HTMLButtonElement;
const press = (name: string | RegExp) => act(async () => fireEvent.click(button(name)));
const field = (name: string | RegExp) => screen.getByLabelText(name) as HTMLInputElement;
const type = (name: string | RegExp, value: string) => fireEvent.change(field(name), { target: { value } });
const card = (name: string) => within(screen.getAllByText(name, { selector: "summary" })[0].closest("details")!);
/** The draft the screen sends when it is checked. */
async function sent(): Promise<TrackRulesDraft> {
  checkTrackRules.mockResolvedValueOnce({ check: result() });
  await press("Conferir");
  return checkTrackRules.mock.lastCall![0];
}

beforeEach(() => {
  checkTrackRules.mockReset();
  saveTrackRules.mockReset();
  render(<TrackRules version="v1" draft={DRAFT} />);
});

describe("TrackRules", () => {
  it("saves only a changed and checked draft, and goes on from the version saved", async () => {
    expect(button("Salvar regras").disabled).toBe(true);
    await sent();
    expect(button("Salvar regras").disabled).toBe(true); // nothing changed
    type("Expressão da regra 1, Full Stack", "full|stack");
    expect(screen.getByText(/Há alterações não salvas/)).toBeTruthy();
    expect(button("Salvar regras").disabled).toBe(true);
    const draft = await sent();
    expect(draft.rules[0].pattern).toBe("full|stack");

    saveTrackRules.mockRejectedValueOnce(new Error("offline"));
    await press("Salvar regras");
    expect(screen.getByRole("alert").textContent).toContain("Não foi possível enviar");
    saveTrackRules.mockResolvedValueOnce({ ok: "Regras salvas.", version: "v2" });
    await press("Salvar regras");
    expect(saveTrackRules).toHaveBeenLastCalledWith("v1", draft);
    expect(screen.getByRole("status").textContent).toContain("Regras salvas.");
    expect(button("Salvar regras").disabled).toBe(true);

    type(/Pontos que uma vaga/, "20.7");
    await sent();
    saveTrackRules.mockResolvedValueOnce({ erro: "As regras mudaram." });
    await press("Salvar regras");
    expect(saveTrackRules.mock.lastCall![0]).toBe("v2");
    expect(saveTrackRules.mock.lastCall![1].related_penalty).toBe(20);
    expect(screen.getByRole("alert").textContent).toContain("As regras mudaram.");
  });

  it("shows what a check found", async () => {
    type(/Testar um título/, "Dev Java");
    const changes = Array.from({ length: 7 }, (_, i) => ({ title: `Vaga ${i}`, company: i ? "" : "Acme", before: "Backend", after: "Full Stack" }));
    let finish!: (r: unknown) => void;
    checkTrackRules.mockImplementationOnce(() => new Promise((r) => (finish = r)));
    await press("Conferir");
    expect(button("Aguarde…").disabled).toBe(true);
    await act(async () => finish({ check: result({ changed: 9, changes, title_track: "Backend" }) }));
    expect(checkTrackRules).toHaveBeenCalledWith(DRAFT, "Dev Java");
    expect(screen.getByText(/O título testado vai para/).textContent).toContain("Backend");
    expect(screen.getByText(/9 das 10 vagas/)).toBeTruthy();
    expect(screen.getByText("Vaga 0").closest("li")!.textContent).toBe("Vaga 0 (Acme): Backend → Full Stack");
    expect(screen.queryByText("Vaga 6")).toBeNull();
    await press("Mostrar mais");
    expect(screen.getByText("Vaga 6")).toBeTruthy();
    expect(screen.getByText("Mostrando as 7 primeiras.")).toBeTruthy();

    await sent();
    expect(screen.getByText(/Nenhuma das 10 vagas/)).toBeTruthy();
    checkTrackRules.mockResolvedValueOnce({ erro: "A regra de Backend está vazia." });
    await press("Conferir");
    expect(screen.getByRole("alert").textContent).toContain("está vazia");
    checkTrackRules.mockRejectedValueOnce(new Error("offline"));
    await press("Conferir");
    expect(screen.getByRole("alert").textContent).toContain("Não foi possível enviar");
  });

  it("moves, marks, removes and adds rules, the generic ones always last", async () => {
    expect(button("Subir a regra 1, Full Stack").disabled).toBe(true);
    expect(button("Descer a regra 2, Backend").disabled).toBe(true); // the next one is generic
    expect(button("Subir a regra 3, Backend").disabled).toBe(true);
    await press("Descer a regra 1, Full Stack");
    await press("Subir a regra 2, Full Stack");
    fireEvent.click(screen.getAllByLabelText("Exclui as outras áreas")[1]);
    fireEvent.click(card("Outras").getByText("Adicionar regra"));
    await press("Remover a regra 1, Full Stack");
    expect((await sent()).rules).toEqual([
      { track_id: "back", kind: "title", exclusive: true, pattern: "java" },
      { track_id: "other", kind: "title", exclusive: false, pattern: "" },
      { track_id: "back", kind: "generic", exclusive: false, pattern: "dev" },
    ]);
  });

  it("edits the areas and what links them", async () => {
    expect(card("Outras").queryByText("Remover área")).toBeNull();
    fireEvent.click(card("Full Stack").getByLabelText("Backend: atende"));
    fireEvent.click(card("Backend").getByLabelText("Outras: não liga"));
    type("Expressão da troca de Backend para Full Stack", "react|vue");
    fireEvent.click(card("Backend").getByLabelText("Passar de Backend para Outras"));
    type(/Cargos de tecnologia/, "dev");
    type("Nova área", " Jogos ");
    fireEvent.submit(field("Nova área").closest("form")!);
    expect(field("Nova área").value).toBe("");
    fireEvent.change(card("Outras").getByLabelText("Nome da área"), { target: { value: "Demais" } });
    const draft = await sent();
    expect(draft.neighbors).toEqual([
      { track_id: "full", neighbor_id: "back", closeness: "related" },
      { track_id: "back", neighbor_id: "other", closeness: "serves" },
    ]);
    expect(draft.promotions).toEqual([
      { from_track_id: "back", to_track_id: "full", pattern: "react|vue" },
      { from_track_id: "back", to_track_id: "other", pattern: "" },
    ]);
    expect(draft.tech_role_pattern).toBe("dev");
    expect(draft.tracks.map((t) => [t.id, t.label])).toEqual([["back", "Backend"], ["full", "Full Stack"], ["other", "Demais"], ["track_4", "Jogos"]]);

    await press("Remover a troca de Backend para Demais");
    HTMLDialogElement.prototype.showModal ??= () => undefined;
    HTMLDialogElement.prototype.close ??= () => undefined;
    fireEvent.click(card("Full Stack").getAllByText("Remover")[0]);
    const left = await sent();
    expect(left.tracks.map((t) => t.id)).toEqual(["back", "other", "track_4"]);
    expect(left.rules.map((r) => r.track_id)).toEqual(["back", "back"]);
    expect([left.neighbors.length, left.promotions.length]).toEqual([1, 0]);
  });
});

describe("the edits of a draft", () => {
  it("unlinks a near area on the next click, adds the first rule and never repeats an id", () => {
    const near = { ...DRAFT, neighbors: [{ track_id: "full", neighbor_id: "back", closeness: "related" as const }] };
    expect(edit.cycleNeighbor(near, "full", "back").neighbors).toEqual([]);
    expect(edit.addRule({ ...DRAFT, rules: [] }, "back").rules).toHaveLength(1);
    const twice = edit.removeTrack(edit.addTrack(edit.addTrack(DRAFT, "A"), "B"), "track_4");
    expect(edit.addTrack(twice, "C").tracks.at(-1)!.id).toBe("track_6");
  });
});
