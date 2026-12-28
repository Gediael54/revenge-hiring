import { cleanup, act, fireEvent, render, screen } from "@testing-library/react";
import { beforeAll, describe, expect, it, vi } from "vitest";

let pathname = "/";
vi.mock("next/navigation", () => ({ usePathname: () => pathname }));
vi.mock("@/app/acoes", () => ({ sair: vi.fn() }));

import CornerMenu from "@/components/CornerMenu";
import ConfirmButton from "@/components/ConfirmButton";
import { EsqueletoFormulario, EsqueletoLista, EsqueletoVaga, EsqueletoVagas, Bloco } from "@/components/Esqueleto";
import Etiqueta from "@/components/Etiqueta";
import { AvatarVaga, Canteiro, CenaLogin, CopaCabecalho, FaixaFlores, Folha, TucanoCarteiro } from "@/components/Floresta";
import JobFacts from "@/components/JobFacts";
import Menu, { ADMIN_MENU, ativo, MENU } from "@/components/Menu";
import Notice from "@/components/Notice";

// jsdom has no modal dialogs: a minimal stand-in that only toggles the open attribute
beforeAll(() => {
  HTMLDialogElement.prototype.showModal = function (this: HTMLDialogElement) {
    this.setAttribute("open", "");
  };
  HTMLDialogElement.prototype.close = function (this: HTMLDialogElement) {
    this.removeAttribute("open");
  };
});

describe("Notice", () => {
  it("announces errors as alerts and the other tones as status, with a screen-reader label", () => {
    const { rerender } = render(<Notice tone="error">Falhou</Notice>);
    expect(screen.getByRole("alert").textContent).toBe("!Atenção: Falhou");
    rerender(<Notice tone="success">Feito</Notice>);
    expect(screen.getByRole("status").textContent).toBe("✓Pronto: Feito");
    rerender(<Notice tone="warning">Cuidado</Notice>);
    expect(screen.getByRole("status").textContent).toBe("!Aviso: Cuidado");
    rerender(<Notice tone="info">Dica</Notice>);
    expect(screen.getByRole("status").textContent).toBe("iInfo: Dica");
  });
});

describe("Etiqueta", () => {
  it("shows the label before the value and only adds a color class when asked", () => {
    const { container, rerender } = render(<Etiqueta rotulo="Nível" valor="Sênior" />);
    expect(container.textContent).toBe("Nível: Sênior");
    expect(container.firstElementChild!.className).not.toContain("etiqueta-");
    rerender(<Etiqueta rotulo="Frente" valor="Dados" cor="verde" />);
    expect(container.firstElementChild!.className).toContain("etiqueta-verde");
  });
});

describe("JobFacts", () => {
  it("lists each fact as a term and its value, tinted by tone", () => {
    render(
      <JobFacts
        facts={[
          { label: "Salário", value: "R$ 9 mil", tone: "green" },
          { label: "Contrato", value: "CLT", tone: "flower" },
          { label: "Local", value: "SP" },
        ]}
      />,
    );
    const terms = screen.getAllByRole("term").map((t) => t.textContent);
    expect(terms).toEqual(["Salário", "Contrato", "Local"]);
    expect(screen.getAllByRole("definition").map((d) => d.textContent)).toEqual(["R$ 9 mil", "CLT", "SP"]);
    const boxes = screen.getAllByRole("term").map((t) => (t.parentElement as HTMLElement).style.background);
    expect(boxes).toEqual(["var(--musgo-claro)", "var(--flor-claro)", ""]);
  });
});

