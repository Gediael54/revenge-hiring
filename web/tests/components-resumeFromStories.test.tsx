import { act, fireEvent, render, screen } from "@testing-library/react";
import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import type { Retorno } from "@/app/acoes";

const buildResumeForJob = vi.fn<(id: number) => Promise<Retorno>>();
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
    let finish!: (r: Retorno) => void;
    buildResumeForJob.mockImplementationOnce(() => new Promise((r) => (finish = r)));
    render(<ResumeFromStories vagaId={7} replaces={false} />);
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Montar currículo das minhas histórias" })));
    expect(buildResumeForJob).toHaveBeenCalledWith(7);
    expect(screen.getByRole("button", { name: "Montando…" }).hasAttribute("disabled")).toBe(true);
    await act(async () => finish({ ok: "Currículo salvo." }));
    expect(screen.getByRole("status").textContent).toContain("Currículo montado das suas histórias");
  });

  it("asks before replacing an edited resume, and shows an error", async () => {
    buildResumeForJob.mockResolvedValueOnce({ erro: "Sua base ainda não tem histórias." });
    render(<ResumeFromStories vagaId={8} replaces />);
    fireEvent.click(screen.getByRole("button", { name: "Montar currículo das minhas histórias" }));
    expect(buildResumeForJob).not.toHaveBeenCalled();
    expect(screen.getByText("Substituir o currículo editado?")).toBeTruthy();
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Montar de novo" })));
    expect(buildResumeForJob).toHaveBeenCalledWith(8);
    expect(screen.getByRole("alert").textContent).toContain("Sua base ainda não tem histórias.");
  });
});
