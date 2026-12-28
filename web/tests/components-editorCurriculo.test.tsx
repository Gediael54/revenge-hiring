import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import type { ResumeSaved } from "@/app/acoes";
import { filled } from "@/lib/curriculo";
import type { Curriculo } from "@/lib/tipos";

const salvarCurriculo = vi.fn<(id: number, cv: Curriculo | null) => Promise<ResumeSaved>>(async (_, cv) => ({ ok: "Currículo salvo.", resume: cv ? filled(cv) : undefined }));
const gerarPdf = vi.fn<(cv: Curriculo, idioma: string) => Promise<Blob>>(async () => new Blob(["pdf"]));
vi.mock("@/app/acoes", () => ({ salvarCurriculo: (id: number, cv: Curriculo | null) => salvarCurriculo(id, cv) }));
vi.mock("@/components/CurriculoPdf", () => ({ gerarPdf: (cv: Curriculo, idioma: string) => gerarPdf(cv, idioma) }));

import EditorCurriculo from "@/components/EditorCurriculo";

beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function (this: HTMLDialogElement) {
    this.setAttribute("open", "");
  };
  HTMLDialogElement.prototype.close = function (this: HTMLDialogElement) {
    this.removeAttribute("open");
  };
});

const original: Curriculo = {
  nome: "Ana Souza",
  subtitulo: "Engenheira de Dados",
  contatos: [{ texto: "Recife", url: "" }, { texto: "github.com/ana", url: "https://github.com/ana" }],
  resumo: "Resumo do robô",
  competencias: [{ categoria: "Linguagens", itens: "Python" }, { categoria: "Nuvem", itens: "AWS" }],
  experiencias: [
    { cargo: "Engenheira", empresa: "Itaú", periodo: "2023", local: "SP", topicos: ["Reduzi custos"] },
    { cargo: "Analista", empresa: "Nubank", periodo: "2021", local: "", topicos: [] },
  ],
  projetos: [{ nome: "Bot", descricao: "Robô" }, { nome: "Site", descricao: "Next" }],
  formacao: [{ curso: "Computação", instituicao: "UFPE", periodo: "2018" }, { curso: "Técnico", instituicao: "IFPE", periodo: "" }],
  certificacoes: ["AWS SAA"],
  idiomas: ["Inglês"],
};
const vaga = { id: 9, empresa: "Itaú", titulo: "Engenheira de Dados", idioma: "pt" as const, curriculo: original, curriculo_editado: null };

let urls = 0;
beforeEach(() => {
  vi.useFakeTimers();
  vi.clearAllMocks();
  urls = 0;
  URL.createObjectURL = vi.fn(() => `blob:${++urls}`);
  URL.revokeObjectURL = vi.fn();
});
afterEach(() => vi.useRealTimers());

const settle = () => act(async () => {});
const wait = (ms: number) => act(async () => void (await vi.advanceTimersByTimeAsync(ms)));
const type = (el: HTMLElement, value: string) => fireEvent.change(el, { target: { value } });
const section = (title: string) => screen.getByText(title, { selector: "summary" }).closest("details")!;
const saveButton = () => screen.getByRole("button", { name: /Salvar edições|Salvando…/ });
const preview = () => screen.queryByTitle("Pré-visualização do currículo");

