import { fireEvent, render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Vaga } from "@/lib/tipos";

const mudarStatus = vi.fn(async () => ({ ok: "ok" }));
const push = vi.fn();
vi.mock("@/app/acoes", () => ({ mudarStatus: (...a: unknown[]) => mudarStatus(...(a as [])) }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push, replace: vi.fn() }),
  usePathname: () => "/",
  useSearchParams: () => new URLSearchParams(),
}));
vi.mock("next/link", () => ({
  default: ({ href, children, ...r }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...r}>
      {children}
    </a>
  ),
}));

import ListaVagas from "@/components/ListaVagas";
import SeletorPerfil from "@/components/SeletorPerfil";

const base: Vaga = {
  id: 1, perfil_id: "p", coletada_em: "2026-12-15", url: "https://x", titulo: "Engenheiro de Dados", empresa: "Itaú",
  tipo: "Remoto", localizacao: "SP", senioridade: "Pleno", atividades: "", requisitos: "Airflow", beneficios: "",
  salario: "R$ 9 mil", plano_saude: "Sim", contrato: "CLT", frente: "Engenharia de Dados", track: "Engenharia de Dados", origem: "Gupy", tipo_fonte: "",
  idioma: "pt", aderente: true, motivo: "", sobre_mim: "", curriculo: null, curriculo_editado: null, curriculo_link: null,
  status: "Nova", notas: "",
};

describe("ListaVagas", () => {
  beforeEach(() => mudarStatus.mockClear());

  it("mostra etiquetas, filtra por texto e muda status", async () => {
    render(
      <ListaVagas
        vagas={[
          base,
          { ...base, id: 2, titulo: "Backend Go", empresa: "Nubank", salario: "Não informado", plano_saude: "Não", contrato: "Não informado" },
          { ...base, id: 3, titulo: "Vendas", status: "Não aderente", motivo: "fora da área" },
        ]}
      />,
    );
    expect(screen.getByText("2 vagas")).toBeTruthy();
    expect(screen.getByText("R$ 9 mil")).toBeTruthy();
    expect(screen.getAllByText(/Plano de saúde/).length).toBeGreaterThan(0); // plano_saude "Sim" vira benefício

    fireEvent.change(screen.getByLabelText("Buscar"), { target: { value: "nubank" } });
    expect(screen.getByText("1 vaga")).toBeTruthy();
    expect(screen.queryByText("Engenheiro de Dados")).toBeNull();

    fireEvent.change(screen.getByLabelText("Status de Backend Go"), { target: { value: "Candidatei" } });
    expect(mudarStatus).toHaveBeenCalledWith(2, "Candidatei");
  });

  it("status, work mode, track and health plan filters", () => {
    render(
      <ListaVagas
        vagas={[base, { ...base, id: 3, titulo: "Vendas", track: "Outras áreas", status: "Não aderente", motivo: "fora da área" }]}
        tracks={["Engenharia de Dados", "Outras áreas"]}
      />,
    );
    const [status] = screen.getAllByRole("combobox"); // o primeiro seletor é o de status
    fireEvent.change(status, { target: { value: "Não aderente" } });
    expect(screen.getByText(/O robô descartou: fora da área/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Trazer de volta" }));
    expect(mudarStatus).toHaveBeenCalledWith(3, "Nova");
    fireEvent.change(status, { target: { value: "Todas" } });
    fireEvent.change(screen.getByLabelText("Modalidade"), { target: { value: "Remoto" } });
    fireEvent.change(screen.getByLabelText("Frente"), { target: { value: "Engenharia de Dados" } });
    // benefício marcado: a vaga precisa ter todos os marcados; a etiqueta com ✕ desmarca
    fireEvent.click(screen.getByRole("checkbox", { name: "Odontológico" }));
    expect(screen.getByText("0 vagas")).toBeTruthy();
    expect(screen.getByText("Benefícios escolhidos (1)")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Tirar Odontológico" }));
    expect(screen.getByText("1 vaga", { exact: true })).toBeTruthy(); // "Vendas" is in "Outras áreas", not data engineering
    fireEvent.click(screen.getByRole("button", { name: "Limpar filtros" }));
  });
});

describe("SeletorPerfil", () => {
  it("some com um perfil só e navega ao trocar", () => {
    const { container, rerender } = render(<SeletorPerfil perfis={[{ id: "a", nome: "A" }]} atual="a" />);
    expect(container.innerHTML).toBe("");
    rerender(<SeletorPerfil perfis={[{ id: "a", nome: "A" }, { id: "b", nome: "B" }]} atual="a" />);
    fireEvent.change(screen.getByRole("combobox"), { target: { value: "b" } });
    expect(push).toHaveBeenCalledWith("/?perfil=b");
  });
});