describe("Menu", () => {
  it("treats an open job as Vagas and the rest by path prefix", () => {
    expect(ativo("/", "/")).toBe(true);
    expect(ativo("/vagas/12", "/")).toBe(true);
    expect(ativo("/publicacoes", "/")).toBe(false);
    expect(ativo("/publicacoes", "/publicacoes")).toBe(true);
    expect(ativo("/publicacoes/7", "/publicacoes")).toBe(true);
    expect(ativo("/publicacoesx", "/publicacoes")).toBe(false);
  });

  it("marks only the current section as the current page", () => {
    pathname = "/sites";
    render(<Menu />);
    expect(screen.getAllByRole("link").map((l) => l.textContent)).toEqual(MENU.map((m) => m.rotulo));
    cleanup();
    render(<Menu admin />);
    expect(screen.getAllByRole("link").map((l) => l.textContent)).toEqual([...MENU, ...ADMIN_MENU].map((m) => m.rotulo));
    const current = screen.getByRole("link", { name: "Sites de carreira" });
    expect(current.getAttribute("aria-current")).toBe("page");
    expect(current.className).toContain("ativo");
    expect(screen.getByRole("link", { name: "Vagas" }).getAttribute("aria-current")).toBeNull();
    pathname = "/";
  });
});

describe("Esqueleto", () => {
  it("announces what is loading while busy", () => {
    const { container, unmount } = render(<EsqueletoVagas />);
    expect(container.querySelector("[aria-busy=true]")).toBeTruthy();
    expect(screen.getByText("Carregando vagas…")).toBeTruthy();
    expect(screen.getByText("Vagas")).toBeTruthy();
    unmount();

    render(<EsqueletoLista texto="Publicações" />);
    expect(screen.getByText("Carregando publicações…")).toBeTruthy();
    expect(screen.getByText("Publicações").previousElementSibling!.className).toContain("w-48");
  });

  it("has a form and a single-job variant, and a plain block", () => {
    const { unmount } = render(<EsqueletoFormulario texto="Perfil" />);
    expect(screen.getByText("Carregando perfil…")).toBeTruthy();
    expect(screen.getByText("Perfil").previousElementSibling!.className).toContain("w-60");
    unmount();
    render(<EsqueletoVaga />);
    expect(screen.getByText("Carregando a vaga…")).toBeTruthy();
    const { container } = render(<Bloco style={{ height: 7 }} />);
    const block = container.firstElementChild as HTMLElement;
    expect(block.className).toBe("animate-pulse rounded-lg ");
    expect(block.style.height).toBe("7px");
  });
});

describe("Floresta", () => {
  it("draws every scene as decoration hidden from screen readers", () => {
    for (const Scene of [Folha, CopaCabecalho, CenaLogin, Canteiro, TucanoCarteiro, FaixaFlores]) {
      const { container, unmount } = render(<Scene />);
      expect(container.firstElementChild!.getAttribute("aria-hidden")).toBe("true");
      unmount();
    }
  });

  it("sizes the leaf and shifts the back canopy layer down", () => {
    const { container } = render(<Folha tamanho={18} />);
    expect(container.querySelector("svg")!.getAttribute("width")).toBe("18");
    const copa = render(<CopaCabecalho />).container.querySelectorAll("path");
    expect(copa[0].getAttribute("d")).toContain("C60 52 120 82 180 57");
    expect(copa[0].getAttribute("d")).toContain("C1340 52");
    expect(copa[1].getAttribute("d")).toContain("C60 40 120 70 180 45");
    expect(copa[1].getAttribute("d")).toContain("C1340 40");
  });

  it("picks the job avatar by id and greys it out when the job was discarded", () => {
    const fill = (id: number, apagado?: boolean) =>
      render(<AvatarVaga id={id} apagado={apagado} />).container.querySelector("circle")!.getAttribute("fill");
    expect(fill(0)).toBe("#e9c46a");
    expect(fill(1)).toBe("#9fd6cf");
    expect(fill(-2)).toBe("#f4a259");
    expect(fill(7)).toBe("#f28482");
    expect(fill(4)).toBe("#e9c46a");
    expect(fill(1, true)).toBe("#e5e2d3");
  });
});

