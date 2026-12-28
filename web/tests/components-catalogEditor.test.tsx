import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Catalog, CatalogCheck } from "@/lib/catalog";

const checkCatalog = vi.fn();
const saveCatalog = vi.fn();
vi.mock("@/app/acoes", () => ({
  checkCatalog: (...a: unknown[]) => checkCatalog(...a),
  saveCatalog: (...a: unknown[]) => saveCatalog(...a),
}));

import CatalogEditor from "@/components/CatalogEditor";
import * as edit from "@/lib/catalog";

const area = (id: string, label: string, track_group: string) => ({ id, label, description: "", track_group, resume_label_pt: label, resume_label_en: label });
const DRAFT: Catalog = {
  areas: [
    { ...area("back", "Backend", "Backend"), titles: ["Backend Developer"], keywords: ["Go", "Java"], search_terms: ["go developer"] },
    { ...area("data", "Dados", "Dados"), titles: ["Software Engineer, Data"], keywords: ["Airflow"], search_terms: [] },
  ],
  synonyms: [["go", "golang"]],
  implications: [{ skill: "airflow", implied: ["python", "etl"] }],
  case_sensitive: ["go"],
};
const result = (extra: Partial<CatalogCheck> = {}): CatalogCheck => ({ compared: 10, changed: 0, changes: [], ...extra });

const press = (name: string) => act(async () => fireEvent.click(screen.getByRole("button", { name })));
const type = (el: HTMLElement, value: string) => fireEvent.change(el, { target: { value } });
const card = (name: string) => within(screen.getAllByText(name, { selector: "summary" })[0].closest("details")!);
/** The draft the screen sends when it is checked. */
async function sent(): Promise<Catalog> {
  checkCatalog.mockResolvedValueOnce({ check: result() });
  await press("Conferir");
  return checkCatalog.mock.lastCall![0];
}

beforeEach(() => {
  checkCatalog.mockReset();
  saveCatalog.mockReset();
  HTMLDialogElement.prototype.showModal ??= () => undefined;
  HTMLDialogElement.prototype.close ??= () => undefined;
  render(<CatalogEditor version="v1" draft={DRAFT} groups={["Backend", "Dados"]} />);
});

describe("CatalogEditor", () => {
  it("sends what it received when nothing was edited", async () => {
    expect(await sent()).toEqual(DRAFT);
  });

  it("edits the areas", async () => {
    const back = card("Backend");
    type(back.getByLabelText("Nome da área"), "Back-end");
    type(card("Back-end").getByLabelText(/^Cargos/), "Backend Developer\n\nDev Go");
    type(card("Back-end").getByLabelText(/^Tecnologias e práticas/), "Go\nSpring Boot\n");
    type(card("Back-end").getByLabelText(/^Termos de busca/), "");
    fireEvent.click(card("Back-end").getByText("Dados"));
    fireEvent.click(card("Dados").getAllByText("Remover")[0]);
    const name = screen.getByLabelText("Nova área") as HTMLInputElement;
    type(name, " Jogos ");
    fireEvent.submit(name.closest("form")!);
    expect(name.value).toBe("");
    expect((await sent()).areas).toEqual([
      { ...DRAFT.areas[0], label: "Back-end", track_group: "Dados", titles: ["Backend Developer", "Dev Go"], keywords: ["Go", "Spring Boot"], search_terms: [] },
      { ...area("area_2", "Jogos", "Backend"), titles: [], keywords: [], search_terms: [] },
    ]);
  });

  it("edits the technologies, one per line", async () => {
    type(screen.getByLabelText(/^Nomes iguais/), "go, golang\nkubernetes , k8s,");
    type(screen.getByLabelText(/^O que também conta/), "airflow: python\ndbt");
    type(screen.getByLabelText(/^Só com a grafia exata/), "go\nr");
    const draft = await sent();
    expect(draft.synonyms).toEqual([["go", "golang"], ["kubernetes", "k8s"]]);
    expect(draft.implications).toEqual([{ skill: "airflow", implied: ["python"] }, { skill: "dbt", implied: [] }]);
    expect(draft.case_sensitive).toEqual(["go", "r"]);
  });

  it("shows what the check found", async () => {
    const job = { company: "", before: "Backend", after: "Backend", gained: [], lost: [] };
    checkCatalog.mockResolvedValueOnce({
      check: result({ changed: 2, changes: [{ ...job, title: "Dev", gained: ["Go", "Java"] }, { ...job, title: "Dados", after: "Dados", lost: ["Airflow"] }] }),
    });
    await press("Conferir");
    expect(screen.getByText("2 das 10 vagas mais recentes mudariam.")).toBeTruthy();
    expect(screen.getByText("Dev").closest("li")!.textContent).toBe("Devpassa a ter: Go, Java");
    expect(screen.getByText("Dados", { selector: "li b" }).closest("li")!.textContent).toBe("Dadosárea: Backend → Dadosdeixa de ter: Airflow");
    await sent();
    expect(screen.getByText("Nenhuma das 10 vagas mais recentes muda.")).toBeTruthy();
  });

  it("goes on from the catalog as it was stored", async () => {
    const list = screen.getByLabelText(/^Só com a grafia exata/) as HTMLTextAreaElement;
    type(list, "Go\nR");
    const draft = await sent();
    saveCatalog.mockResolvedValueOnce({ erro: "O catálogo mudou." });
    await press("Salvar catálogo");
    expect(screen.getByRole("alert").textContent).toContain("O catálogo mudou.");
    expect(list.value).toBe("Go\nR");
    saveCatalog.mockResolvedValueOnce({ ok: "Catálogo salvo.", version: "v2", draft: { ...draft, case_sensitive: ["go", "r"] } });
    await press("Salvar catálogo");
    expect(saveCatalog).toHaveBeenLastCalledWith("v1", draft);
    expect(screen.getByRole("status").textContent).toContain("Catálogo salvo.");
    expect(list.value).toBe("go\nr");
    expect((screen.getByRole("button", { name: "Salvar catálogo" }) as HTMLButtonElement).disabled).toBe(true);
  });
});

it("a new area never repeats an id", () => {
  const two = edit.addArea(edit.addArea(edit.toForm(DRAFT), "A", "Dados"), "B", "Dados");
  expect(edit.addArea(edit.removeArea(two, "area_3"), "C", "Dados").areas.map((a) => a.id)).toEqual(["back", "data", "area_4", "area_5"]);
});
