import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import FilterPill, { followTop } from "@/components/FilterPill";
import MatchChips from "@/components/MatchChips";
import OptionPicker from "@/components/OptionPicker";
import PageHeader from "@/components/PageHeader";

const opts = (n: number) => Array.from({ length: n }, (_, i) => ({ value: `v${i}`, label: `Opção ${i}`, count: i }));
const names = () => screen.getAllByRole("checkbox").map((c) => c.closest("label")!.textContent);

describe("OptionPicker", () => {
  it("shows a few options with their counts, the marked first, and no search for a short list", () => {
    const onToggle = vi.fn();
    render(
      <OptionPicker title="Contrato" options={opts(3)} selected={["v2"]} onToggle={onToggle} onClear={vi.fn()} onDone={vi.fn()} resultCount={1} heading="h3" />,
    );
    expect(screen.getByRole("heading", { level: 3, name: "Contrato" })).toBeTruthy();
    expect(screen.getByText("1 marcada")).toBeTruthy();
    expect(names()).toEqual(["Opção 22", "Opção 00", "Opção 11"]);
    expect(screen.queryByRole("searchbox")).toBeNull();
    expect(screen.queryByRole("button", { name: /Fechar/ })).toBeNull();
    // an option no job has is dimmed, unless marked
    expect(screen.getByRole("checkbox", { name: /Opção 0/ }).closest("label")!.className).toContain("opcao-vazia");
    fireEvent.click(screen.getByRole("checkbox", { name: /Opção 1/ }));
    expect(onToggle).toHaveBeenCalledWith("v1");
    expect(screen.getByRole("button", { name: "Ver 1 vaga" })).toBeTruthy();
  });

  it("keeps the order while open: a click does not move the option, the next opening puts the marked first", () => {
    const props = { title: "Contrato", options: opts(3), onToggle: vi.fn(), onClear: vi.fn(), onDone: vi.fn(), resultCount: 1 };
    const { rerender, unmount } = render(<OptionPicker {...props} selected={["v2"]} />);
    rerender(<OptionPicker {...props} selected={["v2", "v0"]} />);
    expect(names()).toEqual(["Opção 22", "Opção 00", "Opção 11"]);
    rerender(<OptionPicker {...props} selected={["v0"]} />);
    expect(names()).toEqual(["Opção 22", "Opção 00", "Opção 11"]);
    unmount();
    render(<OptionPicker {...props} selected={["v0"]} />);
    expect(names()).toEqual(["Opção 00", "Opção 11", "Opção 22"]);
  });

  it("searches, shows 6 and 'Mostrar mais', and has Limpar and 'Ver N vagas'", () => {
    const onClear = vi.fn();
    const onDone = vi.fn();
    const onClose = vi.fn();
    render(
      <OptionPicker
        title="Stack"
        options={[...opts(9), { value: "x", label: "Sem contagem" }]}
        selected={[]}
        onToggle={vi.fn()}
        onClear={onClear}
        onDone={onDone}
        onClose={onClose}
        resultCount={12}
        note="A vaga precisa pedir todas."
        extra={<span>extra</span>}
      />,
    );
    expect(screen.getByRole("heading", { level: 2, name: "Stack" })).toBeTruthy();
    expect(screen.getByText("0 marcadas")).toBeTruthy();
    expect(screen.getByText("A vaga precisa pedir todas.")).toBeTruthy();
    expect(screen.getByText("extra")).toBeTruthy();
    expect(names()).toHaveLength(6);
    fireEvent.click(screen.getByRole("button", { name: "Mostrar mais 4" }));
    expect(names()).toHaveLength(10);
    expect(names().at(-1)).toBe("Sem contagem");
    fireEvent.click(screen.getByRole("button", { name: "Mostrar menos" }));
    expect(names()).toHaveLength(6);
    fireEvent.change(screen.getByLabelText("Procurar em Stack"), { target: { value: "opção 8" } });
    expect(names()).toEqual(["Opção 88"]);
    expect(screen.queryByRole("button", { name: /Mostrar/ })).toBeNull();
    fireEvent.change(screen.getByLabelText("Procurar em Stack"), { target: { value: " nada " } });
    expect(screen.getByText("Nenhuma opção com “nada”.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Limpar" }));
    fireEvent.click(screen.getByRole("button", { name: "Ver 12 vagas" }));
    fireEvent.click(screen.getByRole("button", { name: "Fechar Stack" }));
    expect([onClear.mock.calls.length, onDone.mock.calls.length, onClose.mock.calls.length]).toEqual([1, 1, 1]);
  });

  it("a single choice is a radio list without the marked count", () => {
    render(<OptionPicker title="Publicada" single options={opts(2)} selected={["v1"]} onToggle={vi.fn()} onClear={vi.fn()} onDone={vi.fn()} resultCount={0} />);
    const radios = screen.getAllByRole("radio") as HTMLInputElement[];
    expect(radios.map((r) => r.checked)).toEqual([true, false]);
    expect(radios[0].name).toBe(radios[1].name);
    expect(screen.queryByText(/marcada/)).toBeNull();
    expect(screen.getByRole("button", { name: "Ver 0 vagas" })).toBeTruthy();
  });
});

