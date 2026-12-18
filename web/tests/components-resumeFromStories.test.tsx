import { act, fireEvent, render, screen } from "@testing-library/react";
import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import type { Retorno } from "@/app/acoes";
import type { Curriculo } from "@/lib/tipos";

const buildResumeForJob = vi.fn<(id: number) => Promise<Retorno & { curriculo?: Curriculo }>>();
vi.mock("@/app/acoes", () => ({ buildResumeForJob: (id: number) => buildResumeForJob(id) }));

import ResumeFromStories from "@/components/ResumeFromStories";

beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function (this: HTMLDialogElement) {
    this.setAttribute("open", "");
  };
  HTMLDialogElement.prototype.close = function (this: HTMLDialogElement) {
    this.removeAttribute("open");
  };
});
beforeEach(() => buildResumeForJob.mockReset());

describe("ResumeFromStories", () => {
  it("builds the resume for the job and says so", async () => {
    let finish!: (r: Retorno & { curriculo?: Curriculo }) => void;
    buildResumeForJob.mockImplementationOnce(() => new Promise((r) => (finish = r)));
    const onBuilt = vi.fn();
    render(<ResumeFromStories vagaId={7} replaces={false} onBuilt={onBuilt} />);
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Montar currículo das minhas histórias" })));
    expect(buildResumeForJob).toHaveBeenCalledWith(7);
    expect(screen.getByRole("button", { name: "Montando…" }).hasAttribute("disabled")).toBe(true);
    const cv = { nome: "Ana" } as Curriculo;
    await act(async () => finish({ ok: "Currículo salvo.", curriculo: cv }));
    expect(screen.getByRole("status").textContent).toContain("Currículo montado das suas histórias");
    expect(onBuilt).toHaveBeenCalledWith(cv);
    expect(screen.getByRole("button", { name: "Montar currículo das minhas histórias" }).hasAttribute("disabled")).toBe(false);
  });

  it("asks before replacing an edited resume, and shows an error", async () => {
    buildResumeForJob.mockResolvedValueOnce({ erro: "Sua base ainda não tem histórias." });
    const onBuilt = vi.fn();
    render(<ResumeFromStories vagaId={8} replaces onBuilt={onBuilt} />);
    fireEvent.click(screen.getByRole("button", { name: "Montar currículo das minhas histórias" }));
    expect(buildResumeForJob).not.toHaveBeenCalled();
    expect(screen.getByText("Substituir o currículo editado?")).toBeTruthy();
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Montar de novo" })));
    expect(buildResumeForJob).toHaveBeenCalledWith(8);
    expect(screen.getByRole("alert").textContent).toContain("Sua base ainda não tem histórias.");
    expect(onBuilt).not.toHaveBeenCalled();
  });

  it("frees the button and says so when the request fails", async () => {
    buildResumeForJob.mockRejectedValueOnce(new Error("offline"));
    const onBuilt = vi.fn();
    render(<ResumeFromStories vagaId={9} replaces={false} onBuilt={onBuilt} />);
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Montar currículo das minhas histórias" })));
    expect(screen.getByRole("alert").textContent).toContain("Não foi possível enviar.");
    expect(screen.getByRole("button", { name: "Montar currículo das minhas histórias" }).hasAttribute("disabled")).toBe(false);
    expect(onBuilt).not.toHaveBeenCalled();
  });
});