// the editor is a large form: give it room on a busy machine
describe("EditorCurriculo", () => {
  it("renders the PDF preview 600 ms after the last edit and frees the previous one", async () => {
    render(<EditorCurriculo vaga={vaga} />);
    expect(screen.getByText("Gerando a pré-visualização…")).toBeTruthy();
    await wait(599);
    expect(gerarPdf).not.toHaveBeenCalled();
    await wait(1);
    expect(gerarPdf).toHaveBeenCalledWith(expect.objectContaining({ nome: "Ana Souza" }), "pt");
    expect(preview()!.getAttribute("src")).toBe("blob:1");
    expect(URL.revokeObjectURL).not.toHaveBeenCalled();

    type(screen.getByLabelText("Nome"), "Ana S.");
    await wait(600);
    expect(gerarPdf).toHaveBeenLastCalledWith(expect.objectContaining({ nome: "Ana S." }), "pt");
    expect(preview()!.getAttribute("src")).toBe("blob:2");
    expect(URL.revokeObjectURL).toHaveBeenCalledWith("blob:1");
  });

  it("drops a preview that finishes after a newer edit", async () => {
    let finish!: (b: Blob) => void;
    gerarPdf.mockImplementationOnce(() => new Promise<Blob>((r) => (finish = r)));
    render(<EditorCurriculo vaga={vaga} />);
    await wait(600);
    expect(gerarPdf).toHaveBeenCalledTimes(1);
    type(screen.getByLabelText("Nome"), "Ana S.");
    await act(async () => finish(new Blob(["old"])));
    expect(URL.createObjectURL).not.toHaveBeenCalled();
    expect(preview()).toBeNull();
    await wait(600);
    expect(preview()!.getAttribute("src")).toBe("blob:1");
  });

  it("saves only after an edit and marks the resume as edited", async () => {
    render(<EditorCurriculo vaga={vaga} />);
    expect(saveButton().hasAttribute("disabled")).toBe(true);
    expect(screen.queryByText("editado por você")).toBeNull();
    expect(screen.queryByRole("button", { name: "Restaurar original" })).toBeNull();

    type(screen.getByLabelText("Resumo profissional"), "Resumo meu");
    expect(screen.getByText("alterações não salvas")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Restaurar original" })).toBeTruthy();

    let finish!: (r: ResumeSaved) => void;
    salvarCurriculo.mockImplementationOnce(() => new Promise((r) => (finish = r)));
    fireEvent.click(saveButton());
    await settle();
    expect(saveButton().textContent).toBe("Salvando…");
    expect(saveButton().hasAttribute("disabled")).toBe(true);
    await act(async () => finish({ erro: "Sem conexão." }));
    expect(screen.getByRole("alert").textContent).toContain("Sem conexão.");
    expect(screen.getByText("alterações não salvas")).toBeTruthy();

    fireEvent.click(saveButton());
    await settle();
    expect(salvarCurriculo).toHaveBeenLastCalledWith(9, expect.objectContaining({ resumo: "Resumo meu" }));
    expect(screen.getByRole("status").textContent).toContain("Currículo salvo.");
    expect(screen.queryByText("alterações não salvas")).toBeNull();
    expect(screen.getByText("editado por você")).toBeTruthy();

    // a new edit hides the last message
    type(screen.getByLabelText("Resumo profissional"), "Outro");
    expect(screen.queryByRole("status")).toBeNull();
    salvarCurriculo.mockResolvedValueOnce({});
    fireEvent.click(saveButton());
    await settle();
    expect(screen.queryByRole("status")).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("restores the robot's resume after confirming, and keeps the edits when that fails", async () => {
    render(<EditorCurriculo vaga={{ ...vaga, curriculo_editado: { ...original, nome: "Ana Editada" } }} />);
    expect(screen.getByText("editado por você")).toBeTruthy();
    expect((screen.getByLabelText("Nome") as HTMLInputElement).value).toBe("Ana Editada");

    salvarCurriculo.mockResolvedValueOnce({ erro: "Falhou." });
    fireEvent.click(screen.getByRole("button", { name: "Restaurar original" }));
    fireEvent.click(screen.getByRole("button", { name: "Restaurar" }));
    await settle();
    expect(salvarCurriculo).toHaveBeenLastCalledWith(9, null);
    expect(screen.getByRole("alert").textContent).toContain("Falhou.");
    expect((screen.getByLabelText("Nome") as HTMLInputElement).value).toBe("Ana Editada");

    salvarCurriculo.mockResolvedValueOnce({ ok: "Currículo original de volta." });
    fireEvent.click(screen.getByRole("button", { name: "Restaurar original" }));
    fireEvent.click(screen.getByRole("button", { name: "Restaurar" }));
    await settle();
    expect(screen.getByRole("status").textContent).toContain("Currículo original de volta.");
    expect((screen.getByLabelText("Nome") as HTMLInputElement).value).toBe("Ana Souza");
    expect(screen.queryByText("editado por você")).toBeNull();
    expect(screen.queryByRole("button", { name: "Restaurar original" })).toBeNull();
  });

  it("restores without a message when the server sends none", async () => {
    salvarCurriculo.mockResolvedValueOnce({});
    render(<EditorCurriculo vaga={{ ...vaga, curriculo_editado: { ...original, nome: "Ana Editada" } }} />);
    fireEvent.click(screen.getByRole("button", { name: "Restaurar original" }));
    fireEvent.click(screen.getByRole("button", { name: "Restaurar" }));
    await settle();
    expect((screen.getByLabelText("Nome") as HTMLInputElement).value).toBe("Ana Souza");
    expect(screen.queryByRole("status")).toBeNull();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("offers no restore when the robot never made a resume", () => {
    render(<EditorCurriculo vaga={{ ...vaga, curriculo: null, curriculo_editado: original }} />);
    expect(screen.queryByRole("button", { name: "Restaurar original" })).toBeNull();
    expect(screen.getByText("editado por você")).toBeTruthy();
  });

  it("downloads the PDF with the standard file name", async () => {
    const clicks: string[] = [];
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (this: HTMLAnchorElement) {
      clicks.push(this.download);
    });
    render(<EditorCurriculo vaga={vaga} />);
    await act(async () => fireEvent.click(screen.getByRole("button", { name: "Baixar PDF" })));
    expect(gerarPdf).toHaveBeenCalledWith(expect.objectContaining({ nome: "Ana Souza" }), "pt");
    expect(clicks[0]).toMatch(/^Curriculo_Itau_Engenheira_de_Dados_\d{4}-\d{2}-\d{2}\.pdf$/);
  });

  it("edits, moves, removes and adds items in every section, and saves exactly that", async () => {
    render(<EditorCurriculo vaga={vaga} />);

    const header = section("Cabeçalho");
    type(within(header).getByLabelText("Subtítulo (foco da vaga)"), "Engenheira de Dados Sênior");
    type(within(header).getAllByLabelText("Contato")[0], "Recife, PE");
    type(within(header).getAllByLabelText("Link (opcional)")[0], "https://ana.dev");
    fireEvent.click(within(header).getAllByRole("button", { name: "Descer" })[0]);
    fireEvent.click(within(header).getByRole("button", { name: "+ Contato" }));
    fireEvent.click(within(header).getAllByRole("button", { name: "Remover" })[2]);

    const skills = section("Competências");
    type(within(skills).getAllByLabelText("Categoria")[0], "Linguagens de programação");
    type(within(skills).getAllByLabelText("Itens")[0], "Python, Go");
    fireEvent.click(within(skills).getAllByRole("button", { name: "Subir" })[1]);
    fireEvent.click(within(skills).getAllByRole("button", { name: "Remover" })[0]);
    fireEvent.click(within(skills).getByRole("button", { name: "+ Adicionar" }));

    const jobs = section("Experiências · tópicos no método XYZ");
    type(within(jobs).getAllByLabelText("Cargo")[0], "Engenheira de Dados");
    type(within(jobs).getAllByLabelText("Empresa")[0], "Itaú Unibanco");
    type(within(jobs).getAllByLabelText("Período")[0], "2023 – atual");
    type(within(jobs).getAllByLabelText("Local")[0], "Remoto");
    type(within(jobs).getByLabelText("Tópico 1"), "Reduzi custos em 30%");
    fireEvent.click(within(jobs).getAllByRole("button", { name: "Descer" })[0]);
    fireEvent.click(within(jobs).getAllByRole("button", { name: "Remover" })[0]);
    fireEvent.click(within(jobs).getByRole("button", { name: "+ Adicionar" }));

    const projects = section("Projetos");
    type(within(projects).getAllByLabelText("Projeto")[0], "Robô de vagas");
    type(within(projects).getAllByLabelText("Descrição")[0], "Busca vagas sozinho");
    fireEvent.click(within(projects).getAllByRole("button", { name: "Descer" })[0]);
    fireEvent.click(within(projects).getAllByRole("button", { name: "Remover" })[1]);
    fireEvent.click(within(projects).getByRole("button", { name: "+ Adicionar" }));

    const education = section("Formação");
    type(within(education).getAllByLabelText("Curso")[0], "Ciência da Computação");
    type(within(education).getAllByLabelText("Instituição")[0], "UFPE (Recife)");
    type(within(education).getAllByLabelText("Período")[1], "2015");
    fireEvent.click(within(education).getAllByRole("button", { name: "Subir" })[1]);
    fireEvent.click(within(education).getAllByRole("button", { name: "Remover" })[1]);
    fireEvent.click(within(education).getByRole("button", { name: "+ Adicionar" }));

    const extras = section("Certificações e idiomas");
    type(within(extras).getByLabelText("Certificação 1"), "AWS Solutions Architect");
    type(within(extras).getByLabelText("Idioma 1"), "Inglês avançado");

    fireEvent.click(saveButton());
    await settle();
    expect(salvarCurriculo.mock.lastCall![1]).toEqual({
      nome: "Ana Souza",
      subtitulo: "Engenheira de Dados Sênior",
      contatos: [
        { texto: "github.com/ana", url: "https://github.com/ana" },
        { texto: "Recife, PE", url: "https://ana.dev" },
      ],
      resumo: "Resumo do robô",
      competencias: [
        { categoria: "Linguagens de programação", itens: "Python, Go" },
        { categoria: "", itens: "" },
      ],
      experiencias: [
        { cargo: "Engenheira de Dados", empresa: "Itaú Unibanco", periodo: "2023 – atual", local: "Remoto", topicos: ["Reduzi custos em 30%"] },
        { cargo: "", empresa: "", periodo: "", local: "", topicos: [""] },
      ],
      projetos: [
        { nome: "Site", descricao: "Next" },
        { nome: "", descricao: "" },
      ],
      formacao: [
        { curso: "Técnico", instituicao: "IFPE", periodo: "2015" },
        { curso: "", instituicao: "", periodo: "" },
      ],
      certificacoes: ["AWS Solutions Architect"],
      idiomas: ["Inglês avançado"],
    });
  });

  it("keeps the save message when the page sends back the stored resume, and takes a rebuilt one", async () => {
    const { rerender } = render(<EditorCurriculo vaga={vaga} />);
    type(screen.getByLabelText("Resumo profissional"), "Resumo meu");
    fireEvent.click(saveButton());
    await settle();
    // what the database gives back: the saved resume, cleaned, with keys in another order (jsonb)
    const saved = filled(salvarCurriculo.mock.lastCall![1]!);
    const reordered = Object.fromEntries(Object.entries(saved).reverse()) as Curriculo;
    rerender(<EditorCurriculo vaga={{ ...vaga, curriculo_editado: reordered }} />);
    expect(screen.getByRole("status").textContent).toContain("Currículo salvo.");
    expect(screen.getByText("editado por você")).toBeTruthy();
    expect((screen.getByLabelText("Resumo profissional") as HTMLTextAreaElement).value).toBe("Resumo meu");

    // "Montar das minhas histórias" stored another resume: the editor shows it and drops the old message
    rerender(<EditorCurriculo vaga={{ ...vaga, curriculo_editado: { ...original, resumo: "Das histórias" } }} />);
    expect((screen.getByLabelText("Resumo profissional") as HTMLTextAreaElement).value).toBe("Das histórias");
    expect(screen.queryByRole("status")).toBeNull();
    expect(screen.getByText("editado por você")).toBeTruthy();
    expect(screen.queryByText("alterações não salvas")).toBeNull();

    // restored somewhere else (another tab): back to the robot's resume
    rerender(<EditorCurriculo vaga={vaga} />);
    expect((screen.getByLabelText("Resumo profissional") as HTMLTextAreaElement).value).toBe("Resumo do robô");
    expect(screen.queryByText("editado por você")).toBeNull();
  });

  it("keeps what is on screen when the page arrives before the save's answer", async () => {
    let finish!: (r: ResumeSaved) => void;
    salvarCurriculo.mockImplementationOnce(() => new Promise((r) => (finish = r)));
    const { rerender } = render(<EditorCurriculo vaga={vaga} />);
    fireEvent.click(within(section("Projetos")).getByRole("button", { name: "+ Adicionar" }));
    type(screen.getByLabelText("Resumo profissional"), "Resumo meu");
    fireEvent.click(saveButton());
    await settle();
    const stored = filled(salvarCurriculo.mock.lastCall![1]!); // without the blank project
    rerender(<EditorCurriculo vaga={{ ...vaga, curriculo_editado: stored }} />);
    await act(async () => finish({ ok: "Currículo salvo.", resume: stored }));
    expect(screen.getByRole("status").textContent).toContain("Currículo salvo.");
    expect((screen.getByLabelText("Resumo profissional") as HTMLTextAreaElement).value).toBe("Resumo meu");
    expect(within(section("Projetos")).getAllByLabelText("Projeto")).toHaveLength(3); // still there to be filled
  });
});
