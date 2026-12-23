import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Vaga } from "@/lib/tipos";

const mudarStatus = vi.fn<(id: number, s: string) => Promise<{ erro?: string }>>(async () => ({}));
vi.mock("@/app/acoes", () => ({ mudarStatus: (id: number, s: string) => mudarStatus(id, s) }));
vi.mock("next/link", () => ({
  default: ({ href, children, ...r }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...r}>
      {children}
    </a>
  ),
}));

import ListaVagas from "@/components/ListaVagas";
import { answer, labeled, serveJobs } from "./support/apiJob";

// the labels come computed from the API (GET /jobs), as they are in production
const job = (id: number, v: Partial<Vaga> = {}): Vaga => labeled({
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

/** The screen over these jobs, with the API's stand-in behind it. */
function show(vagas: Vaga[], props: Partial<React.ComponentProps<typeof ListaVagas>> = {}) {
  const fetchJobs = serveJobs(vagas);
  const { buscaInicial = "" } = props;
  const view = render(<ListaVagas initial={answer(vagas, buscaInicial && `q=${buscaInicial}`)} {...props} />);
  return { ...view, fetchJobs };
}
/** Lets the list ask the API and show the answer. */
const settle = async (ms = 5) => {
  // twice: what one round sets (a saved status) only starts its request when the round ends
  for (const wait of [ms, 5]) await act(() => new Promise<void>((done) => setTimeout(done, wait)));
};
const click = async (el: Element) => {
  fireEvent.click(el);
  await settle();
};
const pick = async (el: Element, value: string) => {
  fireEvent.change(el, { target: { value } });
  await settle();
};

const count = () => screen.getByText(/^\d+ vagas?$/).textContent;
const titles = () => screen.getAllByRole("link", { name: /^(Engenheiro|Backend|Analista|Vaga)/ }).map((a) => a.textContent);

beforeEach(() => {
  vi.clearAllMocks();
  localStorage.clear();
  window.history.replaceState(null, "", "/");
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

describe("ListaVagas search", () => {
  it("asks the API and changes the address 400 ms after the last key", async () => {
    vi.useFakeTimers();
    window.history.replaceState(null, "", "/?perfil=p1");
    const { fetchJobs } = show(jobs);
    const wait = (ms: number) => act(() => vi.advanceTimersByTimeAsync(ms));
    await wait(400);
    expect(fetchJobs).not.toHaveBeenCalled(); // the page came with this list
    expect(window.location.search).toBe("?perfil=p1");

    fireEvent.change(screen.getByLabelText("Buscar"), { target: { value: "kaf" } });
    await wait(300);
    fireEvent.change(screen.getByLabelText("Buscar"), { target: { value: "kafka" } });
    await wait(399);
    expect(fetchJobs).not.toHaveBeenCalled();
    expect(screen.getByRole("list").getAttribute("aria-busy")).toBe("true");
    await wait(1);
    expect(fetchJobs.mock.calls.map((c) => c[0])).toEqual(["/api/jobs?q=kafka"]);
    expect(window.location.search).toBe("?perfil=p1&q=kafka");
    expect(titles()).toEqual(["Backend Go"]);
    expect(screen.getByRole("list").getAttribute("aria-busy")).toBe("false");

    fireEvent.change(screen.getByLabelText("Buscar"), { target: { value: "" } });
    await wait(400);
    expect(window.location.search).toBe("?perfil=p1");
    expect(count()).toBe("3 vagas");
  });

  it("starts with the search it was opened with", async () => {
    window.history.replaceState(null, "", "/?q=kafka");
    const { fetchJobs } = show(jobs, { buscaInicial: "kafka" });
    await settle();
    expect(fetchJobs).not.toHaveBeenCalled();
    expect((screen.getByLabelText("Buscar") as HTMLInputElement).value).toBe("kafka");
    expect(screen.getByRole("button", { name: /Todos os filtros/ }).textContent).toBe("Todos os filtros · 1");
    expect(screen.getByRole("button", { name: "Tirar Busca: kafka" })).toBeTruthy();
  });

  it("keeps only the answer to the last choice", async () => {
    const { fetchJobs } = show(jobs);
    const late: ((r: Response) => void)[] = [];
    fetchJobs.mockImplementation(() => new Promise((done) => late.push(done)));
    await click(within(screen.getByRole("group", { name: "Resumo por status" })).getByRole("button", { name: /Candidatei/ }));
    await click(screen.getByRole("button", { name: "Tirar Status: Candidatei" })); // back to the list on screen
    expect((fetchJobs.mock.calls[0][1] as RequestInit).signal!.aborted).toBe(true);
    late[0](Response.json(answer(jobs, "status=Candidatei")));
    await settle();
    expect(count()).toBe("3 vagas");
  });

  it("says what went wrong, keeps the list and tries again", async () => {
    const { fetchJobs } = show(jobs);
    fetchJobs.mockResolvedValueOnce(Response.json({ error: "Entre de novo para continuar." }, { status: 401 }));
    await click(within(screen.getByRole("group", { name: "Resumo por status" })).getByRole("button", { name: /Candidatei/ }));
    expect(screen.getByRole("alert").textContent).toContain("Entre de novo para continuar.");
    expect(count()).toBe("3 vagas");
    fetchJobs.mockRejectedValueOnce(new TypeError("network"));
    await click(screen.getByRole("button", { name: "Tentar de novo" }));
    expect(screen.getByRole("alert").textContent).toContain("Não deu para falar com o servidor.");
    await click(screen.getByRole("button", { name: "Tentar de novo" }));
    expect(screen.queryByRole("alert")).toBeNull();
    expect(titles()).toEqual(["Analista BI"]);
  });

  it("a request cancelled by a newer choice is not an error", async () => {
    const { fetchJobs } = show(jobs);
    fetchJobs.mockImplementationOnce((_url, init) => new Promise((_, fail) => init!.signal!.addEventListener("abort", () => fail(new Error("aborted")))));
    const tiles = within(screen.getByRole("group", { name: "Resumo por status" }));
    await click(tiles.getByRole("button", { name: /Entrevista/ }));
    await click(tiles.getByRole("button", { name: /Candidatei/ }));
    expect(screen.queryByRole("alert")).toBeNull();
    expect(titles()).toEqual(["Analista BI"]);
  });
});

const pill = (name: string) => screen.getByRole("button", { name: new RegExp(`^${name}`) });
const list = (name: string) => screen.getByRole("dialog", { name });
const openList = async (name: string) => {
  await click(pill(name));
  return list(name);
};
const chips = () => screen.queryAllByRole("button", { name: /^Tirar / }).map((b) => b.textContent);

describe("ListaVagas preferences kept in the browser", () => {
  it("restores the order, the benefits and the hidden companies", async () => {
    localStorage.setItem("ordem-vagas", "company");
    localStorage.setItem("beneficios-quero", JSON.stringify(["odonto"]));
    localStorage.setItem("empresas-filtro", JSON.stringify({ lista: ["Nubank"], modo: "sem" }));
    show([...jobs, job(104, { empresa: "Ambev", beneficios: "odontológico" })]);
    expect((within(await openList("Ordenar")).getByRole("radio", { name: "Empresa (A–Z)" }) as HTMLInputElement).checked).toBe(true);
    expect(chips()).toEqual(["Benefícios: Odontológico ✕", "Empresa: sem Nubank ✕"]);
    expect(pill("Benefícios").textContent).toBe("Benefícios · 1");
    expect(titles()).toEqual(["Vaga 104"]);
  });

  it("reads any other company mode as 'only these', and ignores an unknown order or empty lists", async () => {
    localStorage.setItem("ordem-vagas", "aleatoria");
    localStorage.setItem("beneficios-quero", "[]");
    localStorage.setItem("empresas-filtro", JSON.stringify({ lista: ["Nubank", "Itaú"], modo: "outro" }));
    show(jobs);
    expect((within(await openList("Ordenar")).getByRole("radio", { name: "Mais recentes" }) as HTMLInputElement).checked).toBe(true);
    expect(chips()).toEqual(["Empresa: Nubank ✕", "Empresa: Itaú ✕"]);
  });

  it("keeps a saved company that no job has any more, by its name", async () => {
    localStorage.setItem("empresas-filtro", JSON.stringify({ lista: ["Ambev"], modo: "so" }));
    show(jobs);
    expect(chips()).toEqual(["Empresa: Ambev ✕"]);
  });

  it("ignores a company filter without a list", async () => {
    localStorage.setItem("empresas-filtro", JSON.stringify({ lista: [], modo: "sem" }));
    const { unmount } = show(jobs);
    expect(chips()).toEqual([]);
    unmount();
    localStorage.setItem("empresas-filtro", JSON.stringify({ modo: "sem" }));
    show(jobs);
    expect(chips()).toEqual([]);
  });

  it("saves the chosen order, and Limpar goes back to the most recent", async () => {
    show(jobs);
    await click(within(await openList("Ordenar")).getByRole("radio", { name: "Cargo (A–Z)" }));
    expect(localStorage.getItem("ordem-vagas")).toBe("title");
    expect(titles()).toEqual(["Analista BI", "Backend Go", "Engenheiro de Dados"]);
    await click(within(list("Ordenar")).getByRole("button", { name: "Limpar" }));
    expect(localStorage.getItem("ordem-vagas")).toBe("recent");
    await click(within(list("Ordenar")).getByRole("button", { name: "Ver 3 vagas" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    await click(pill("Ordenar"));
    await click(within(list("Ordenar")).getByRole("button", { name: "Fechar Ordenar por" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    await click(pill("Ordenar"));
    fireEvent.mouseDown(document.body);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("keeps working when the browser blocks storage", async () => {
    vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
      throw new Error("blocked");
    });
    show(jobs);
    await click(within(await openList("Ordenar")).getByRole("radio", { name: "Cargo (A–Z)" }));
    expect(titles()).toEqual(["Analista BI", "Backend Go", "Engenheiro de Dados"]);
    await click(within(await openList("Benefícios")).getByRole("checkbox", { name: /Odontológico/ }));
    expect(count()).toBe("0 vagas");
  });
});

describe("ListaVagas filter pills", () => {
  it("pick companies to show or to hide, with the count of each and the chips under the bar", async () => {
    show(jobs);
    const companies = await openList("Empresa");
    expect(within(companies).getAllByRole("checkbox").map((c) => c.closest("label")!.textContent)).toEqual(["Nubank2", "Itaú1"]);
    await click(within(companies).getByRole("checkbox", { name: /Itaú/ }));
    expect(pill("Empresa").textContent).toBe("Empresa · 1");
    expect(within(companies).getByText("1 marcada")).toBeTruthy();
    expect(titles()).toEqual(["Engenheiro de Dados"]);
    // the marked come first; counts are taken with the other filters on, this one left out
    await click(within(companies).getByRole("checkbox", { name: /Nubank/ }));
    expect(within(companies).getAllByRole("checkbox").map((c) => c.closest("label")!.textContent)).toEqual(["Nubank2", "Itaú1"]);
    expect(within(companies).getByText("2 marcadas")).toBeTruthy();
    expect(localStorage.getItem("empresas-filtro")).toBe(JSON.stringify({ lista: ["Itaú", "Nubank"], modo: "so" }));
    expect(screen.getByText("3 vagas com:")).toBeTruthy();

    await click(within(companies).getByRole("radio", { name: "Esconder as marcadas" }));
    expect(count()).toBe("0 vagas");
    expect(screen.getByRole("heading", { name: "Nenhuma vaga com todos esses filtros" })).toBeTruthy();
    await click(screen.getByRole("button", { name: "Tirar Empresa: sem Nubank" }));
    expect(titles()).toEqual(["Analista BI", "Backend Go"]);
    await click(within(companies).getByRole("radio", { name: "Só as marcadas" }));
    expect(titles()).toEqual(["Engenheiro de Dados"]);
    await click(within(companies).getByRole("button", { name: "Limpar" }));
    expect(count()).toBe("3 vagas");
  });

  it("one list open at a time; it closes on a click outside, Esc, ✕ and 'Ver N vagas'", async () => {
    show(jobs);
    await openList("Senioridade");
    await click(pill("Plataforma"));
    expect(screen.getAllByRole("dialog").map((d) => d.getAttribute("aria-label"))).toEqual(["Plataforma"]);
    fireEvent.mouseDown(list("Plataforma"));
    expect(list("Plataforma")).toBeTruthy();
    fireEvent.mouseDown(document.body);
    expect(screen.queryByRole("dialog")).toBeNull();
    await openList("Plataforma");
    fireEvent.keyDown(document, { key: "Enter" });
    expect(list("Plataforma")).toBeTruthy();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(document.activeElement).toBe(pill("Plataforma"));
    await click(within(await openList("Plataforma")).getByRole("button", { name: "Fechar Plataforma" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    await click(within(await openList("Plataforma")).getByRole("button", { name: "Ver 3 vagas" }));
    expect(screen.queryByRole("dialog")).toBeNull();
    await click(pill("Plataforma"));
    await click(pill("Plataforma")); // the pill toggles
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("filter by platform, seniority, work mode, contract, salary and track", async () => {
    show([...jobs, job(104, { titulo: "Vaga Híbrida", tipo: "Híbrido (3x)", contrato: "PJ", salario: "R$ 18.000", track: "Backend" })]);
    const platform = await openList("Plataforma");
    expect(within(platform).getAllByRole("checkbox").map((c) => c.closest("label")!.textContent)).toEqual(["Gupy3", "LinkedIn1"]);
    await click(within(platform).getByRole("checkbox", { name: /LinkedIn/ }));
    expect(titles()).toEqual(["Engenheiro de Dados"]);
    await click(within(platform).getByRole("checkbox", { name: /LinkedIn/ }));

    const level = await openList("Senioridade");
    // fixed options; one with no job is dimmed
    expect(within(level).getByRole("checkbox", { name: /Estágio/ }).closest("label")!.className).toContain("opcao-vazia");
    await click(within(level).getByRole("checkbox", { name: /Sênior/ }));
    expect(titles()).toEqual(["Engenheiro de Dados"]);
    await click(within(level).getByRole("button", { name: "Limpar" }));

    const mode = await openList("Modalidade");
    expect(within(mode).getAllByRole("checkbox").map((c) => c.closest("label")!.textContent)).toEqual(["Remoto3", "Híbrido1", "Presencial0", "Não informado0"]);
    await click(within(mode).getByRole("checkbox", { name: /Híbrido/ }));
    expect(titles()).toEqual(["Vaga Híbrida"]);
    await click(within(mode).getByRole("button", { name: "Limpar" }));

    await click(within(await openList("Contrato")).getByRole("checkbox", { name: /^PJ/ }));
    expect(titles()).toEqual(["Vaga Híbrida"]);
    await click(within(list("Contrato")).getByRole("button", { name: "Limpar" }));

    await click(within(await openList("Salário")).getByRole("checkbox", { name: /15 a 20 mil/ }));
    expect(titles()).toEqual(["Vaga Híbrida"]);
    await click(within(list("Salário")).getByRole("button", { name: "Limpar" }));

    // only the tracks some job has (the API gives every job one: the fallback track at least)
    const track = await openList("Frente");
    expect(within(track).getAllByRole("checkbox").map((c) => c.closest("label")!.textContent)).toEqual(["Backend1", "Outras áreas3"]);
    await click(within(track).getByRole("checkbox", { name: /Backend/ }));
    expect(chips()).toEqual(["Frente: Backend ✕"]);
  });

  it("filter by the stack read from the requirements, searched by name, with 6 shown and 'Mostrar mais'", async () => {
    const techs = ["Python", "Airflow", "Kafka", "Spark", "Docker", "Terraform", "Rust", "Elixir"];
    show([...jobs, job(105, { titulo: "Vaga Plataforma", requisitos: techs.join(", ") })]);
    const stack = await openList("Stack");
    expect(within(stack).getByText(/A vaga precisa pedir todas as marcadas/)).toBeTruthy();
    expect(within(stack).getAllByRole("checkbox")).toHaveLength(6);
    await click(within(stack).getByRole("button", { name: /^Mostrar mais \d+$/ }));
    expect(within(stack).getAllByRole("checkbox").length).toBeGreaterThan(6);
    await click(within(stack).getByRole("button", { name: "Mostrar menos" }));
    expect(within(stack).getAllByRole("checkbox")).toHaveLength(6);

    fireEvent.change(within(stack).getByLabelText("Procurar em Stack"), { target: { value: "air" } });
    const options = within(stack).getAllByRole("checkbox");
    expect(options.map((c) => c.closest("label")!.textContent)).toEqual(["Airflow2"]);
    await click(options[0]);
    expect(titles()).toEqual(["Vaga Plataforma", "Engenheiro de Dados"]);
    fireEvent.change(within(stack).getByLabelText("Procurar em Stack"), { target: { value: "zzz" } });
    // the marked stay listed whatever the search
    expect(within(stack).getAllByRole("checkbox")).toHaveLength(1);
    fireEvent.change(within(stack).getByLabelText("Procurar em Stack"), { target: { value: "" } });
    await click(within(stack).getByRole("checkbox", { name: /^Go/ }));
    expect(count()).toBe("0 vagas");
    await click(screen.getByRole("button", { name: "Tirar Stack: Airflow" }));
    expect(titles()).toEqual(["Backend Go"]);
    await click(screen.getAllByRole("button", { name: "Limpar tudo" })[0]);
    expect(count()).toBe("4 vagas");
    fireEvent.change(within(stack).getByLabelText("Procurar em Stack"), { target: { value: "cobol" } });
    expect(within(stack).getByText("Nenhuma opção com “cobol”.")).toBeTruthy();
  });

  it("filter by the date it was published, one choice", async () => {
    const today = new Date().toISOString();
    show([job(1, { titulo: "Vaga antiga", coletada_em: "2020-01-01" }), job(2, { titulo: "Vaga de hoje", coletada_em: today })]);
    const when = await openList("Publicada");
    expect(within(when).getAllByRole("radio").map((c) => c.closest("label")!.textContent)).toEqual([
      "Qualquer data2",
      "Últimas 24 horas1",
      "Últimos 3 dias1",
      "Última semana1",
      "Último mês1",
    ]);
    expect(within(when).queryByText(/marcada/)).toBeNull();
    await click(within(when).getByRole("radio", { name: /Últimas 24 horas/ }));
    expect(titles()).toEqual(["Vaga de hoje"]);
    expect(pill("Publicada").textContent).toBe("Publicada · 1");
    await click(screen.getByRole("button", { name: "Tirar Publicada: Últimas 24 horas" }));
    expect(count()).toBe("2 vagas");
  });

  it("'Todos os filtros' opens every list as cards in the page, not over it", async () => {
    show(jobs);
    const all = screen.getByRole("button", { name: /^Todos os filtros/ });
    await click(all);
    expect(all.getAttribute("aria-expanded")).toBe("true");
    const panel = screen.getByRole("region", { name: "Todos os filtros" });
    expect(within(panel).getAllByRole("heading", { level: 3 }).map((h) => h.textContent)).toEqual([
      "Frente", "Stack", "Senioridade", "Modalidade", "Salário", "Contrato", "Benefícios", "Empresa", "Plataforma", "Publicada",
    ]);
    expect(screen.queryByRole("dialog")).toBeNull();
    await click(within(panel).getByRole("checkbox", { name: /Nubank/ }));
    expect(all.textContent).toBe("Todos os filtros · 1");
    await click(within(panel).getAllByRole("button", { name: "Ver 2 vagas" })[0]);
    expect(screen.queryByRole("region", { name: "Todos os filtros" })).toBeNull();
    await click(all);
    await click(screen.getByRole("button", { name: "Fechar todos os filtros" }));
    expect(screen.queryByRole("region", { name: "Todos os filtros" })).toBeNull();
    await click(all);
    const again = screen.getByRole("region", { name: "Todos os filtros" });
    await click(within(again).getByRole("button", { name: "Limpar tudo" }));
    expect(all.textContent).toBe("Todos os filtros · 0");
    await click(within(again).getAllByRole("button", { name: "Ver 3 vagas" }).at(-1)!);
    expect(screen.queryByRole("region", { name: "Todos os filtros" })).toBeNull();
    await click(all);
    await click(all);
    expect(screen.queryByRole("region", { name: "Todos os filtros" })).toBeNull();
  });

  it("filter by status from the summary tiles, and a second click goes back to the active jobs", async () => {
    show(jobs);
    const tiles = screen.getByRole("group", { name: "Resumo por status" });
    const applied = within(tiles).getByRole("button", { name: /Candidatei/ });
    expect(applied.textContent).toBe("1Candidatei");
    await click(applied);
    expect(applied.getAttribute("aria-pressed")).toBe("true");
    expect(titles()).toEqual(["Analista BI"]);
    expect(chips()).toEqual(["Status: Candidatei ✕"]);
    await click(applied);
    expect(applied.getAttribute("aria-pressed")).toBe("false");
    expect(count()).toBe("3 vagas");
    await click(applied);
    await click(screen.getByRole("button", { name: "Tirar Status: Candidatei" }));
    expect(count()).toBe("3 vagas");
  });

  it("the empty state offers to clear everything; the search chip clears the search", async () => {
    show(jobs, { buscaInicial: "cobol" });
    expect(count()).toBe("0 vagas");
    await click(screen.getByRole("button", { name: "Tirar Busca: cobol" }));
    expect(count()).toBe("3 vagas");
    await pick(screen.getByLabelText("Buscar"), "cobol");
    await settle(450); // the pause after typing
    await click(screen.getAllByRole("button", { name: "Limpar tudo" })[1]);
    expect(count()).toBe("3 vagas");
    show([]);
    expect(screen.getAllByRole("heading", { name: "Nenhuma vaga com todos esses filtros" })).toHaveLength(1);
  });
});

describe("ListaVagas cards", () => {
  it("show the work mode as one of the fixed options, the match chips and at most three benefits", async () => {
    show([
          job(201, { tipo: "", beneficios: "VR, odontológico, seguro de vida, gympass", plano_saude: "Sim" }),
          job(202, { tipo: "100% Remoto (CLT)", match_rule: "related_track" }),
          job(203, { status: "Não aderente", match_rule: "work_mode", motivo: "Híbrido em outra cidade" }),
          job(204, { status: "Não aderente", motivo: "" }),
        ], { contexto: "Última busca: hoje", acao: <a href="/adicionar">+ Adicionar vaga</a> });
    expect(screen.getByRole("heading", { level: 1, name: "Vagas" })).toBeTruthy();
    expect(screen.getByText("Última busca: hoje")).toBeTruthy();
    expect(screen.getByText("Itaú · Não informado · SP · 15/12/2026 · Gupy")).toBeTruthy();
    expect(screen.getByText("Itaú · Remoto · SP · 15/12/2026 · Gupy")).toBeTruthy();
    expect(screen.getByText("função próxima")).toBeTruthy();
    expect(screen.getByText(/Benefícios:/).parentElement!.textContent).toBe("Benefícios: Plano de saúde, VR / VA, Odontológico +2");
    await click(within(screen.getByRole("group", { name: "Resumo por status" })).getByRole("button", { name: /Não aderente/ }));
    expect(screen.getAllByText("Descartada por:")).toHaveLength(1);
    expect(screen.getByText("modalidade").getAttribute("title")).toBe("Híbrido em outra cidade");
    expect(within(screen.getAllByRole("listitem")[0]).getByText("Descartada", { selector: "span" })).toBeTruthy();
    await click(screen.getAllByRole("button", { name: "Trazer de volta" })[0]);
    expect(mudarStatus).toHaveBeenCalledWith(204, "Nova");
  });

  it("show 50 jobs at a time", async () => {
    const many = Array.from({ length: 120 }, (_, i) => job(300 + i));
    show(many);
    expect(screen.getAllByRole("listitem")).toHaveLength(50);
    await click(screen.getByRole("button", { name: "Mostrar mais 50 de 70 restantes" }));
    expect(screen.getAllByRole("listitem")).toHaveLength(100);
    await click(screen.getByRole("button", { name: "Mostrar mais 20 de 20 restantes" }));
    expect(screen.getAllByRole("listitem")).toHaveLength(120);
    expect(screen.queryByRole("button", { name: /Mostrar mais/ })).toBeNull();
  });

  it("change a job's status right on the card, then ask for the list again", async () => {
    const mine = jobs.map((v) => ({ ...v }));
    mudarStatus.mockImplementationOnce(async (id, status) => {
      mine.find((v) => v.id === id)!.status = status as Vaga["status"];
      return {};
    });
    show(mine);
    const status = screen.getByLabelText("Status de Backend Go") as HTMLSelectElement;
    fireEvent.change(status, { target: { value: "Arquivada" } });
    expect(mudarStatus).toHaveBeenCalledWith(102, "Arquivada");
    expect(status.value).toBe("Arquivada"); // at once
    await settle();
    expect(titles()).toEqual(["Analista BI", "Engenheiro de Dados"]); // no longer an active one
    const tiles = screen.getByRole("group", { name: "Resumo por status" });
    expect(within(tiles).getByRole("button", { name: /Arquivada/ }).textContent).toBe("1Arquivada");
  });

  it("a status that was not saved goes back, with the reason", async () => {
    show(jobs);
    mudarStatus.mockResolvedValueOnce({ erro: "Status inválido." });
    await pick(screen.getByLabelText("Status de Backend Go"), "Entrevista");
    expect(screen.getByRole("alert").textContent).toContain("Status inválido.");
    expect((screen.getByLabelText("Status de Backend Go") as HTMLSelectElement).value).toBe("Nova");
    mudarStatus.mockRejectedValueOnce(new TypeError("network"));
    await pick(screen.getByLabelText("Status de Backend Go"), "Entrevista");
    expect(screen.getByRole("alert").textContent).toContain("Não deu para falar com o servidor.");
    await pick(screen.getByLabelText("Status de Backend Go"), "Entrevista");
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

describe("ListaVagas keys (issue #13)", () => {
  it("renders the page's header action and lists without React key warnings", async () => {
    const errors = vi.spyOn(console, "error").mockImplementation(() => {});
    // a fragment in the header action (app/page.tsx passes a single link since each account has one profile)
    show(jobs, { contexto: "Última busca: 17/12/2026 · 3 novas", acao: 
          <>
            <a href="/adicionar">+ Adicionar vaga</a>
            <a href="/sites">Sites de carreira</a>
          </>
         });
    await click(screen.getByRole("button", { name: /^Todos os filtros/ }));
    const keyWarnings = errors.mock.calls.filter((c) => c.some((x) => /unique "key" prop/.test(String(x))));
    expect(keyWarnings).toEqual([]);
  });
});