describe("FilterPill", () => {
  afterEach(() => {
    delete (window as { matchMedia?: unknown }).matchMedia;
    delete (window as { ResizeObserver?: unknown }).ResizeObserver;
  });
  const Pill = ({ open, onOpenChange = vi.fn(), count = 0 }: { open: boolean; onOpenChange?: (o: boolean) => void; count?: number }) => (
    <FilterPill label="Empresa" count={count} open={open} onOpenChange={onOpenChange}>
      <p>lista</p>
    </FilterPill>
  );

  it("anchors the list under the pill, in page coordinates, kept inside the window", () => {
    const { rerender } = render(<Pill open={false} count={2} />);
    const pill = screen.getByRole("button", { name: /Empresa/ });
    expect(pill.textContent).toBe("Empresa · 2");
    expect(pill.className).toContain("pilula-ativa");
    vi.spyOn(pill, "getBoundingClientRect").mockReturnValue({ left: 900, bottom: 100 } as DOMRect);
    Object.assign(window, { innerWidth: 1000, scrollY: 50, scrollX: 0 });
    rerender(<Pill open count={2} />);
    const list = screen.getByRole("dialog", { name: "Empresa" });
    expect(list.className).toBe("popover");
    expect(list.parentElement).toBe(document.body);
    // 900 + 400 would leave the window: it moves left to 1000 - 400 - 14
    expect([list.style.top, list.style.left, list.style.width]).toEqual(["158px", "586px", "400px"]);
    act(() => void window.dispatchEvent(new Event("resize")));
    expect(screen.getByRole("dialog")).toBeTruthy();
    rerender(<Pill open={false} />);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("follows the pill of the sticky bar on scroll instead of floating away from it", () => {
    const { rerender } = render(<Pill open={false} />);
    const pill = screen.getByRole("button", { name: /Empresa/ });
    const rect = vi.spyOn(pill, "getBoundingClientRect").mockReturnValue({ left: 20, bottom: 60 } as DOMRect);
    Object.assign(window, { innerWidth: 1000, innerHeight: 800, scrollY: 1000, scrollX: 0 });
    rerender(<Pill open />);
    const list = screen.getByRole("dialog", { name: "Empresa" });
    expect(list.style.top).toBe("1068px");
    // scrolling up while the bar stays stuck at the top: the list goes up with the pill
    Object.assign(window, { scrollY: 400 });
    act(() => void window.dispatchEvent(new Event("scroll")));
    expect(list.style.top).toBe("468px");
    // the bar back in its place lower on the page: still right under the pill
    rect.mockReturnValue({ left: 20, bottom: 300 } as DOMRect);
    Object.assign(window, { scrollY: 0 });
    act(() => void window.dispatchEvent(new Event("scroll")));
    expect(list.style.top).toBe("308px");
  });

  it("followTop: a short list stays under the pill; a tall one scrolls to its end, never below the pill", () => {
    expect(followTop(null, 500, 2000, 0, 800)).toBe(500);
    // a list that fits on screen under the pill: always under it
    expect(followTop(900, 500, 300, 400, 800)).toBe(500);
    // tall list (2000px), page scrolled down: stays put until its end is in view...
    expect(followTop(500, 900, 2000, 400, 800)).toBe(500);
    // ...then keeps its end at the bottom of the screen
    expect(followTop(500, 2900, 2000, 2000, 800)).toBe(786);
    // scrolling back up: never below the pill
    expect(followTop(786, 300, 2000, 0, 800)).toBe(300);
  });

  it("on phones is a bottom sheet over a dimmed page, scrolling with the page when taller than the screen", () => {
    window.matchMedia = vi.fn(() => ({ matches: true }) as MediaQueryList);
    let watched: (() => void) | null = null;
    const disconnect = vi.fn();
    window.ResizeObserver = class {
      constructor(fn: () => void) {
        watched = fn;
      }
      observe() {}
      disconnect = disconnect;
    } as unknown as typeof ResizeObserver;
    Object.assign(window, { innerHeight: 800, scrollY: 300 });
    const { unmount } = render(<Pill open />);
    const sheet = screen.getByRole("dialog", { name: "Empresa" });
    expect(sheet.className).toBe("folha");
    expect(sheet.style.position).toBe("");
    expect(document.querySelector(".veu")).toBeTruthy();
    vi.spyOn(sheet, "offsetHeight", "get").mockReturnValue(1200);
    act(() => watched!());
    expect([sheet.style.position, sheet.style.top]).toEqual(["absolute", "300px"]);
    unmount();
    expect(disconnect).toHaveBeenCalled();
  });

  it("closes on Escape (back to the pill) and on a click outside, not inside", () => {
    const onOpenChange = vi.fn();
    render(<Pill open onOpenChange={onOpenChange} />);
    fireEvent.mouseDown(screen.getByText("lista"));
    fireEvent.mouseDown(screen.getByRole("button", { name: /Empresa/ }));
    fireEvent.keyDown(document, { key: "a" });
    expect(onOpenChange).not.toHaveBeenCalled();
    fireEvent.mouseDown(document.body);
    expect(onOpenChange).toHaveBeenLastCalledWith(false);
    fireEvent.keyDown(document, { key: "Escape" });
    expect(onOpenChange).toHaveBeenCalledTimes(2);
    expect(document.activeElement).toBe(screen.getByRole("button", { name: /Empresa/ }));
    fireEvent.click(screen.getByRole("button", { name: /Empresa/ }));
    expect(onOpenChange).toHaveBeenLastCalledWith(false);
  });
});

describe("MatchChips", () => {
  it("says why a job was discarded, or that it matched by a near track, as a label and a chip", () => {
    const { container, rerender } = render(<MatchChips vaga={{ status: "Não aderente", match_rule: "salary", motivo: "R$ 3 mil" }} />);
    expect(container.textContent).toBe("Descartada por:salário");
    expect(screen.getByText("salário").className).toContain("etiqueta-descarte");
    rerender(<MatchChips vaga={{ status: "Não aderente", match_rule: "closed", motivo: "" }} />);
    expect(screen.getByText("vaga encerrada").getAttribute("title")).toBeNull();
    rerender(<MatchChips vaga={{ status: "Não aderente", match_rule: "", motivo: "" }} />);
    expect(container.textContent).toBe("Descartada");
    rerender(<MatchChips vaga={{ status: "Nova", match_rule: "related_track", motivo: "" }} />);
    expect(container.textContent).toBe("função próxima");
    expect(screen.getByText("função próxima").getAttribute("title")).toBeNull();
    rerender(<MatchChips vaga={{ status: "Nova", match_rule: "match", motivo: "" }} />);
    expect(container.textContent).toBe("");
  });
});

describe("PageHeader", () => {
  it("has the title, a line of context, the main action and more head content", () => {
    const { container } = render(
      <PageHeader title="Sites" context="12 empresas" action={<button>Novo</button>} help={<span>ajuda</span>}>
        <p>ferramentas</p>
      </PageHeader>,
    );
    expect(container.firstElementChild!.className).toBe("page-head");
    expect(screen.getByRole("heading", { level: 1, name: "Sites" })).toBeTruthy();
    expect(within(container).getByText("12 empresas")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Novo" })).toBeTruthy();
    expect(screen.getByText("ajuda")).toBeTruthy();
    expect(screen.getByText("ferramentas")).toBeTruthy();
    const { container: bare } = render(<PageHeader title="Só o título" />);
    expect(bare.querySelectorAll("p")).toHaveLength(0);
  });
});
