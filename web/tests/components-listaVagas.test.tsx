import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Vaga } from "@/lib/tipos";

const mudarStatus = vi.fn<(id: number, s: string) => Promise<object>>(async () => ({}));
const replace = vi.fn();
let search = new URLSearchParams();
vi.mock("@/app/acoes", () => ({ mudarStatus: (id: number, s: string) => mudarStatus(id, s) }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: vi.fn(), replace }),
  usePathname: () => "/",
  useSearchParams: () => search,
}));
vi.mock("next/link", () => ({
  default: ({ href, children, ...r }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...r}>
      {children}
    </a>
  ),
}));

import ListaVagas from "@/components/ListaVagas";

const job = (id: number, v: Partial<Vaga> = {}): Vaga => ({
  id, perfil_id: "p", coletada_em: "2026-12-15", url: `https://x/${id}`, titulo: `Vaga ${id}`, empresa: "Itaú", tipo: "Remoto",
  localizacao: "SP", senioridade: "Pleno", atividades: "", requisitos: "", beneficios: "", salario: "", plano_saude: "",
  contrato: "", frente: "", origem: "Gupy", tipo_fonte: "", idioma: "pt", aderente: true, motivo: "", sobre_mim: "",
  curriculo: null, curriculo_editado: null, curriculo_link: null, status: "Nova", notas: "", ...v,
});

const jobs: Vaga[] = [
  job(101, { titulo: "Engenheiro de Dados", empresa: "Itaú", requisitos: "Python e Airflow", origem: "LinkedIn", senioridade: "Sênior" }),
  job(102, { titulo: "Backend Go", empresa: "Nubank", requisitos: "Go e Kafka", origem: "Gupy" }),
  job(103, { titulo: "Analista BI", empresa: "Nubank", requisitos: "Python", origem: "Gupy", status: "Candidatei" }),
];

const count = () => screen.getByText(/^\d+ vagas?$/).textContent;
const titles = () => screen.getAllByRole("link", { name: /^(Engenheiro|Backend|Analista|Vaga)/ }).map((a) => a.textContent);

beforeEach(() => {
  vi.clearAllMocks();
  localStorage.clear();
  search = new URLSearchParams();
});
afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  delete (window as { matchMedia?: unknown }).matchMedia;
});

describe("ListaVagas search in the URL", () => {
  it("puts the typed search in the URL 400 ms after the last key, and removes it when cleared", () => {
    vi.useFakeTimers();
    search = new URLSearchParams("perfil=p1");
    const { rerender } = render(<ListaVagas vagas={jobs} />);
    act(() => vi.advanceTimersByTime(400));
    expect(replace).not.toHaveBeenCalled(); // nothing typed, nothing in the URL

    fireEvent.change(screen.getByLabelText("Buscar"), { target: { value: "python" } });
    act(() => vi.advanceTimersByTime(399));
    expect(replace).not.toHaveBeenCalled();
    act(() => vi.advanceTimersByTime(1));
    expect(replace).toHaveBeenCalledWith("/?perfil=p1&q=python", { scroll: false });

    // the server answers with the URL holding the search: nothing more to do
    replace.mockClear();
    search = new URLSearchParams("perfil=p1&q=python");
    rerender(<ListaVagas vagas={jobs} />);
    act(() => vi.advanceTimersByTime(400));
    expect(replace).not.toHaveBeenCalled();

    fireEvent.change(screen.getByLabelText("Buscar"), { target: { value: "" } });
    act(() => vi.advanceTimersByTime(400));
    expect(replace).toHaveBeenCalledWith("/?perfil=p1", { scroll: false });
  });

  it("starts with the search it was opened with", () => {
    render(<ListaVagas vagas={jobs} buscaInicial="kafka" />);
    expect((screen.getByLabelText("Buscar") as HTMLInputElement).value).toBe("kafka");
    expect(screen.getByText("1 ativo")).toBeTruthy();
  });
});