describe("ConfirmButton", () => {
  const setup = (danger?: boolean) => {
    const onConfirm = vi.fn();
    render(
      <ConfirmButton label="Apagar" title="Apagar tudo?" message="Não dá para desfazer." confirmLabel="Sim, apagar" onConfirm={onConfirm} danger={danger} />,
    );
    const dialog = document.querySelector("dialog")!;
    return { onConfirm, dialog };
  };

  it("asks first and only confirms on the confirm button", () => {
    const { onConfirm, dialog } = setup(true);
    const trigger = screen.getByRole("button", { name: "Apagar" });
    expect(trigger.className).toBe("botao");
    expect(dialog.hasAttribute("open")).toBe(false);
    fireEvent.click(trigger);
    expect(dialog.hasAttribute("open")).toBe(true);
    expect(dialog.getAttribute("aria-label")).toBe("Apagar tudo?");
    expect(dialog.textContent).toContain("Não dá para desfazer.");

    fireEvent.click(screen.getByRole("button", { name: "Cancelar" }));
    expect(dialog.hasAttribute("open")).toBe(false);
    expect(onConfirm).not.toHaveBeenCalled();

    fireEvent.click(trigger);
    const confirm = screen.getByRole("button", { name: "Sim, apagar" });
    expect(confirm.style.background).toBe("var(--perigo)");
    fireEvent.click(confirm);
    expect(onConfirm).toHaveBeenCalledTimes(1);
    expect(dialog.hasAttribute("open")).toBe(false);
  });

  it("closes on a backdrop click but not on a click inside the box", () => {
    const { onConfirm, dialog } = setup();
    fireEvent.click(screen.getByRole("button", { name: "Apagar" }));
    expect(screen.getByRole("button", { name: "Sim, apagar" }).getAttribute("style")).toBeNull();
    fireEvent.click(screen.getByText("Não dá para desfazer."));
    expect(dialog.hasAttribute("open")).toBe(true);
    fireEvent.click(dialog);
    expect(dialog.hasAttribute("open")).toBe(false);
    expect(onConfirm).not.toHaveBeenCalled();
  });
});

describe("CornerMenu", () => {
  const toggle = () => screen.getByRole("button", { name: /Menu|Fechar/ });

  it("holds the brand, the signposts and the account, always in view", () => {
    render(<CornerMenu email="ana@x.com" />);
    const nav = screen.getByRole("navigation", { name: "Menu principal" });
    expect(nav.textContent).toContain("Revenge Hiring");
    expect(screen.getAllByRole("link").map((a) => a.textContent)).toEqual(["Vagas", "Publicações do LinkedIn", "Sites de carreira", "Meu perfil"]);
    expect(screen.getByRole("link", { name: "Publicações do LinkedIn" }).getAttribute("href")).toBe("/publicacoes");
    expect(screen.getByRole("link", { name: "Meu perfil" }).getAttribute("href")).toBe("/perfil");
    expect(screen.getByRole("button", { name: "Sair" })).toBeTruthy();
    expect(screen.getByText("Conta: ana@x.com")).toBeTruthy();
    expect(screen.getByText("A").getAttribute("title")).toBe("ana@x.com");
  });

  it("on phones opens the signposts under the bar, in the flow, and closes them on the next page", () => {
    const { rerender } = render(<CornerMenu email="" />);
    expect(screen.getByText("?")).toBeTruthy();
    const body = document.getElementById("canto-menu")!;
    expect(body.className).toContain("max-md:hidden");
    fireEvent.click(toggle());
    expect(toggle().getAttribute("aria-expanded")).toBe("true");
    expect(toggle().textContent).toBe("✕ Fechar");
    expect(body.className).not.toContain("max-md:hidden");
    pathname = "/sites";
    act(() => rerender(<CornerMenu email="" />));
    expect(toggle().getAttribute("aria-expanded")).toBe("false");
    expect(screen.getByRole("link", { name: "Sites de carreira" }).getAttribute("aria-current")).toBe("page");
    fireEvent.click(toggle());
    fireEvent.click(toggle());
    expect(toggle().textContent).toBe("☰ Menu");
    pathname = "/";
  });
});
