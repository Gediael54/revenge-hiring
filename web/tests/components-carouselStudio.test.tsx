import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

vi.mock("next/image", () => ({
  // eslint-disable-next-line @next/next/no-img-element -- test double of next/image
  default: ({ src, alt, className }: { src: string; alt: string; className?: string }) => <img src={src} alt={alt} className={className} />,
}));

import CarouselStudio, { type SetAnswer, type StudioSet, type TitleAnswer } from "@/components/CarouselStudio";
import * as pdfFile from "@/lib/posts/pdfFile";
import type { StyleId } from "@/lib/posts/styles/script";
import * as zip from "@/lib/posts/zip";

const URLS = ["https://s/a-1.png", "https://s/a-2.png", "https://s/a-3.png"];
const PASSED: StudioSet = { urls: URLS, passed: true, problems: [], aiNote: "" };

type Props = Parameters<typeof CarouselStudio>[0];
function studio(extra: Partial<Props> = {}) {
  const props: Props = {
    count: 3,
    captions: ["Capa", "Problema"],
    width: 1080,
    height: 1350,
    initialStyle: "sistema",
    sets: {},
    legacy: null,
    title: "Meu título: ação?",
    zipName: "publicacao.zip",
    generate: vi.fn(async (): Promise<SetAnswer> => ({ status: "ready", passed: true })),
    redo: vi.fn(async (): Promise<SetAnswer> => ({ status: "ready", passed: true })),
    saveTitle: vi.fn(async (t: string): Promise<TitleAnswer> => ({ ok: true, title: t })),
    ...extra,
  };
  render(<CarouselStudio {...props} />);
  return props;
}

const button = (name: string | RegExp) => screen.getByRole("button", { name }) as HTMLButtonElement;

