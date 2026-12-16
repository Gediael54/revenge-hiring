import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import EditorMeuPerfil from "@/components/EditorMeuPerfil";
import { deTexto, vazio, type PerfilEstruturado } from "@/lib/perfil";

function montar(inicial: PerfilEstruturado = vazio()) {
  const { container } = render(
    <form>
      <EditorMeuPerfil inicial={inicial} />
    </form>,
  );
  const escondido = (nome: string) => container.querySelector<HTMLInputElement>(`input[type=hidden][name=${nome}]`)!.value;
  return {
    json: () => JSON.parse(escondido("perfil_estruturado")) as PerfilEstruturado,
    texto: () => escondido("perfil"),
  };
}

const digitar = (el: HTMLElement, valor: string) => fireEvent.change(el, { target: { value: valor } });

describe("EditorMeuPerfil", () => {
  it("adiciona experiência e conquista, reordena e atualiza os campos escondidos", () => {
    const f = montar();
    expect(f.texto()).toBe("");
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
    expect(f.texto()).toBe("Experiência | Empresa: Acme | Cargo: Dev\n  - Levei a cobertura a 99%\n  - Reduzi 50% do custo");

    // segunda experiência, sobe para o topo e remove a primeira original
    fireEvent.click(screen.getByRole("button", { name: "+ Adicionar experiência" }));
    digitar(screen.getAllByLabelText("Empresa")[1], "Beta");
    fireEvent.click(screen.getByRole("button", { name: "Subir experiência 2" }));
    expect(f.json().experiencias.map((e) => e.empresa)).toEqual(["Beta", "Acme"]);
    fireEvent.click(screen.getByRole("button", { name: "Descer experiência 1" }));
    expect(f.json().experiencias.map((e) => e.empresa)).toEqual(["Acme", "Beta"]);
    fireEvent.click(screen.getByRole("button", { name: "Remover experiência 1" }));
    expect(f.json().experiencias.map((e) => e.empresa)).toEqual(["Beta"]);
    expect(screen.getByLabelText("Texto que o robô lê").textContent).toBe(f.texto());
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

    expect(f.texto()).toBe(
      [
        "Contatos | Nome | Ana",
        "Contatos | E-mail | ana@t.local",
        "Resumo | Engenheira de dados.",
        "Skills | Dados | SQL, dbt",
        "Formação | Curso: CC | Instituição: UFPE | Período: 2018 - 2022 | Situação: concluído",
        "Certificações | AWS",
        "Idiomas | Inglês | Nível: B2",
        "Projetos | Nome: Bot | Descrição: Busca vagas | Link: https://x.com",
        "Outras informações | Prefiro remoto",
      ].join("\n"),
    );

    for (const nome of ["grupo de skills", "formação", "idioma", "projeto"])
      fireEvent.click(screen.getByRole("button", { name: `Remover ${nome} 1` }));
    fireEvent.click(screen.getByRole("button", { name: "Remover certificação 1" }));
    expect(f.json()).toMatchObject({ skills: [], formacao: [], idiomas: [], projetos: [], certificacoes: [] });
  });

  it("abre com o perfil lido do texto antigo", () => {
    const f = montar(deTexto("Contatos | Nome | Ana\nExperiência | Acme | Dev | 2024 | fez X\nHobbies | xadrez"));
    expect((screen.getByLabelText("Nome", { exact: true }) as HTMLInputElement).value).toBe("Ana");
    expect((screen.getByLabelText("Conquista 1") as HTMLTextAreaElement).value).toBe("fez X");
    expect((screen.getByLabelText("Notas livres") as HTMLTextAreaElement).value).toBe("Hobbies | xadrez");
    expect(f.json().experiencias).toHaveLength(1);
    const avancado = screen.getByText("Avançado: ver o texto que o robô lê").closest("details")!;
    expect(within(avancado).getByLabelText("Texto que o robô lê").textContent).toContain("Hobbies | xadrez");
  });

  it("saves the period and place of an experience", () => {
    const f = montar();
    fireEvent.click(screen.getByRole("button", { name: "+ Adicionar experiência" }));
    digitar(screen.getByPlaceholderText("Ex.: jan/2024 – atual"), "mai/2026 – atual");
    digitar(screen.getByPlaceholderText("Ex.: Caruaru, PE · remoto"), "Caruaru, PE");
    expect(f.json().experiencias[0]).toMatchObject({ periodo: "mai/2026 – atual", local: "Caruaru, PE" });
  });
});
