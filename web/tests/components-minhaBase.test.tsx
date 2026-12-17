import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import type { RetornoBase } from "@/app/acoes";
import type { MapItem, Question } from "@/lib/interview";
import type { Relatorio } from "@/lib/organizar";
import { historia, vazio, type PerfilEstruturado } from "@/lib/perfil";

const organizarBase = vi.fn<(prev: RetornoBase, fd: FormData) => Promise<RetornoBase>>();
const lerArquivo = vi.fn<(fd: FormData) => Promise<{ texto?: string; erro?: string }>>();
const apagarEntrada = vi.fn<(id: number) => Promise<void>>(async () => {});
const answerInterview = vi.fn(async () => ({}));
vi.mock("@/app/acoes", () => ({
  answerInterview: () => answerInterview(),
  organizarBase: (p: RetornoBase, fd: FormData) => organizarBase(p, fd),
  lerArquivo: (fd: FormData) => lerArquivo(fd),
  apagarEntrada: (id: number) => apagarEntrada(id),
}));
vi.mock("next/link", () => ({
  default: ({ href, children, ...r }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...r}>
      {children}
    </a>
  ),
}));

import MinhaBase from "@/components/MinhaBase";

const scrollIntoView = vi.fn();
beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function (this: HTMLDialogElement) {
    this.setAttribute("open", "");
  };
  HTMLDialogElement.prototype.close = function (this: HTMLDialogElement) {
    this.removeAttribute("open");
  };
  Element.prototype.scrollIntoView = scrollIntoView;
});
beforeEach(() => {
  vi.clearAllMocks();
  organizarBase.mockReset();
  lerArquivo.mockReset();
});

const base: PerfilEstruturado = {
  ...vazio(),
  skills: [{ categoria: "Linguagens", itens: "Python, SQL, " }, { categoria: "Nuvem", itens: "AWS" }],
  experiencias: [
    {
      empresa: "Itaú", cargo: "Engenheira", periodo: "", local: "",
      conquistas: ["linha solta", historia({ resultado: "Reduzi 30% do custo" }), historia({ resultado: "Melhorei o deploy" })],
    },
    { empresa: "", cargo: "", periodo: "", local: "", conquistas: [historia({ acao: "Migrei o Airflow" })] },
  ],
};
const questions: Question[] = [
  { kind: "story_metric", key: "story_metric:h1", target: "Melhorei o deploy", story: "h1", text: "Quanto melhorou o deploy?", hint: "Ex.: 2 h", priority: 40 },
];
const map: MapItem[] = [{ kind: "story_metric", label: "Número em cada história", missing: 1, enabled: true }];

function setup(props: Partial<React.ComponentProps<typeof MinhaBase>> = {}) {
  const utils = render(<MinhaBase perfilId="p1" nome="Dados" base={base} questions={questions} map={map} entradas={[]} {...props} />);
  const box = () => screen.getByRole("textbox", { name: "Texto bruto" }) as HTMLTextAreaElement;
  const hidden = (name: string) => utils.container.querySelector<HTMLInputElement>(`input[name=${name}]`)!.value;
  return { ...utils, box, hidden };
}
const tiles = () =>
  [...screen.getByLabelText("Resumo da base").children].map((tile) => tile.textContent);
const submit = (button: HTMLElement) => act(async () => fireEvent.submit(button.closest("form")!));
const report = (r: Partial<Relatorio>): Relatorio => ({
  historias: [], completadas: [], experienciasNovas: [], skillsNovas: [], repetidas: 0, naoEntendidas: [], perguntas: [], ...r,
});