describe("ListaVagas preferences kept in the browser", () => {
  it("restores the order, the benefits and the hidden companies", () => {
    localStorage.setItem("ordem-vagas", "empresa");
    localStorage.setItem("beneficios-quero", JSON.stringify(["odonto"]));
    localStorage.setItem("empresas-filtro", JSON.stringify({ lista: ["Nubank"], modo: "sem" }));
    render(<ListaVagas vagas={[...jobs, job(104, { empresa: "Ambev", beneficios: "odontológico" })]} />);
    expect((screen.getByLabelText("Ordenar por") as HTMLSelectElement).value).toBe("empresa");
    expect(screen.getByText("Benefícios escolhidos (1)")).toBeTruthy();
    expect(screen.getByText("Sem 1 empresa")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Tirar Nubank" }).textContent).toBe("sem Nubank ✕");
    expect(titles()).toEqual(["Vaga 104"]);
  });

  it("reads any other company mode as 'only these', and ignores an unknown order or empty lists", () => {
    localStorage.setItem("ordem-vagas", "aleatoria");
    localStorage.setItem("beneficios-quero", "[]");
    localStorage.setItem("empresas-filtro", JSON.stringify({ lista: ["Nubank", "Itaú"], modo: "outro" }));
    render(<ListaVagas vagas={jobs} />);
    expect((screen.getByLabelText("Ordenar por") as HTMLSelectElement).value).toBe("recentes");
    expect(screen.getByText("Escolher benefícios…")).toBeTruthy();
    expect(screen.getByText("Só 2 empresas")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Tirar Itaú" }).textContent).toBe("Itaú ✕");
  });

  it("ignores a company filter without a list", () => {
    localStorage.setItem("empresas-filtro", JSON.stringify({ lista: [], modo: "sem" }));
    const { unmount } = render(<ListaVagas vagas={jobs} />);
    expect(screen.getByText("Escolher empresas…")).toBeTruthy();
    unmount();
    localStorage.setItem("empresas-filtro", JSON.stringify({ modo: "sem" }));
    render(<ListaVagas vagas={jobs} />);
    expect(screen.getByText("Escolher empresas…")).toBeTruthy();
  });

  it("saves the chosen order", () => {
    render(<ListaVagas vagas={jobs} />);
    fireEvent.change(screen.getByLabelText("Ordenar por"), { target: { value: "titulo" } });
    expect(localStorage.getItem("ordem-vagas")).toBe("titulo");
    expect(titles()).toEqual(["Analista BI", "Backend Go", "Engenheiro de Dados"]);
  });

  it("keeps working when the browser blocks storage", () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    render(<ListaVagas vagas={jobs} />);
    fireEvent.change(screen.getByLabelText("Ordenar por"), { target: { value: "titulo" } });
    expect(titles()).toEqual(["Analista BI", "Backend Go", "Engenheiro de Dados"]);
    fireEvent.click(screen.getByRole("checkbox", { name: "Odontológico" }));
    expect(screen.getByText("0 vagas")).toBeTruthy();
  });
});

describe("ListaVagas filters", () => {
  it("open and close below the sidebar width", () => {
    render(<ListaVagas vagas={jobs} />);
    const toggle = screen.getByRole("button", { name: /^Filtros/ });
    expect(toggle.getAttribute("aria-expanded")).toBe("false");
    expect(toggle.textContent).toContain("Abrir ▼");
    expect(document.getElementById("filtros-campos")!.className).toContain("hidden");
    fireEvent.click(toggle);
    expect(toggle.getAttribute("aria-expanded")).toBe("true");
    expect(toggle.textContent).toContain("Fechar ▲");
    expect(document.getElementById("filtros-campos")!.className).toContain("flex");
  });

  it("move into the site's sidebar on wide screens, and back when the screen narrows", () => {
    const listeners: (() => void)[] = [];
    const mq = {
      matches: true,
      addEventListener: (_: string, fn: () => void) => listeners.push(fn),
      removeEventListener: vi.fn(),
    };
    window.matchMedia = vi.fn(() => mq as unknown as MediaQueryList);
    const sidebar = document.createElement("div");
    sidebar.id = "filtros-lateral";
    document.body.appendChild(sidebar);

    const { container, unmount } = render(<ListaVagas vagas={jobs} />);
    expect(window.matchMedia).toHaveBeenCalledWith("(min-width: 768px)");
    const filters = within(sidebar).getByRole("region", { name: "Filtros" });
    expect(filters.className).toContain("filtros-lateral");
    // always open in the sidebar: a heading, no toggle that does nothing
    expect(within(filters).getByRole("heading", { name: /^Filtros/ })).toBeTruthy();
    expect(within(filters).queryByRole("button", { name: /^Filtros/ })).toBeNull();
    expect(document.getElementById("filtros-campos")!.className).toContain("flex");
    expect(container.querySelector("[aria-label=Filtros]")).toBeNull();

    mq.matches = false;
    act(() => listeners.forEach((fn) => fn()));
    expect(sidebar.children).toHaveLength(0);
    expect(container.querySelector("[aria-label=Filtros]")!.className).toContain("painel");

    unmount();
    expect(mq.removeEventListener).toHaveBeenCalledWith("change", listeners[0]);
    sidebar.remove();
  });

  it("pick companies to show or to hide, searched by name", () => {
    render(<ListaVagas vagas={jobs} />);
    const companies = screen.getByRole("group", { name: "Empresas" });
    expect(within(companies).getAllByRole("checkbox").map((c) => c.parentElement!.textContent)).toEqual(["Nubank2", "Itaú1"]);
    fireEvent.change(screen.getByLabelText("Procurar empresa"), { target: { value: " ITA " } });
    expect(within(companies).getAllByRole("checkbox")).toHaveLength(1);
    fireEvent.click(within(companies).getByRole("checkbox", { name: /Itaú/ }));
    expect(screen.getByText("Só 1 empresa")).toBeTruthy();
    expect(titles()).toEqual(["Engenheiro de Dados"]);

    // a checked company stays listed even when the search does not match it
    fireEvent.change(screen.getByLabelText("Procurar empresa"), { target: { value: "nub" } });
    expect(within(companies).getAllByRole("checkbox")).toHaveLength(2);
    fireEvent.click(within(companies).getByRole("checkbox", { name: /Nubank/ }));
    expect(screen.getByText("Só 2 empresas")).toBeTruthy();
    expect(localStorage.getItem("empresas-filtro")).toBe(JSON.stringify({ lista: ["Itaú", "Nubank"], modo: "so" }));

    fireEvent.click(screen.getByRole("radio", { name: "Esconder as marcadas" }));
    expect(screen.getByText("Sem 2 empresas")).toBeTruthy();
    expect(screen.getByText("0 vagas")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Tirar Nubank" }));
    expect(screen.getByText("Sem 1 empresa")).toBeTruthy();
    expect(titles()).toEqual(["Analista BI", "Backend Go"]);
    fireEvent.click(screen.getByRole("radio", { name: "Só as marcadas" }));
    expect(titles()).toEqual(["Engenheiro de Dados"]);
    fireEvent.click(within(companies).getByRole("checkbox", { name: /Itaú/ }));
    expect(screen.getByText("Escolher empresas…")).toBeTruthy();
  });

  it("filter by hiring platform and seniority", () => {
    render(<ListaVagas vagas={jobs} />);
    const platform = screen.getByLabelText("Plataforma de contratação") as HTMLSelectElement;
    expect([...platform.options].map((o) => o.textContent)).toEqual(["Qualquer plataforma", "Gupy (2)", "LinkedIn (1)"]);
    fireEvent.change(platform, { target: { value: "LinkedIn" } });
    expect(titles()).toEqual(["Engenheiro de Dados"]);
    fireEvent.change(platform, { target: { value: "" } });

    const level = screen.getByLabelText("Senioridade") as HTMLSelectElement;
    expect([...level.options].map((o) => o.textContent)).toEqual(["Qualquer senioridade", "Pleno (2)", "Sênior (1)"]);
    fireEvent.change(level, { target: { value: "Pleno" } });
    expect(titles()).toEqual(["Analista BI", "Backend Go"]);
  });

  it("filter by the stack read from the requirements", () => {
    render(<ListaVagas vagas={jobs} />);
    const stack = screen.getByRole("group", { name: /Tecnologias que a vaga pede/ });
    fireEvent.change(screen.getByLabelText("Procurar tecnologia"), { target: { value: "air" } });
    const options = within(stack).getAllByRole("checkbox");
    expect(options.map((c) => c.parentElement!.textContent)).toEqual(["Airflow1"]);
    fireEvent.click(options[0]);
    expect(screen.getByText("Stack escolhida (1)")).toBeTruthy();
    expect(titles()).toEqual(["Engenheiro de Dados"]);
    fireEvent.change(screen.getByLabelText("Procurar tecnologia"), { target: { value: "" } });
    fireEvent.click(within(stack).getByRole("checkbox", { name: /Go/ }));
    expect(screen.getByText("0 vagas")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Tirar Airflow" }));
    expect(titles()).toEqual(["Backend Go"]);
    fireEvent.click(screen.getByRole("button", { name: "Limpar filtros" }));
    expect(screen.getByText("Escolher tecnologias…")).toBeTruthy();
    expect(count()).toBe("3 vagas");
  });

  it("filter by status from the summary tiles, and a second click goes back to the active jobs", () => {
    render(<ListaVagas vagas={jobs} />);
    const tiles = screen.getByRole("group", { name: "Resumo por status" });
    const applied = within(tiles).getByRole("button", { name: /Candidatei/ });
    expect(applied.textContent).toBe("1Candidatei");
    fireEvent.click(applied);
    expect(applied.getAttribute("aria-pressed")).toBe("true");
    expect(titles()).toEqual(["Analista BI"]);
    fireEvent.click(applied);
    expect(applied.getAttribute("aria-pressed")).toBe("false");
    expect(count()).toBe("3 vagas");
  });
});

describe("ListaVagas cards", () => {
  it("show '?' for an unknown work mode, a short reason-less discard and at most three benefits", () => {
    render(
      <ListaVagas
        vagas={[
          job(201, { tipo: "", beneficios: "VR, odontológico, seguro de vida, gympass", plano_saude: "Sim" }),
          job(202, { status: "Não aderente", motivo: "" }),
        ]}
      />,
    );
    expect(screen.getByText("Itaú · ? · SP · 15/12/2026 · Gupy")).toBeTruthy();
    expect(screen.getByText(/Benefícios:/).parentElement!.textContent).toBe("Benefícios: Plano de saúde, VR / VA, Odontológico +2");
    fireEvent.change(screen.getByLabelText("Status"), { target: { value: "Não aderente" } });
    expect(screen.getByText(/O robô descartou\./)).toBeTruthy();
  });

  it("show 50 jobs at a time", () => {
    const many = Array.from({ length: 120 }, (_, i) => job(300 + i));
    render(<ListaVagas vagas={many} />);
    expect(screen.getAllByRole("listitem")).toHaveLength(50);
    fireEvent.click(screen.getByRole("button", { name: "Mostrar mais 50 de 70 restantes" }));
    expect(screen.getAllByRole("listitem")).toHaveLength(100);
    fireEvent.click(screen.getByRole("button", { name: "Mostrar mais 20 de 20 restantes" }));
    expect(screen.getAllByRole("listitem")).toHaveLength(120);
    expect(screen.queryByRole("button", { name: /Mostrar mais/ })).toBeNull();
  });

  it("change a job's status right on the card", () => {
    render(<ListaVagas vagas={jobs} />);
    fireEvent.change(screen.getByLabelText("Status de Backend Go"), { target: { value: "Entrevista" } });
    expect(mudarStatus).toHaveBeenCalledWith(102, "Entrevista");
    const tiles = screen.getByRole("group", { name: "Resumo por status" });
    expect(within(tiles).getByRole("button", { name: /Entrevista/ }).textContent).toBe("1Entrevista");
  });
});
