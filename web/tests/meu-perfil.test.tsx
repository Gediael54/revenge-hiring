import { act, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { PerfilEstruturado } from "@/lib/perfil";
import { vazio } from "./support/profile";

const profileText = vi.fn<(sections: string) => Promise<{ text?: string; erro?: string }>>();
vi.mock("@/app/acoes", () => ({ profileText: (sections: string) => profileText(sections) }));

import EditorMeuPerfil from "@/components/EditorMeuPerfil";

function montar(inicial: PerfilEstruturado = vazio()) {
  const { container } = render(
    <form>
      <EditorMeuPerfil inicial={inicial} />
    </form>,
  );
  const escondido = (nome: string) => container.querySelector<HTMLInputElement>(`input[type=hidden][name=${nome}]`)!.value;
  return {
    json: () => JSON.parse(escondido("perfil_estruturado")) as PerfilEstruturado,
  };
}

const digitar = (el: HTMLElement, valor: string) => fireEvent.change(el, { target: { value: valor } });

describe("EditorMeuPerfil", () => {
  it("adiciona experiência e conquista, reordena e atualiza os campos escondidos", () => {
    const f = montar();
    // the XYZ hint lives in the ⓘ popover
    fireEvent.click(screen.getByRole("button", { name: "Ajuda: Método XYZ" }));
    expect(screen.getByText(/Conquistei \[X\], medido por \[Y\], fazendo \[Z\]/)).toBeTruthy();

    fireEvent.click(screen.getByRole("button", { name: "+ Adicionar experiência" }));
    digitar(screen.getByLabelText("Empresa"), "Acme");
    digitar(screen.getByLabelText("Cargo"), "Dev");
    const conquista1 = screen.getByLabelText("Conquista 1");
    expect(conquista1.getAttribute("placeholder")).toMatch(/^Ex\.:/);
    digitar(conquista1, "Reduzi 50% do custo");
    fireEvent.click(screen.getByRole("button", { name: "+ Conquista em uma linha" }));
    digitar(screen.getByLabelText("Conquista 2"), "Levei a cobertura a 99%");
    expect(f.json().experiencias[0]).toEqual({
      empresa: "Acme", cargo: "Dev", periodo: "", local: "", conquistas: ["Reduzi 50% do custo", "Levei a cobertura a 99%"],
    });

    // reordena conquistas
    fireEvent.click(screen.getByRole("button", { name: "Subir conquista 2" }));
    expect(f.json().experiencias[0].conquistas).toEqual(["Levei a cobertura a 99%", "Reduzi 50% do custo"]);

    // segunda experiência, sobe para o topo e remove a primeira original
    fireEvent.click(screen.getByRole("button", { name: "+ Adicionar experiência" }));
    digitar(screen.getAllByLabelText("Empresa")[1], "Beta");
    fireEvent.click(screen.getByRole("button", { name: "Subir experiência 2" }));
    expect(f.json().experiencias.map((e) => e.empresa)).toEqual(["Beta", "Acme"]);
    fireEvent.click(screen.getByRole("button", { name: "Descer experiência 1" }));
    expect(f.json().experiencias.map((e) => e.empresa)).toEqual(["Acme", "Beta"]);
    fireEvent.click(screen.getByRole("button", { name: "Remover experiência 1" }));
    expect(f.json().experiencias.map((e) => e.empresa)).toEqual(["Beta"]);
  });

  it("edita contatos, resumo e as demais listas", () => {
    const f = montar();
    digitar(screen.getByLabelText("Nome", { exact: true }), "Ana");
    digitar(screen.getByLabelText("E-mail"), "ana@t.local");
    digitar(screen.getByLabelText("Resumo profissional"), "Engenheira de dados.");

    fireEvent.click(screen.getByRole("button", { name: "+ Adicionar grupo de skills" }));
    digitar(screen.getByLabelText("Categoria"), "Dados");
    digitar(screen.getByLabelText("Itens"), "SQL, dbt");

    fireEvent.click(screen.getByRole("button", { name: "+ Adicionar formação" }));
    digitar(screen.getByLabelText("Curso"), "CC");
    digitar(screen.getByLabelText("Instituição"), "UFPE");
    digitar(screen.getAllByLabelText("Período")[0], "2018 - 2022");
    digitar(screen.getByLabelText("Situação"), "concluído");

    fireEvent.click(screen.getByRole("button", { name: "+ Certificação" }));
    digitar(screen.getByLabelText("Certificação 1"), "AWS");

    fireEvent.click(screen.getByRole("button", { name: "+ Adicionar idioma" }));
    digitar(screen.getByLabelText("Idioma"), "Inglês");
    digitar(screen.getByLabelText("Nível"), "B2");

    fireEvent.click(screen.getByRole("button", { name: "+ Adicionar projeto" }));
    digitar(screen.getByLabelText("Nome do projeto"), "Bot");
    digitar(screen.getByLabelText("Link"), "https://x.com");
    digitar(screen.getByLabelText("Descrição"), "Busca vagas");

    digitar(screen.getByLabelText("Notas livres"), "Prefiro remoto");

    expect(f.json()).toMatchObject({
      contatos: { nome: "Ana", email: "ana@t.local" },
      resumo: "Engenheira de dados.",
      skills: [{ categoria: "Dados", itens: "SQL, dbt" }],
      formacao: [{ curso: "CC", instituicao: "UFPE", periodo: "2018 - 2022", status: "concluído" }],
      certificacoes: ["AWS"],
      idiomas: [{ idioma: "Inglês", nivel: "B2" }],
      projetos: [{ nome: "Bot", descricao: "Busca vagas", link: "https://x.com" }],
      preferencias_texto: "Prefiro remoto",
    });

    for (const nome of ["grupo de skills", "formação", "idioma", "projeto"])
      fireEvent.click(screen.getByRole("button", { name: `Remover ${nome} 1` }));
    fireEvent.click(screen.getByRole("button", { name: "Remover certificação 1" }));
    expect(f.json()).toMatchObject({ skills: [], formacao: [], idiomas: [], projetos: [], certificacoes: [] });
  });

  it("saves the period and place of an experience", () => {
    const f = montar();
    fireEvent.click(screen.getByRole("button", { name: "+ Adicionar experiência" }));
    digitar(screen.getByPlaceholderText("Ex.: jan/2024 – atual"), "mai/2026 – atual");
    digitar(screen.getByPlaceholderText("Ex.: Caruaru, PE · remoto"), "Caruaru, PE");
    expect(f.json().experiencias[0]).toMatchObject({ periodo: "mai/2026 – atual", local: "Caruaru, PE" });
  });
});

describe("the text the robot reads", () => {
  afterEach(() => {
    vi.useRealTimers();
    profileText.mockReset();
  });
  const pause = () => act(async () => vi.advanceTimersByTimeAsync(400));
  const box = () => screen.getByLabelText("Texto que o robô lê");
  const toggle = (open: boolean) => {
    const details = box().closest("details")!;
    details.open = open;
    fireEvent(details, new Event("toggle"));
  };

  it("is asked of the API only while the box is open, once per pause in the typing", async () => {
    vi.useFakeTimers();
    profileText.mockResolvedValueOnce({ text: "" }).mockResolvedValueOnce({ text: "Resumo | Oi" }).mockResolvedValueOnce({ erro: "Sem conexão." });
    const f = montar();
    const summary = screen.getByLabelText("Resumo profissional");
    await pause();
    expect(profileText).not.toHaveBeenCalled();

    toggle(true);
    expect(box().textContent).toBe("Carregando…");
    await pause();
    expect(box().textContent).toBe("(vazio)");

    digitar(summary, "O");
    digitar(summary, "Oi");
    await pause();
    expect(profileText).toHaveBeenCalledTimes(2);
    expect(JSON.parse(profileText.mock.lastCall![0])).toEqual(f.json());
    expect(box().textContent).toBe("Resumo | Oi");

    digitar(summary, "Oi!");
    await pause();
    expect(box().textContent).toBe("Sem conexão.");

    toggle(false);
    digitar(summary, "Olá");
    await pause();
    expect(profileText).toHaveBeenCalledTimes(3);
  });

  it("ignores an answer about sections that already changed", async () => {
    vi.useFakeTimers();
    let answerFirst: (answer: { text: string }) => void = () => {};
    profileText.mockReturnValueOnce(new Promise((done) => (answerFirst = done))).mockResolvedValueOnce({ text: "novo" });
    montar();
    toggle(true);
    await pause();
    digitar(screen.getByLabelText("Resumo profissional"), "Oi");
    await pause();
    await act(async () => answerFirst({ text: "antigo" }));
    expect(box().textContent).toBe("novo");
  });
});
