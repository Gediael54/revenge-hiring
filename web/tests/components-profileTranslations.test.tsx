import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Retorno } from "@/app/acoes";
import type { TranslatedLine } from "@/lib/tipos";

const saveTranslation = vi.fn<(source: string, text: string) => Promise<Retorno>>();
vi.mock("@/app/acoes", () => ({ saveTranslation: (s: string, t: string) => saveTranslation(s, t) }));
vi.mock("next/link", () => ({ default: ({ href, children }: { href: string; children: React.ReactNode }) => <a href={href}>{children}</a> }));

import ProfileTranslations from "@/components/ProfileTranslations";

const line = (source: string, text: string | null, extra: Partial<TranslatedLine> = {}): TranslatedLine => ({ source, field: "cargo", text, edited: false, ...extra });
const box = (source: string) => screen.getByLabelText(new RegExp(source)) as HTMLTextAreaElement;
const item = (source: string) => within(box(source).closest("li")!);
const save = (source: string) => act(async () => fireEvent.click(item(source).getByRole("button", { name: "Salvar tradução" })));

beforeEach(() => saveTranslation.mockReset());

describe("ProfileTranslations", () => {
  it("shows each line with its translation and says how many are missing", () => {
    const { rerender } = render(<ProfileTranslations language="en" lines={[line("Engenheira", "Engineer", { edited: true }), line("Remoto", null, { field: "novo" })]} />);
    expect(screen.getByRole("heading", { name: "Traduções do perfil" })).toBeTruthy();
    expect(screen.getByText(/currículo e o "Sobre Mim" das vagas em inglês/)).toBeTruthy();
    expect(screen.getByRole("status").textContent).toContain("Falta traduzir 1 linha.");
    expect(box("Engenheira").value).toBe("Engineer");
    expect(item("Engenheira").getByText("Cargo")).toBeTruthy();
    expect(item("Engenheira").getByText("corrigida por você")).toBeTruthy();
    expect(item("Remoto").getByText("sem tradução")).toBeTruthy();
    expect(item("Remoto").getByText("novo")).toBeTruthy(); // a field this screen does not know yet
    rerender(<ProfileTranslations language="pt" lines={[line("a", null), line("b", null)]} />);
    expect(screen.getByRole("status").textContent).toContain("Falta traduzir 2 linhas.");
  });

  it("says what to do when the profile is empty", () => {
    render(<ProfileTranslations language="en" lines={[]} />);
    expect(screen.getByText(/ainda não tem linhas para traduzir/)).toBeTruthy();
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("saves a changed line, warns about it, and keeps the text when it fails", async () => {
    render(<ProfileTranslations language="en" lines={[line("Remoto", null)]} />);
    expect(screen.queryByRole("button")).toBeNull();
    fireEvent.change(box("Remoto"), { target: { value: "Remote" } });

    saveTranslation.mockRejectedValueOnce(new Error("offline"));
    await save("Remoto");
    expect(screen.getByRole("alert").textContent).toContain("Não foi possível enviar");
    expect(box("Remoto").value).toBe("Remote");

    let finish!: (r: Retorno) => void;
    saveTranslation.mockImplementationOnce(() => new Promise((r) => (finish = r)));
    await save("Remoto");
    expect(screen.getByRole("button", { name: "Salvando…" }).hasAttribute("disabled")).toBe(true);
    await act(async () => finish({ ok: "Tradução salva.", warning: false }));
    expect(saveTranslation).toHaveBeenLastCalledWith("Remoto", "Remote");
    expect(item("Remoto").getByRole("status").textContent).toContain("Pronto: Tradução salva.");
    expect(item("Remoto").getByText("corrigida por você")).toBeTruthy();
    expect(screen.queryByRole("button")).toBeNull();

    fireEvent.change(box("Remoto"), { target: { value: "Remote 2" } });
    expect(item("Remoto").queryByRole("status")).toBeNull();
    saveTranslation.mockResolvedValueOnce({ ok: "Confira.", warning: true });
    await save("Remoto");
    expect(item("Remoto").getByRole("status").textContent).toContain("Aviso: Confira.");
  });
});
