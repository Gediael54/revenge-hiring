import { act, fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { Curriculo, Vaga } from "@/lib/tipos";

let built: Curriculo | null = null;
vi.mock("@/components/ResumeFromStories", () => ({
  default: ({ replaces, onBuilt }: { replaces: boolean; onBuilt: (c: Curriculo) => void }) => (
    <button type="button" onClick={() => onBuilt(built!)}>
      {replaces ? "Montar de novo" : "Montar"}
    </button>
  ),
}));
vi.mock("@/components/EditorCurriculo", () => ({
  default: ({ vaga }: { vaga: Vaga }) => <p>editor: {(vaga.curriculo_editado ?? vaga.curriculo)?.nome}</p>,
}));

import JobResume from "@/components/JobResume";

const cv = (nome: string) => ({ nome }) as Curriculo;
const job = (extra: Partial<Vaga> = {}) => ({ id: 3, status: "Nova", curriculo: null, curriculo_editado: null, ...extra }) as Vaga;

describe("JobResume", () => {
  it("without any resume says how to get one, and shows a built one at once", async () => {
    built = cv("Das histórias");
    render(<JobResume vaga={job({ status: "Não aderente" })} canBuild />);
    expect(screen.getByText(/não tem currículo gerado pelo robô \(foi considerada não aderente\)/)).toBeTruthy();
    expect(screen.getByRole("link", { name: "Adicionar vaga" }).getAttribute("href")).toBe("/adicionar");
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Montar" })));
    expect(screen.getByText("editor: Das histórias")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Montar de novo" })).toBeTruthy();
  });

  it("the page revalidated later wins; without a profile there is nothing to build", () => {
    const { rerender } = render(<JobResume vaga={job({ curriculo: cv("Do robô") })} canBuild={false} />);
    expect(screen.getByText("editor: Do robô")).toBeTruthy();
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.queryByText(/não tem currículo/)).toBeNull();
    rerender(<JobResume vaga={job({ curriculo: cv("Do robô"), curriculo_editado: cv("Salvo") })} canBuild={false} />);
    expect(screen.getByText("editor: Salvo")).toBeTruthy();
  });

  it("a job the robot did not reject says only that it has no resume", () => {
    render(<JobResume vaga={job()} canBuild={false} />);
    expect(screen.getByText(/não tem currículo gerado pelo robô\./)).toBeTruthy();
  });
});
