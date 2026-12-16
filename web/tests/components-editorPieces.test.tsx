import { fireEvent, render, screen, within } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import ListaConquistas from "@/components/ListaConquistas";
import { BotoesItem, Campo, ListaTextos, Secao } from "@/components/PecasEditor";
import type { Conquista, Historia } from "@/lib/perfil";

const type = (el: HTMLElement, value: string) => fireEvent.change(el, { target: { value } });

/** Keeps the list in state like the real editors do, and records every change. */
function Achievements({ initial, onChange }: { initial: Conquista[]; onChange: (l: Conquista[]) => void }) {
  const [items, setItems] = useState(initial);
  return (
    <ListaConquistas
      itens={items}
      placeholder="Ex.: Reduzi custos"
      aoMudar={(l) => {
        onChange(l);
        setItems(l);
      }}
    />
  );
}

const story = (h: Partial<Historia>): Historia => ({ id: "h1", contexto: "", acao: "", resultado: "", metrica: "", tecnologias: [], ...h });

describe("ListaConquistas", () => {
  it("edits, moves, removes and adds one-line achievements", () => {
    const onChange = vi.fn();
    render(<Achievements initial={["Primeira", "Segunda"]} onChange={onChange} />);
    const first = screen.getByLabelText("Conquista 1");
    expect(first.getAttribute("placeholder")).toBe("Ex.: Reduzi custos");
    type(first, "Primeira editada");
    expect(onChange).toHaveBeenLastCalledWith(["Primeira editada", "Segunda"]);
    fireEvent.click(screen.getByRole("button", { name: "Descer conquista 1" }));
    expect(onChange).toHaveBeenLastCalledWith(["Segunda", "Primeira editada"]);
    fireEvent.click(screen.getByRole("button", { name: "Remover conquista 1" }));
    expect(onChange).toHaveBeenLastCalledWith(["Primeira editada"]);
    fireEvent.click(screen.getByRole("button", { name: "+ Conquista em uma linha" }));
    expect(onChange).toHaveBeenLastCalledWith(["Primeira editada", ""]);
  });

  it("shows a story as a card with the resume line, and editing it clears the 'new' mark", () => {
    const onChange = vi.fn();
    render(
      <Achievements
        initial={["Linha solta", story({ novo: true, resultado: "Reduzi o SLA", metrica: "de 12 h para 11 min", acao: "reescrevendo a carga", contexto: "relatórios atrasavam", tecnologias: ["Airflow"] })]}
        onChange={onChange}
      />,
    );
    const card = screen.getByRole("group", { name: "História 2" });
    expect(within(card).getByText("nova, revise")).toBeTruthy();
    expect(within(card).getByText("Reduzi o SLA de 12 h para 11 min, reescrevendo a carga (Airflow).")).toBeTruthy();
    expect((within(card).getByLabelText("Contexto (a situação antes)") as HTMLTextAreaElement).value).toBe("relatórios atrasavam");

    type(within(card).getByLabelText("Resultado (o que mudou)"), "Cortei o SLA");
    const last = () => onChange.mock.lastCall![0][1] as Historia;
    expect(last().resultado).toBe("Cortei o SLA");
    expect(last().novo).toBeUndefined();
    expect(within(card).queryByText("nova, revise")).toBeNull();

    type(within(card).getByLabelText("Número"), "90%");
    expect(last().metrica).toBe("90%");
    type(within(card).getByLabelText("Como (a ação)"), "com cache");
    expect(last().acao).toBe("com cache");
    type(within(card).getByLabelText("Contexto (a situação antes)"), "antes era lento");
    expect(last().contexto).toBe("antes era lento");
    type(within(card).getByLabelText("Tecnologias (separadas por vírgula)"), "Airflow, dbt,  Spark");
    expect(last().tecnologias).toEqual(["Airflow", "dbt", "Spark"]);
    expect(screen.getByText("Só o contexto não entra no currículo; ele ajuda a escrever o Sobre Mim.")).toBeTruthy();

    fireEvent.click(within(card).getByRole("button", { name: "Subir história 2" }));
    expect(onChange.mock.lastCall![0][0]).toMatchObject({ id: "h1" });
  });

  it("adds an empty story that asks to be filled", () => {
    const onChange = vi.fn();
    render(<Achievements initial={[]} onChange={onChange} />);
    fireEvent.click(screen.getByRole("button", { name: "+ História (contexto, ação, resultado)" }));
    const card = screen.getByRole("group", { name: "História 1" });
    expect(within(card).getByText("preencha a ação ou o resultado")).toBeTruthy();
    expect(within(card).queryByText("nova, revise")).toBeNull();
    expect(card.style.background).toBe("");
  });
});

