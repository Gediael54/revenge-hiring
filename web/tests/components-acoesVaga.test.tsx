import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Curriculo, Vaga } from "@/lib/tipos";

const mudarStatus = vi.fn<(id: number, s: string) => Promise<object>>(async () => ({}));
const salvarNotas = vi.fn<(id: number, n: string) => Promise<object>>(async () => ({}));
const gerarPdf = vi.fn<(cv: Curriculo, idioma: string) => Promise<Blob>>(async () => new Blob(["pdf"]));
vi.mock("@/app/acoes", () => ({
  mudarStatus: (id: number, s: string) => mudarStatus(id, s),
  salvarNotas: (id: number, n: string) => salvarNotas(id, n),
}));
vi.mock("@/components/CurriculoPdf", () => ({ gerarPdf: (cv: Curriculo, idioma: string) => gerarPdf(cv, idioma) }));

import AcoesVaga, { baixar } from "@/components/AcoesVaga";

const cv: Curriculo = {
  nome: "Ana", subtitulo: "", contatos: [{ texto: "" }], resumo: "", competencias: [], experiencias: [], formacao: [],
};
const vaga: Vaga = {
  id: 7, perfil_id: "p", coletada_em: "2026-12-15", url: "https://vaga.com/7", titulo: "Engenheira de Dados", empresa: "Itaú",
  tipo: "Remoto", localizacao: "SP", senioridade: "Pleno", atividades: "", requisitos: "", beneficios: "", salario: "",
  plano_saude: "", contrato: "", frente: "", origem: "", tipo_fonte: "", idioma: "en", aderente: true, motivo: "",
  sobre_mim: "Sou engenheira de dados.", curriculo: cv, curriculo_editado: null, curriculo_link: null, status: "Nova", notas: "Falar com Bia",
};

const writeText = vi.fn<(t: string) => Promise<void>>(async () => {});
const open = vi.fn();
const clicks: { href: string; download: string }[] = [];

beforeEach(() => {
  vi.clearAllMocks();
  clicks.length = 0;
  Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
  vi.spyOn(window, "open").mockImplementation(open);
  URL.createObjectURL = vi.fn(() => "blob:cv");
  URL.revokeObjectURL = vi.fn();
  vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
    clicks.push({ href: this.href, download: this.download });
  });
});
afterEach(() => vi.restoreAllMocks());

describe("baixar", () => {
  it("downloads the blob under the given name and frees its URL later", () => {
    vi.useFakeTimers();
    const blob = new Blob(["x"]);
    baixar(blob, "cv.pdf");
    expect(URL.createObjectURL).toHaveBeenCalledWith(blob);
    expect(clicks).toEqual([{ href: "blob:cv", download: "cv.pdf" }]);
    expect(URL.revokeObjectURL).not.toHaveBeenCalled();
    vi.advanceTimersByTime(10_000);
    expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:cv");
    vi.useRealTimers();
  });
});

describe("AcoesVaga", () => {
  it("applies: opens the job, copies Sobre Mim, downloads the resume and marks Candidatei", async () => {
    render(<AcoesVaga vaga={{ ...vaga, curriculo_editado: { ...cv, nome: "Ana Editada" } }} />);
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Candidatar-me ↗" })));
    expect(open).toHaveBeenCalledWith("https://vaga.com/7", "_blank", "noopener");
    expect(writeText).toHaveBeenCalledWith("Sou engenheira de dados.");
    // the edited resume wins, without empty contacts
    expect(gerarPdf).toHaveBeenCalledWith(expect.objectContaining({ nome: "Ana Editada", contatos: [] }), "en");
    expect(clicks).toHaveLength(1);
    expect(clicks[0].download).toMatch(/^Curriculo_Itau_Engenheira_de_Dados_\d{4}-\d{2}-\d{2}\.pdf$/);
    expect(mudarStatus).toHaveBeenCalledWith(7, "Candidatei");
    expect((screen.getByRole("combobox") as HTMLSelectElement).value).toBe("Candidatei");
    expect(screen.getByRole("status").textContent).toContain("Lá, cole o texto, anexe o PDF e envie.");
  });

  it("still applies when the clipboard is blocked and there is no text nor resume", async () => {
    writeText.mockRejectedValueOnce(new Error("blocked"));
    const { unmount } = render(<AcoesVaga vaga={vaga} />);
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Candidatar-me ↗" })));
    expect(writeText).toHaveBeenCalled();
    expect(mudarStatus).toHaveBeenCalledWith(7, "Candidatei");
    unmount();

    vi.clearAllMocks();
    clicks.length = 0;
    render(<AcoesVaga vaga={{ ...vaga, sobre_mim: "", curriculo: null }} />);
    expect(screen.queryByText("Sobre Mim")).toBeNull();
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Candidatar-me ↗" })));
    expect(writeText).not.toHaveBeenCalled();
    expect(gerarPdf).not.toHaveBeenCalled();
    expect(clicks).toHaveLength(0);
    expect(mudarStatus).toHaveBeenCalledWith(7, "Candidatei");
  });

  it("copies Sobre Mim and shows its length", async () => {
    render(<AcoesVaga vaga={vaga} />);
    expect(screen.getByText("24 caracteres")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Ir para o site da vaga ↗" }).getAttribute("href")).toBe("https://vaga.com/7");
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Copiar texto" })));
    expect(writeText).toHaveBeenCalledWith("Sou engenheira de dados.");
    expect(screen.getByRole("status").textContent).toContain("Sobre Mim copiado.");
  });

  it("changes the status and saves the notes when leaving the box", () => {
    render(<AcoesVaga vaga={vaga} />);
    fireEvent.change(screen.getByRole("combobox"), { target: { value: "Entrevista" } });
    expect(mudarStatus).toHaveBeenCalledWith(7, "Entrevista");
    const notes = screen.getByLabelText("Notas");
    expect((notes as HTMLTextAreaElement).value).toBe("Falar com Bia");
    fireEvent.change(notes, { target: { value: "Entrevista na sexta" } });
    expect(salvarNotas).not.toHaveBeenCalled();
    fireEvent.blur(notes);
    expect(salvarNotas).toHaveBeenCalledWith(7, "Entrevista na sexta");
  });
});
