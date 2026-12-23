import { act, fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Vaga } from "@/lib/tipos";
import { answer, labeled, serveJobs } from "./support/apiJob";

const mudarStatus = vi.fn<(id: number, s: string) => Promise<{ ok: string }>>(async () => ({ ok: "ok" }));
vi.mock("@/app/acoes", () => ({ mudarStatus: (id: number, s: string) => mudarStatus(id, s) }));
vi.mock("next/link", () => ({
  default: ({ href, children, ...r }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...r}>
      {children}
    </a>
  ),
}));

import ListaVagas from "@/components/ListaVagas";

const base: Vaga = {
  id: 1, perfil_id: "p", coletada_em: "2026-12-15", url: "https://x", titulo: "Engenheiro de Dados", empresa: "Itaú",
  tipo: "Remoto", localizacao: "SP", senioridade: "Pleno", atividades: "", requisitos: "Airflow", beneficios: "",
  salario: "R$ 9 mil", plano_saude: "Sim", contrato: "CLT", frente: "Engenharia de Dados", track: "Engenharia de Dados", origem: "Gupy", tipo_fonte: "",
  idioma: "pt", aderente: true, motivo: "", sobre_mim: "", curriculo: null, curriculo_editado: null, curriculo_link: null,
  status: "Nova", notas: "",
};

function show(raw: Vaga[]) {
  const jobs = raw.map(labeled);
  mudarStatus.mockImplementation(async (id, status) => {
    jobs.find((v) => v.id === id)!.status = status as Vaga["status"];
    return { ok: "ok" };
  });
  serveJobs(jobs);
  render(<ListaVagas initial={answer(jobs, "")} />);
}
const settle = async (ms = 5) => {
  // twice: what one round sets (a saved status) only starts its request when the round ends
  for (const wait of [ms, 5]) await act(() => new Promise<void>((done) => setTimeout(done, wait)));
};
const click = async (el: Element) => {
  fireEvent.click(el);
  await settle();
};

describe("ListaVagas", () => {
  beforeEach(() => {
    mudarStatus.mockClear();
  });

  it("mostra etiquetas, filtra por texto e muda status", async () => {
    show([
      base,
      { ...base, id: 2, titulo: "Backend Go", empresa: "Nubank", salario: "Não informado", plano_saude: "Não", contrato: "Não informado" },
      { ...base, id: 3, titulo: "Vendas", status: "Não aderente", motivo: "fora da área" },
    ]);
    expect(screen.getByText("2 vagas")).toBeTruthy();
    expect(screen.getByText("R$ 9 mil")).toBeTruthy();
    expect(screen.getAllByText(/Plano de saúde/).length).toBeGreaterThan(0); // plano_saude "Sim" vira benefício

    fireEvent.change(screen.getByLabelText("Buscar"), { target: { value: "nubank" } });
    await settle(450);
    expect(screen.getByText("1 vaga")).toBeTruthy();
    expect(screen.queryByText("Engenheiro de Dados")).toBeNull();

    fireEvent.change(screen.getByLabelText("Status de Backend Go"), { target: { value: "Candidatei" } });
    expect(mudarStatus).toHaveBeenCalledWith(2, "Candidatei");
  });

  it("discarded jobs, the benefits list and the clear-all", async () => {
    show([base, { ...base, id: 3, titulo: "Vendas", track: "Outras áreas", status: "Não aderente", motivo: "fora da área" }]);
    await click(screen.getByRole("button", { name: /Não aderente$/ }));
    expect(screen.getByText("Descartada por:")).toBeTruthy();
    expect(screen.getByText("fora da área")).toBeTruthy(); // Claude decided: its reason, short, as the chip
    await click(screen.getByRole("button", { name: "Trazer de volta" }));
    expect(mudarStatus).toHaveBeenCalledWith(3, "Nova");
    // benefício marcado: a vaga precisa ter todos os marcados; o chip com ✕ desmarca
    await click(screen.getByRole("button", { name: /^Benefícios/ }));
    await click(screen.getByRole("checkbox", { name: /Odontológico/ }));
    expect(screen.getByText("0 vagas")).toBeTruthy();
    await click(screen.getByRole("button", { name: "Tirar Benefícios: Odontológico" }));
    await click(screen.getAllByRole("button", { name: "Limpar tudo" })[0]);
    expect(screen.getByText("2 vagas", { exact: true })).toBeTruthy(); // "Vendas" came back as Nova
  });
});
