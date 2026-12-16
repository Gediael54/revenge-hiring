import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeAll, beforeEach, describe, expect, it, vi } from "vitest";
import type { Retorno } from "@/app/acoes";
import { vazio } from "@/lib/perfil";
import { PERFIL_VAZIO, type Perfil } from "@/lib/tipos";

type Action = (prev: Retorno, fd: FormData) => Promise<Retorno>;
const entrar = vi.fn<Action>();
const adicionarPedido = vi.fn<Action>();
const adicionarSite = vi.fn<Action>();
const salvarPerfil = vi.fn<Action>();
const apagarPerfil = vi.fn<(id: string) => Promise<void>>(async () => {});
vi.mock("@/app/acoes", () => ({
  entrar: (p: Retorno, fd: FormData) => entrar(p, fd),
  adicionarPedido: (p: Retorno, fd: FormData) => adicionarPedido(p, fd),
  adicionarSite: (p: Retorno, fd: FormData) => adicionarSite(p, fd),
  salvarPerfil: (p: Retorno, fd: FormData) => salvarPerfil(p, fd),
  apagarPerfil: (id: string) => apagarPerfil(id),
}));
vi.mock("next/link", () => ({
  default: ({ href, children, ...r }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...r}>
      {children}
    </a>
  ),
}));

import FormLogin from "@/components/FormLogin";
import FormPedido from "@/components/FormPedido";
import FormPerfil from "@/components/FormPerfil";
import FormSite from "@/components/FormSite";

beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function (this: HTMLDialogElement) {
    this.setAttribute("open", "");
  };
  HTMLDialogElement.prototype.close = function (this: HTMLDialogElement) {
    this.removeAttribute("open");
  };
});

/** An action that stays pending until `finish` is called, to see the "sending" state. */
function deferred() {
  let finish!: (r: Retorno) => void;
  const promise = new Promise<Retorno>((r) => (finish = r));
  return { promise, finish };
}

const submit = (button: HTMLElement) => act(async () => fireEvent.submit(button.closest("form")!));
const lastForm = (fn: ReturnType<typeof vi.fn<Action>>) => fn.mock.calls.at(-1)![1];

beforeEach(() => {
  entrar.mockReset();
  adicionarPedido.mockReset();
  adicionarSite.mockReset();
  salvarPerfil.mockReset();
  apagarPerfil.mockClear();
});