describe("PecasEditor", () => {
  it("Campo is a typed input, or a text box when long or with a height, with help outside the label", () => {
    const aoMudar = vi.fn();
    const { rerender } = render(<Campo rotulo="E-mail" valor="a@x.com" tipo="email" aoMudar={aoMudar} />);
    const input = screen.getByLabelText("E-mail");
    expect(input.tagName).toBe("INPUT");
    expect(input.getAttribute("type")).toBe("email");
    type(input, "b@x.com");
    expect(aoMudar).toHaveBeenCalledWith("b@x.com");

    rerender(<Campo rotulo="Nome" valor="" aoMudar={aoMudar} ajuda="Como no documento." />);
    expect(screen.getByLabelText("Nome").getAttribute("type")).toBe("text");
    expect(screen.getByText("Como no documento.").closest("label")).toBeNull();

    rerender(<Campo rotulo="Resumo" valor="" aoMudar={aoMudar} linhas={4} />);
    expect(screen.getByLabelText("Resumo").getAttribute("rows")).toBe("4");
    rerender(<Campo rotulo="Resumo" valor="" aoMudar={aoMudar} longo />);
    const box = screen.getByLabelText("Resumo");
    expect(box.tagName).toBe("TEXTAREA");
    type(box, "Texto");
    expect(aoMudar).toHaveBeenLastCalledWith("Texto");
  });

  it("BotoesItem disables moving past the ends and names the buttons when asked", () => {
    const aoMover = vi.fn();
    const aoRemover = vi.fn();
    const { rerender } = render(<BotoesItem i={0} total={1} aoMover={aoMover} aoRemover={aoRemover} />);
    expect(screen.getByRole("button", { name: "Subir" }).hasAttribute("disabled")).toBe(true);
    expect(screen.getByRole("button", { name: "Descer" }).hasAttribute("disabled")).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "Remover" }));
    expect(aoRemover).toHaveBeenCalled();
    rerender(<BotoesItem i={1} total={3} nome="tópico" aoMover={aoMover} aoRemover={aoRemover} />);
    fireEvent.click(screen.getByRole("button", { name: "Subir tópico 2" }));
    fireEvent.click(screen.getByRole("button", { name: "Descer tópico 2" }));
    expect(aoMover.mock.calls).toEqual([[0], [2]]);
  });

  it("Secao is open by default and only shows the add button when it can add", () => {
    const aoAdicionar = vi.fn();
    const { container, rerender } = render(<Secao titulo="Projetos">conteúdo</Secao>);
    expect(container.querySelector("details")!.open).toBe(true);
    expect(screen.queryByRole("button")).toBeNull();
    rerender(
      <Secao titulo="Projetos" aberta={false} aoAdicionar={aoAdicionar} rotuloAdicionar="+ Projeto">
        conteúdo
      </Secao>,
    );
    expect(container.querySelector("details")!.open).toBe(false);
    fireEvent.click(screen.getByRole("button", { name: "+ Projeto" }));
    expect(aoAdicionar).toHaveBeenCalled();
    rerender(
      <Secao titulo="Projetos" aoAdicionar={aoAdicionar}>
        conteúdo
      </Secao>,
    );
    expect(screen.getByRole("button", { name: "+ Adicionar" })).toBeTruthy();
  });

  it("ListaTextos edits, moves, removes and adds lines", () => {
    const aoMudar = vi.fn();
    render(<ListaTextos itens={["a", "b"]} rotulo="Tópico" linhas={2} placeholder="Ex." aoMudar={aoMudar} />);
    const first = screen.getByLabelText("Tópico 1");
    expect(first.getAttribute("rows")).toBe("2");
    expect(first.getAttribute("placeholder")).toBe("Ex.");
    type(first, "a2");
    fireEvent.click(screen.getByRole("button", { name: "Subir tópico 2" }));
    fireEvent.click(screen.getByRole("button", { name: "Remover tópico 1" }));
    fireEvent.click(screen.getByRole("button", { name: "+ Tópico" }));
    expect(aoMudar.mock.calls.map((c) => c[0])).toEqual([["a2", "b"], ["b", "a"], ["b"], ["a", "b", ""]]);
  });
});