describe("MinhaBase", () => {
  it("summarizes the base and links back to the profile", () => {
    setup();
    expect(tiles()).toEqual(["2experiências", "3histórias", "2histórias sem número", "3skills"]);
    expect(screen.getByRole("link", { name: "Dados" }).getAttribute("href")).toBe("/perfil");
    expect(screen.getByRole("link", { name: "Revisar e editar no Meu Perfil →" }).getAttribute("href")).toBe("/perfil#meu-perfil");
  });

  it("lets the text go to an existing or a new experience", () => {
    const { hidden } = setup();
    const target = screen.getByLabelText("Isto é sobre") as HTMLSelectElement;
    expect([...target.options].map((o) => o.textContent)).toEqual([
      "O texto diz (cabeçalho como “Empresa — Cargo” ou o nome da empresa)",
      "Itaú — Engenheira",
      "Experiência 2",
      "Uma experiência nova…",
    ]);
    expect(hidden("perfil_id")).toBe("p1");
    expect(screen.queryByLabelText("Empresa da experiência nova")).toBeNull();
    fireEvent.change(target, { target: { value: "nova" } });
    expect(screen.getByLabelText("Empresa da experiência nova")).toBeTruthy();
    expect(screen.getByLabelText("Cargo da experiência nova")).toBeTruthy();
    expect(screen.getByLabelText("Período da experiência nova")).toBeTruthy();
  });

  it("asks the interview's first question above the raw box", () => {
    setup();
    const interview = screen.getByRole("region", { name: "Entrevista" });
    expect(within(interview).getByLabelText("Quanto melhorou o deploy?")).toBeTruthy();
    expect(within(interview).getByRole("list", { name: "Mapa do perfil" }).textContent).toBe("Número em cada história: falta 1");
    expect(interview.compareDocumentPosition(screen.getByRole("form", { name: "Colar qualquer coisa" })) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  it("organizes the text, shows what was added and clears the box", async () => {
    let finish!: (r: RetornoBase) => void;
    organizarBase.mockImplementationOnce(() => new Promise((r) => (finish = r)));
    const { box } = setup();
    fireEvent.change(screen.getByLabelText("Isto é sobre"), { target: { value: "exp:0" } });
    fireEvent.change(box(), { target: { value: "Reduzi o deploy de 1 h para 5 min" } });
    await submit(screen.getByRole("button", { name: "Organizar na minha base" }));
    expect(screen.getByRole("button", { name: "Organizando…" }).hasAttribute("disabled")).toBe(true);
    const fd = organizarBase.mock.lastCall![1];
    expect(fd.get("texto")).toBe("Reduzi o deploy de 1 h para 5 min");
    expect(fd.get("destino")).toBe("exp:0");

    await act(async () =>
      finish({
        em: 1,
        relatorio: report({
          preenchidos: ["Contatos (e-mail)"],
          historias: [{ experiencia: "Itaú — Engenheira", historia: historia({ resultado: "Reduzi o deploy", metrica: "de 1 h para 5 min" }) }],
          completadas: [
            { experiencia: "Itaú — Engenheira", historia: historia({ acao: "Automatizei testes" }), campo: "tecnologias" },
            { experiencia: "Itaú — Engenheira", historia: historia({ acao: "Criei alertas" }), campo: "contexto" },
          ],
          experienciasNovas: ["Nubank — Analista"],
          skillsNovas: ["Go", "Kafka"],
          repetidas: 1,
          naoEntendidas: ["texto solto"],
        }),
      }),
    );
    const added = screen.getByRole("region", { name: "O que foi organizado" });
    expect(within(added).getByRole("heading").textContent).toBe("Adicionado à sua base");
    expect(added.textContent).toContain("Preenchido: Contatos (e-mail)");
    expect(added.textContent).toContain("1 história nova");
    expect(added.textContent).toContain("Reduzi o deploy de 1 h para 5 min. · Itaú — Engenheira");
    expect(added.textContent).toContain("Histórias completadas");
    expect(added.textContent).toContain("tecnologiasAutomatizei testes.");
    expect(added.textContent).toContain("contextoCriei alertas.");
    expect(added.textContent).toContain("Experiências novas: Nubank — Analista");
    expect(added.textContent).toContain("Skills novas: Go, Kafka");
    expect(added.textContent).toContain("1 já estava na base e foi pulada.");
    expect(added.textContent).toContain("1 trecho não virou história (fica guardado no texto enviado)");
    expect(added.textContent).toContain("texto solto");
    expect(box().value).toBe("");
  });

  it("reports an empty result and several skipped stories", async () => {
    organizarBase.mockResolvedValueOnce({ em: 2, relatorio: report({ repetidas: 3, naoEntendidas: ["a", "b"] }) });
    setup({ questions: [] });
    await submit(screen.getByRole("button", { name: "Organizar na minha base" }));
    const added = await screen.findByRole("region", { name: "O que foi organizado" });
    expect(within(added).getByRole("heading").textContent).toBe("Nada novo neste texto");
    expect(added.textContent).toContain("3 já estavam na base e foram puladas.");
    expect(added.textContent).toContain("2 trechos não viraram história");
    expect(added.textContent).not.toContain("Preenchido");
  });

  it("counts a document that only filled the header as something added", async () => {
    organizarBase.mockResolvedValueOnce({ em: 3, relatorio: report({ preenchidos: ["Resumo"] }) });
    setup();
    await submit(screen.getByRole("button", { name: "Organizar na minha base" }));
    const added = await screen.findByRole("region", { name: "O que foi organizado" });
    expect(within(added).getByRole("heading").textContent).toBe("Adicionado à sua base");
    expect(added.textContent).not.toContain("já estava");
  });

  it("puts the typed text back in the box when organizing fails", async () => {
    organizarBase.mockResolvedValueOnce({ erro: "Perfil não encontrado.", texto: "Levantei 46 mil atendimentos" });
    const { box } = setup();
    fireEvent.change(box(), { target: { value: "Levantei 46 mil atendimentos" } });
    await submit(screen.getByRole("button", { name: "Organizar na minha base" }));
    expect((await screen.findByRole("alert")).textContent).toContain("Perfil não encontrado.");
    expect((box() as HTMLTextAreaElement).value).toBe("Levantei 46 mil atendimentos");
  });

  it("reads a resume file into the box to review before organizing", async () => {
    let finish!: (r: { texto?: string; erro?: string }) => void;
    lerArquivo.mockImplementationOnce(() => new Promise((r) => (finish = r)));
    const { box } = setup();
    const input = screen.getByLabelText("Enviar currículo ou documento") as HTMLInputElement;
    expect(input.getAttribute("accept")).toBe(".docx,.pdf,.txt,.md");
    const file = new File(["conteúdo"], "cv.docx");
    await act(async () => fireEvent.change(input, { target: { files: [file] } }));
    expect(screen.getByText("Lendo o arquivo…")).toBeTruthy();
    expect((screen.getByLabelText("Lendo o arquivo…") as HTMLInputElement).disabled).toBe(true);
    expect(lerArquivo.mock.lastCall![0].get("arquivo")).toBe(file);

    await act(async () => finish({ texto: "Itaú — Engenheira\nReduzi custos" }));
    expect(box().value).toBe("Itaú — Engenheira\nReduzi custos");
    expect(document.activeElement).toBe(box());
    expect(screen.getByRole("status").textContent).toContain("Texto de “cv.docx” na caixa abaixo.");
  });

  it("does not break when the page is left while a file is being read", async () => {
    let finish!: (r: { texto?: string; erro?: string }) => void;
    lerArquivo.mockImplementationOnce(() => new Promise((r) => (finish = r)));
    const { unmount } = setup();
    const input = screen.getByLabelText("Enviar currículo ou documento") as HTMLInputElement;
    await act(async () => fireEvent.change(input, { target: { files: [new File(["x"], "cv.pdf")] } }));
    unmount();
    await act(async () => finish({ texto: "tarde demais" }));
    expect(lerArquivo).toHaveBeenCalledTimes(1);
  });

  it("explains when a file cannot be read, and ignores an empty pick", async () => {
    lerArquivo.mockResolvedValueOnce({ erro: "Formato não suportado." }).mockResolvedValueOnce({});
    const { box } = setup();
    const input = () => screen.getByLabelText("Enviar currículo ou documento") as HTMLInputElement;
    await act(async () => fireEvent.change(input(), { target: { files: [] } }));
    expect(lerArquivo).not.toHaveBeenCalled();

    await act(async () => fireEvent.change(input(), { target: { files: [new File(["x"], "a.xls")] } }));
    expect(screen.getByRole("alert").textContent).toContain("Formato não suportado.");
    await act(async () => fireEvent.change(input(), { target: { files: [new File([""], "vazio.pdf")] } }));
    expect(screen.getByRole("alert").textContent).toContain("Não consegui ler o arquivo.");
    expect(box().value).toBe("");
  });

  it("lists the texts sent with what each one added, and deletes one after confirming", () => {
    setup({
      entradas: [
        {
          id: 11,
          texto: "[#h1 metrica] de 1 h para 5 min",
          relatorio: { historias: [{ experiencia: "x", historia: historia({}) }], completadas: [], skillsNovas: [] },
          criado_em: "2026-12-10T12:00:00Z",
        },
        { id: 12, texto: "Itaú — Engenheira", relatorio: { question: "Onde você trabalha?" }, criado_em: "2026-12-11T12:00:00Z" },
        {
          id: 13,
          texto: "outro",
          relatorio: { historias: [], completadas: [{ experiencia: "x", historia: historia({}), campo: "metrica" }], skillsNovas: ["Go", "Kafka"] },
          criado_em: "2026-12-12T12:00:00Z",
        },
      ],
    });
    const sent = screen.getByRole("region", { name: "Textos enviados" });
    const items = within(sent).getAllByRole("listitem");
    expect(items[0].textContent).toContain("1 história, 0 completadas, 0 skills");
    expect(items[0].textContent).toContain("↳ de 1 h para 5 min");
    expect(items[0].textContent).toContain(new Date("2026-12-10T12:00:00Z").toLocaleString("pt-BR"));
    expect(items[1].textContent).toContain("0 histórias, 0 completadas, 0 skills");
    expect(items[1].textContent).toContain("Onde você trabalha?Itaú — Engenheira");
    expect(items[2].textContent).toContain("0 histórias, 1 completada, 2 skills");

    fireEvent.click(within(items[1]).getByRole("button", { name: "Apagar texto" }));
    expect(apagarEntrada).not.toHaveBeenCalled();
    fireEvent.click(within(items[1]).getByRole("button", { name: "Apagar" }));
    expect(apagarEntrada).toHaveBeenCalledWith(12);
  });
});