let createObjectURL: ReturnType<typeof vi.fn>;
let revokeObjectURL: ReturnType<typeof vi.fn>;
let click: ReturnType<typeof vi.spyOn>;
beforeEach(() => {
  createObjectURL = vi.fn(() => "blob:file");
  revokeObjectURL = vi.fn();
  Object.assign(URL, { createObjectURL, revokeObjectURL });
  click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
});
afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe("CarouselStudio before any set", () => {
  it("shows a placeholder per slide and the file name the title gives", () => {
    studio();
    expect(screen.getByRole("list", { name: "Carrossel de 3 quadros" })).toBeTruthy();
    expect(screen.getByText("Escolha o design e clique em Gerar imagens.")).toBeTruthy();
    expect(screen.getByText("Quadro 3")).toBeTruthy();
    expect(screen.getByText("O título vai no PDF e no nome do arquivo: Meu título - ação.pdf")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Baixar carrossel (PDF)" })).toBeNull();
    expect(screen.queryByRole("img")).toBeNull();
  });

  it("shows the old drawing's slides, without redo or downloads", () => {
    studio({ legacy: ["https://s/old-1.png", "https://s/old-2.png"] });
    expect(screen.getAllByRole("img").map((i) => i.getAttribute("alt"))).toEqual(["Quadro 1 de 2: Capa", "Quadro 2 de 2: Problema"]);
    expect(screen.getByText(/imagens do desenho antigo/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Refazer este quadro" })).toBeNull();
  });

  it("a set in another design hides the old drawing: placeholders until this design is made", () => {
    studio({ sets: { rabisco: PASSED }, legacy: ["https://s/old-1.png"] });
    expect(screen.queryByRole("img")).toBeNull();
    expect(screen.queryByText(/desenho antigo/)).toBeNull();
    expect(screen.getByText("Quadro 2")).toBeTruthy();
  });

  it("'Gerar imagens' makes the set of the chosen design, busy meanwhile", async () => {
    let finish: (a: SetAnswer) => void = () => undefined;
    const generate = vi.fn(() => new Promise<SetAnswer>((resolve) => (finish = resolve)));
    studio({ generate });
    fireEvent.click(screen.getByRole("button", { name: /^Design: Sistema/ }));
    const picker = within(screen.getByRole("dialog"));
    fireEvent.click(picker.getByRole("radio", { name: /Diagrama/ }));
    fireEvent.click(picker.getByRole("button", { name: "Usar este design" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    fireEvent.click(button("Gerar imagens"));
    expect(generate).toHaveBeenCalledWith("diagrama");
    expect(button("Gerando imagens…").disabled).toBe(true);
    expect(screen.getByText("Gerando as imagens… leva alguns segundos.")).toBeTruthy();
    await act(async () => finish({ status: "ready", passed: true }));
    expect(button("Gerar imagens").disabled).toBe(false);
  });

  it("the picker's ✕ closes it without changing the design", () => {
    studio();
    fireEvent.click(screen.getByRole("button", { name: /^Design: Sistema/ }));
    fireEvent.click(within(screen.getByRole("dialog")).getByRole("button", { name: "Fechar Design do carrossel" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.getByRole("button", { name: /^Design: Sistema/ })).toBeTruthy();
  });

  it.each<[string, () => Promise<SetAnswer>, string]>([
    ["an error answer", async () => ({ status: "error", message: "upload: denied" }), "Não consegui gerar as imagens: upload: denied"],
    ["a post without a script", async () => ({ status: "missing" }), "Não consegui gerar as imagens: Esta publicação não tem roteiro de carrossel."],
    ["a failing server call", async () => Promise.reject(new Error("offline")), "Não consegui gerar as imagens: Error: offline"],
  ])("says why nothing was made: %s", async (_, generate, message) => {
    studio({ generate });
    fireEvent.click(button("Gerar imagens"));
    expect(await screen.findByText(message)).toBeTruthy();
  });
});

describe("CarouselStudio with a set", () => {
  it("shows the slides with 'Refazer este quadro' and redoes one", async () => {
    let finish: (a: SetAnswer) => void = () => undefined;
    const redo = vi.fn(() => new Promise<SetAnswer>((resolve) => (finish = resolve)));
    studio({ sets: { sistema: PASSED }, redo });
    expect(screen.getAllByRole("img").map((i) => i.getAttribute("alt"))).toEqual(["Quadro 1 de 3: Capa", "Quadro 2 de 3: Problema", "Quadro 3 de 3: "]);
    fireEvent.click(screen.getAllByRole("button", { name: "Refazer este quadro" })[1]);
    expect(redo).toHaveBeenCalledWith("sistema", 1);
    expect(button("Refazendo…").disabled).toBe(true);
    expect(button("Gerar imagens").disabled).toBe(true);
    await act(async () => finish({ status: "error", message: "download: gone" }));
    expect(screen.getByText("Não consegui gerar as imagens: download: gone")).toBeTruthy();
  });

  it("a set that failed the re-check: no downloads, the first five problems and the AI note", () => {
    const problems = ["p1", "p2", "p3", "p4", "p5", "p6"];
    studio({ sets: { sistema: { ...PASSED, passed: false, problems, aiNote: "IA 1: offline" } } });
    expect(screen.queryByRole("button", { name: "Baixar carrossel (PDF)" })).toBeNull();
    expect(screen.getByText(/não passaram na conferência/)).toBeTruthy();
    expect(screen.getAllByRole("listitem").filter((li) => /^p\d$/.test(li.textContent ?? "")).map((li) => li.textContent)).toEqual(problems.slice(0, 5));
    expect(screen.getByText("Alguns quadros foram desenhados sem IA (IA 1: offline).")).toBeTruthy();
  });

  it("a failed set without listed problems has no list", () => {
    studio({ sets: { sistema: { ...PASSED, passed: false } } });
    expect(screen.getByText(/não passaram na conferência/).querySelector("ul")).toBeNull();
  });

  it("downloads the PDF with the saved title as its title and file name", async () => {
    const fetcher = vi.fn(async () => new Response(Uint8Array.from([1, 2])));
    vi.stubGlobal("fetch", fetcher);
    let done: (b: Uint8Array) => void = () => undefined;
    const pdf = vi.spyOn(pdfFile, "carouselPdf").mockImplementation(() => new Promise((resolve) => (done = resolve)));
    studio({ sets: { sistema: PASSED } });
    fireEvent.click(button("Baixar carrossel (PDF)"));
    await waitFor(() => expect(pdf).toHaveBeenCalled());
    expect(button("Montando o PDF…").disabled).toBe(true);
    const [pngs, w, h, title] = pdf.mock.calls[0];
    expect(pngs.map((b) => Array.from(b))).toEqual([[1, 2], [1, 2], [1, 2]]);
    expect([w, h, title]).toEqual([1080, 1350, "Meu título: ação?"]);
    expect(fetcher).toHaveBeenCalledWith(URLS[0]);
    await act(async () => done(Uint8Array.from([9])));
    expect(revokeObjectURL).toHaveBeenCalledWith("blob:file");
    expect(click).toHaveBeenCalledTimes(1);
    expect((click.mock.contexts[0] as HTMLAnchorElement).download).toBe("Meu título - ação.pdf");
    expect(button("Baixar carrossel (PDF)").disabled).toBe(false);
  });

  it("a slide that cannot be fetched fails the PDF", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("", { status: 404 })));
    const pdf = vi.spyOn(pdfFile, "carouselPdf");
    studio({ sets: { sistema: PASSED } });
    fireEvent.click(button("Baixar carrossel (PDF)"));
    expect((await screen.findByRole("alert")).textContent).toBe("Não consegui baixar. Tente de novo.");
    expect(pdf).not.toHaveBeenCalled();
  });

  it("downloads the slides as a ZIP; a failure says so", async () => {
    const zipSpy = vi.spyOn(zip, "slidesZip").mockResolvedValue(Uint8Array.from([1]));
    studio({ sets: { sistema: PASSED } });
    fireEvent.click(button("Baixar imagens"));
    expect(button("Preparando imagens…").disabled).toBe(true);
    await waitFor(() => expect(click).toHaveBeenCalled());
    expect(zipSpy).toHaveBeenCalledWith(URLS);
    expect((click.mock.contexts[0] as HTMLAnchorElement).download).toBe("publicacao.zip");
    zipSpy.mockRejectedValue(new Error("404"));
    fireEvent.click(button("Baixar imagens"));
    expect(await screen.findByRole("alert")).toBeTruthy();
  });
});

describe("CarouselStudio's publication title", () => {
  const field = () => screen.getByRole("textbox", { name: "Título da publicação" }) as HTMLInputElement;

  it("saves the cleaned title; the PDF name follows it", async () => {
    const saveTitle = vi.fn(async (): Promise<TitleAnswer> => ({ ok: true, title: "Novo título" }));
    studio({ saveTitle });
    expect(button("Salvar título").disabled).toBe(true);
    fireEvent.change(field(), { target: { value: "  Novo   título " } });
    fireEvent.click(button("Salvar título"));
    expect(await screen.findByText("Título salvo.")).toBeTruthy();
    expect(saveTitle).toHaveBeenCalledWith("Novo título");
    expect(field().value).toBe("Novo título");
    expect(screen.getByText("O título vai no PDF e no nome do arquivo: Novo título.pdf")).toBeTruthy();
    expect(button("Salvar título").disabled).toBe(true);
  });

  it.each<[string, string, () => Promise<TitleAnswer>, string]>([
    ["a blank title", "   ", async () => ({ ok: true, title: "x" }), "O título precisa ter de 1 a 120 caracteres."],
    ["a refusal", "Outro", async () => ({ ok: false, message: "título longo demais" }), "título longo demais"],
    ["a failing server call", "Outro", async () => Promise.reject(new Error("offline")), "Error: offline"],
  ])("explains %s and keeps the saved title", async (_, typed, saveTitle, message) => {
    studio({ saveTitle });
    fireEvent.change(field(), { target: { value: typed } });
    fireEvent.click(button("Salvar título"));
    expect(await screen.findByText(message)).toBeTruthy();
    expect(screen.getByText("O título vai no PDF e no nome do arquivo: Meu título - ação.pdf")).toBeTruthy();
  });
});

describe("the design the studio opens on", () => {
  it.each<StyleId>(["rabisco", "isometrico"])("%s", (initialStyle) => {
    studio({ initialStyle });
    expect(screen.getByRole("button", { name: new RegExp(`^Design: ${initialStyle === "rabisco" ? "Rabisco à mão" : "Isométrico"}`) })).toBeTruthy();
  });
});