describe("FormLogin", () => {
  it("sends the e-mail, shows the sending state, then the error or the success message", async () => {
    const pending = deferred();
    entrar.mockReturnValueOnce(pending.promise).mockResolvedValueOnce({ ok: "Link enviado para o seu e-mail." });
    render(<FormLogin />);
    fireEvent.change(screen.getByLabelText("E-mail"), { target: { value: "ana@x.com" } });
    await submit(screen.getByRole("button", { name: "Receber link de acesso" }));
    const sending = screen.getByRole("button", { name: "Enviando…" });
    expect(sending.hasAttribute("disabled")).toBe(true);
    expect(lastForm(entrar).get("email")).toBe("ana@x.com");

    await act(async () => pending.finish({ erro: "E-mail inválido." }));
    expect(screen.getByRole("alert").textContent).toContain("E-mail inválido.");

    await submit(screen.getByRole("button", { name: "Receber link de acesso" }));
    await waitFor(() => expect(screen.getByRole("status").textContent).toContain("Link enviado para o seu e-mail."));
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

describe("FormPedido", () => {
  const perfis = [
    { id: "p1", nome: "Dados" },
    { id: "p2", nome: "Backend" },
  ];

  it("starts on the first profile and sends the job to the robot", async () => {
    const pending = deferred();
    adicionarPedido.mockReturnValueOnce(pending.promise).mockResolvedValueOnce({ erro: "Informe o link ou a descrição." });
    render(<FormPedido perfis={perfis} />);
    const perfil = screen.getByLabelText("Perfil") as HTMLSelectElement;
    expect(perfil.value).toBe("p1");
    expect([...perfil.options].map((o) => o.textContent)).toEqual(["Dados", "Backend"]);
    fireEvent.change(perfil, { target: { value: "p2" } });
    fireEvent.change(screen.getByLabelText("Link da vaga"), { target: { value: "https://vaga.com/1" } });

    await submit(screen.getByRole("button", { name: "Enviar para o robô" }));
    expect(screen.getByRole("button", { name: "Enviando…" }).hasAttribute("disabled")).toBe(true);
    const fd = lastForm(adicionarPedido);
    expect(fd.get("perfil_id")).toBe("p2");
    expect(fd.get("url")).toBe("https://vaga.com/1");
    await act(async () => pending.finish({ ok: "Pedido enviado." }));
    expect(screen.getByRole("status").textContent).toContain("Pedido enviado.");

    await submit(screen.getByRole("button", { name: "Enviar para o robô" }));
    await waitFor(() => expect(screen.getByRole("alert").textContent).toContain("Informe o link ou a descrição."));
  });
});

describe("FormSite", () => {
  it("suggests known companies and warns when the page does not look like a jobs page", async () => {
    const pending = deferred();
    adicionarSite
      .mockReturnValueOnce(pending.promise)
      .mockResolvedValueOnce({ ok: "Site salvo, mas a página não parece listar vagas." })
      .mockResolvedValueOnce({ erro: "A página não abriu." });
    const { container } = render(<FormSite empresas={["Itaú", "Nubank"]} />);
    expect([...container.querySelectorAll("datalist option")].map((o) => o.getAttribute("value"))).toEqual(["Itaú", "Nubank"]);
    fireEvent.click(screen.getByRole("button", { name: "Ajuda: Qual página informar" }));
    expect(screen.getByText(/A página inicial do site não serve/)).toBeTruthy();

    fireEvent.change(screen.getByLabelText("Empresa"), { target: { value: "Itaú" } });
    await submit(screen.getByRole("button", { name: "Adicionar" }));
    expect(screen.getByRole("button", { name: "Adicionar" }).hasAttribute("disabled")).toBe(true);
    expect(lastForm(adicionarSite).get("empresa")).toBe("Itaú");
    await act(async () => pending.finish({ ok: "Site salvo." }));
    expect(screen.getByRole("status").textContent).toBe("✓Pronto: Site salvo.");

    await submit(screen.getByRole("button", { name: "Adicionar" }));
    await waitFor(() => expect(screen.getByRole("status").textContent).toBe("!Aviso: Site salvo, mas a página não parece listar vagas."));
    await submit(screen.getByRole("button", { name: "Adicionar" }));
    await waitFor(() => expect(screen.getByRole("alert").textContent).toContain("A página não abriu."));
  });

  it("works without a list of companies", () => {
    const { container } = render(<FormSite />);
    expect(container.querySelectorAll("datalist option")).toHaveLength(0);
  });
});

describe("FormPerfil", { timeout: 20_000 }, () => {
  const saved: Perfil = {
    ...PERFIL_VAZIO,
    id: "p1",
    nome: "Dados",
    ativo: false,
    perfil: "",
    perfil_estruturado: null,
    cargos: "Engenheiro de Dados",
    nao_quero: "Vendas",
    modalidades: ["Remoto"],
    salario_minimo: 9000,
    beneficios_desejados: "Plano de saúde",
    termos_busca: ["airflow", "dbt"],
    palavras_incluir: ["dados"],
    palavras_excluir: ["estágio"],
    max_vagas_dia: 30,
  };
  const value = (label: string) => (screen.getByLabelText(label, { exact: false, selector: "input, textarea" }) as HTMLInputElement).value;

  it("opens an existing profile with its values, saves it and shows the result", async () => {
    const pending = deferred();
    salvarPerfil.mockReturnValueOnce(pending.promise).mockResolvedValueOnce({});
    render(<FormPerfil perfil={{ ...saved, perfil: "Experiência | Empresa: Acme | Cargo: Dev" }} salvo />);
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Dados");
    expect(screen.getByRole("status").textContent).toContain("Perfil salvo.");
    expect(screen.getByRole("link", { name: "Colar texto bruto na Minha base →" }).getAttribute("href")).toBe("/perfis/p1/base");
    expect(value("Cargos")).toBe("Engenheiro de Dados");
    expect(value("Não quero")).toBe("Vendas");
    expect((screen.getByRole("checkbox", { name: /Ativo/ }) as HTMLInputElement).checked).toBe(false);
    expect((screen.getByRole("checkbox", { name: "Remoto" }) as HTMLInputElement).checked).toBe(true);
    expect((screen.getByRole("checkbox", { name: "Híbrido" }) as HTMLInputElement).checked).toBe(false);
    expect(value("Termos de busca extras")).toBe("airflow\ndbt");
    expect(value("Palavras que o título precisa ter")).toBe("dados");
    expect(value("Palavras que descartam pelo título")).toBe("estágio");
    // an old profile has only the text: the editor opens with what could be read from it
    expect((screen.getByLabelText("Empresa") as HTMLInputElement).value).toBe("Acme");

    const [top, bottom] = screen.getAllByRole("button", { name: "Salvar" });
    expect(bottom).toBeTruthy();
    await submit(top);
    expect(screen.getAllByRole("button", { name: "Salvando…" })).toHaveLength(2);
    const fd = lastForm(salvarPerfil);
    expect(fd.get("id")).toBe("p1");
    expect(fd.get("nome")).toBe("Dados");
    expect(fd.getAll("modalidades")).toEqual(["Remoto"]);

    await act(async () => pending.finish({ erro: "Nome obrigatório." }));
    expect(screen.getAllByRole("alert").map((a) => a.textContent)).toEqual(["!Atenção: Nome obrigatório.", "!Atenção: Nome obrigatório."]);
    expect(screen.queryByText("Perfil salvo.")).toBeNull();
    expect(screen.queryByText("As mudanças só valem depois de salvar.")).toBeNull();
  });

  it("deletes the profile only after confirming", () => {
    render(<FormPerfil perfil={{ ...saved, perfil_estruturado: { ...vazio(), resumo: "Engenheira" } }} />);
    expect((screen.getByLabelText("Resumo", { exact: false }) as HTMLTextAreaElement).value).toBe("Engenheira");
    fireEvent.click(screen.getByRole("button", { name: "Apagar" }));
    expect(apagarPerfil).not.toHaveBeenCalled();
    expect(document.querySelector("dialog")!.getAttribute("aria-label")).toBe("Apagar o perfil Dados?");
    fireEvent.click(screen.getByRole("button", { name: "Apagar perfil" }));
    expect(apagarPerfil).toHaveBeenCalledWith("p1");
  });

  it("starts a new profile without id, delete button or link to the base", () => {
    const { container } = render(<FormPerfil perfil={{ ...PERFIL_VAZIO, perfil: null as unknown as string }} />);
    expect(screen.getByRole("heading", { level: 1 }).textContent).toBe("Novo perfil");
    expect(screen.queryByRole("button", { name: "Apagar" })).toBeNull();
    expect(screen.queryByRole("link", { name: /Minha base/ })).toBeNull();
    expect(container.querySelector("input[name=id]")).toBeNull();
    expect(screen.queryByRole("status")).toBeNull();
    expect(screen.getByText("As mudanças só valem depois de salvar.")).toBeTruthy();
  });
});

