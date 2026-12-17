import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeAll, describe, expect, it, vi } from "vitest";

vi.mock("next/link", () => ({
  default: ({ href, children, ...p }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...p}>
      {children}
    </a>
  ),
}));
vi.mock("next/image", () => ({
  // eslint-disable-next-line @next/next/no-img-element -- test double of next/image
  default: ({ src, alt }: { src: string; alt: string }) => <img src={src} alt={alt} />,
}));

import PostCard from "@/components/PostCard";
import PostMetrics, { SHOWN } from "@/components/PostMetrics";
import PostReview, { StatusChip } from "@/components/PostReview";
import PostText from "@/components/PostText";
import type { PostRuleRow } from "@/lib/posts/rules";
import type { Metric, Transition } from "@/lib/posts/types";

beforeAll(() => {
  // jsdom has no <dialog> methods (ConfirmButton)
  HTMLDialogElement.prototype.showModal = vi.fn();
  HTMLDialogElement.prototype.close = vi.fn();
});

const RULES: PostRuleRow[] = [{ id: "q", position: 1, kind: "ends_with_question", label: "Termina com uma pergunta" }];
const CHECKED = { format: "single" as const, tip_id: null, topic_label: "Airflow", rule_results: [{ id: "q", label: "Termina com uma pergunta", passed: true }] };
const TEXT = { title: "Título", subtitle: "Sub", body: "Corpo?" };

describe("PostText", () => {
  it("shows the text and the results; a post that is not a draft has no edit button", () => {
    render(<PostText post={CHECKED} text={TEXT} rules={RULES} editable={false} save={vi.fn()} />);
    expect(screen.getByText("Corpo?")).toBeTruthy();
    expect(screen.getByText("✓ Termina com uma pergunta")).toBeTruthy();
    expect(screen.queryByRole("button", { name: "Editar texto" })).toBeNull();
  });

  it("edits with a live check, saves and shows the server's results", async () => {
    const save = vi.fn(async () => ({
      ok: true as const,
      text: { title: "Novo", subtitle: "Sub", body: "Sem pergunta" },
      results: [{ id: "q", label: "Termina com uma pergunta", passed: false }],
      imageReset: true,
    }));
    render(<PostText post={CHECKED} text={TEXT} rules={RULES} editable save={save} />);
    fireEvent.click(screen.getByRole("button", { name: "Editar texto" }));
    const form = screen.getByRole("form", { name: "Editar texto" });
    fireEvent.change(within(form).getByLabelText("Título"), { target: { value: "Novo" } });
    fireEvent.change(within(form).getByLabelText("Subtítulo"), { target: { value: "Sub" } });
    fireEvent.change(within(form).getByLabelText("Texto da publicação"), { target: { value: "Sem pergunta" } });
    // the preview runs the rules while typing
    expect(within(form).getByText("✗ Termina com uma pergunta")).toBeTruthy();
    expect(within(form).getByText("12 de 3000 caracteres").className).toContain("suave");
    fireEvent.change(within(form).getByLabelText("Texto da publicação"), { target: { value: "x".repeat(3001) } });
    expect(within(form).getByText("3001 de 3000 caracteres").className).toContain("erro");
    fireEvent.change(within(form).getByLabelText("Texto da publicação"), { target: { value: "Sem pergunta" } });
    fireEvent.click(screen.getByRole("button", { name: "Salvar texto" }));
    await screen.findByText("Texto salvo. A imagem será refeita com o novo título.");
    expect(save).toHaveBeenCalledWith({ title: "Novo", subtitle: "Sub", body: "Sem pergunta" });
    expect(screen.getByText("Sem pergunta")).toBeTruthy();
    expect(screen.getByText("✗ Termina com uma pergunta")).toBeTruthy();
  });

  it("a save without a new image, a refusal, an exception and cancel", async () => {
    const save = vi
      .fn()
      .mockResolvedValueOnce({ ok: false, message: "Só um rascunho pode ser editado." })
      .mockRejectedValueOnce(new Error("rede"))
      .mockResolvedValueOnce({ ok: true, text: TEXT, results: CHECKED.rule_results, imageReset: false });
    render(<PostText post={CHECKED} text={TEXT} rules={RULES} editable save={save} />);
    fireEvent.click(screen.getByRole("button", { name: "Editar texto" }));
    fireEvent.click(screen.getByRole("button", { name: "Salvar texto" }));
    await screen.findByText("Só um rascunho pode ser editado.");
    fireEvent.click(screen.getByRole("button", { name: "Salvar texto" }));
    await screen.findByText("Error: rede");
    fireEvent.click(screen.getByRole("button", { name: "Cancelar" }));
    expect(screen.queryByRole("form")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Editar texto" }));
    expect(screen.queryByRole("alert")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Salvar texto" }));
    await screen.findByText("Texto salvo e conferido de novo.");
  });
});

const MOVES: Transition[] = [
  { from_status: "draft", to_status: "approved", position: 10, label: "Aprovar" },
  { from_status: "draft", to_status: "rejected", position: 20, label: "Descartar" },
];

describe("PostReview", () => {
  it("chips for each status", () => {
    const { container } = render(
      <>
        <StatusChip status="draft" />
        <StatusChip status="approved" />
        <StatusChip status="published" publishedOn="2026-12-17" />
        <StatusChip status="published" />
        <StatusChip status="rejected" />
      </>,
    );
    expect(container.textContent).toBe("RascunhoAprovadaPublicada em 17/12/2026PublicadaDescartada");
  });

  it("approves, discards after asking, and shows a refusal", async () => {
    const move = vi
      .fn()
      .mockResolvedValueOnce({ ok: true })
      .mockResolvedValueOnce({ ok: false, message: "Não dá." })
      .mockRejectedValueOnce(new Error("rede"));
    render(<PostReview status="draft" publishedOn={null} moves={MOVES} createdOn="2026-12-10" today="2026-12-17" move={move} />);
    expect(screen.getByRole("button", { name: "Aprovar" }).className).toContain("botao-primario");
    fireEvent.click(screen.getByRole("button", { name: "Aprovar" }));
    await waitFor(() => expect(move).toHaveBeenCalledWith("approved", null));
    const dialog = screen.getByRole("dialog", { hidden: true });
    fireEvent.click(within(dialog).getByRole("button", { name: "Descartar", hidden: true }));
    await screen.findByText("Não dá.");
    expect(move).toHaveBeenLastCalledWith("rejected", null);
    fireEvent.click(screen.getByRole("button", { name: "Aprovar" }));
    await screen.findByText("Error: rede");
  });

  it("marking as published asks the day in the flow; going back is secondary", async () => {
    const move = vi.fn(async () => ({ ok: true as const }));
    const moves: Transition[] = [
      { from_status: "approved", to_status: "published", position: 30, label: "Marcar como publicada" },
      { from_status: "approved", to_status: "draft", position: 40, label: "Voltar a editar" },
    ];
    render(<PostReview status="approved" publishedOn={null} moves={moves} createdOn="2026-12-10T00:00:00Z" today="2026-12-17" move={move} />);
    expect(screen.getByRole("button", { name: "Voltar a editar" }).className).not.toContain("botao-primario");
    fireEvent.click(screen.getByRole("button", { name: "Marcar como publicada" }));
    const form = screen.getByRole("form", { name: "Dia da publicação" });
    const day = within(form).getByLabelText("Publicada no LinkedIn em") as HTMLInputElement;
    expect([day.value, day.min, day.max]).toEqual(["2026-12-17", "2026-12-10", "2026-12-17"]);
    fireEvent.click(within(form).getByRole("button", { name: "Cancelar" }));
    expect(screen.queryByRole("form")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Marcar como publicada" }));
    fireEvent.change(screen.getByLabelText("Publicada no LinkedIn em"), { target: { value: "2026-12-15" } });
    fireEvent.click(screen.getByRole("button", { name: "Confirmar" }));
    await waitFor(() => expect(move).toHaveBeenCalledWith("published", "2026-12-15"));
    await waitFor(() => expect(screen.queryByRole("form")).toBeNull());
    fireEvent.click(screen.getByRole("button", { name: "Voltar a editar" }));
    await waitFor(() => expect(move).toHaveBeenLastCalledWith("draft", null));
  });
});

const metric = (id: number, day: string): Metric => ({ id, post_id: 7, measured_on: day, likes: id, comments: 1, views: 100 });

describe("PostMetrics", () => {
  it("a post not published yet: no form, a note", () => {
    render(<PostMetrics metrics={[]} publishedOn="2026-12-10" today="2026-12-17" canAdd={false} save={vi.fn()} remove={vi.fn()} />);
    expect(screen.queryByRole("form")).toBeNull();
    expect(screen.getByText(/depois que a publicação for marcada como publicada/)).toBeTruthy();
  });

  it("types in the numbers of a day and clears the form", async () => {
    const save = vi.fn().mockResolvedValueOnce({ ok: true }).mockResolvedValueOnce({ ok: false, message: "Dia fora." });
    render(<PostMetrics metrics={[]} publishedOn="2026-12-10" today="2026-12-17" canAdd save={save} remove={vi.fn()} />);
    expect(screen.getByText("Nenhum número ainda.")).toBeTruthy();
    const form = screen.getByRole("form", { name: "Informar números" });
    fireEvent.change(within(form).getByLabelText("Dia"), { target: { value: "2026-12-16" } });
    fireEvent.change(within(form).getByLabelText("Curtidas"), { target: { value: "12" } });
    fireEvent.change(within(form).getByLabelText("Comentários"), { target: { value: "3" } });
    fireEvent.change(within(form).getByLabelText("Visualizações"), { target: { value: "450" } });
    fireEvent.click(within(form).getByRole("button", { name: "Salvar números" }));
    await screen.findByText("Números salvos.");
    expect(save).toHaveBeenCalledWith({ measured_on: "2026-12-16", likes: "12", comments: "3", views: "450" });
    expect((within(form).getByLabelText("Curtidas") as HTMLInputElement).value).toBe("");
    for (const label of ["Curtidas", "Comentários", "Visualizações"]) fireEvent.change(within(form).getByLabelText(label), { target: { value: "1" } });
    fireEvent.click(within(form).getByRole("button", { name: "Salvar números" }));
    await screen.findByText("Dia fora.");
  });

  it("the history: newest first, six at first, 'Mostrar mais', and removing one after asking", async () => {
    const rows = Array.from({ length: SHOWN + 1 }, (_, i) => metric(i + 1, `2026-12-${String(17 - i).padStart(2, "0")}`));
    const remove = vi.fn().mockResolvedValueOnce({ ok: true }).mockRejectedValueOnce("falhou");
    render(<PostMetrics metrics={rows} publishedOn="2026-12-10" today="2026-12-17" canAdd={false} save={vi.fn()} remove={remove} />);
    expect(screen.getAllByRole("listitem")).toHaveLength(SHOWN);
    expect(screen.getAllByRole("listitem")[0].textContent).toContain("17/12/2026 · 1 curtida · 1 comentário · 100 visualizações");
    fireEvent.click(screen.getByRole("button", { name: "Mostrar mais" }));
    expect(screen.getAllByRole("listitem")).toHaveLength(SHOWN + 1);
    expect(screen.queryByRole("button", { name: "Mostrar mais" })).toBeNull();
    const first = screen.getAllByRole("listitem")[0];
    fireEvent.click(within(within(first).getByRole("dialog", { hidden: true })).getByRole("button", { name: "Apagar", hidden: true }));
    await screen.findByText("Medição apagada.");
    expect(remove).toHaveBeenCalledWith(1);
    fireEvent.click(within(within(first).getByRole("dialog", { hidden: true })).getByRole("button", { name: "Apagar", hidden: true }));
    await screen.findByText("falhou");
  });
});

describe("PostCard with status and numbers", () => {
  const POST = { id: 3, created_on: "2026-12-16", title: "T", body: "b", topic_label: "Airflow", image_path: null };

  it("a published post shows its chip and the latest numbers", () => {
    render(
      <PostCard
        post={{
          ...POST,
          status: "published",
          published_on: "2026-12-17",
          metrics: [
            { post_id: 3, measured_on: "2026-12-17", likes: 2, comments: 0, views: 10 },
            { post_id: 3, measured_on: "2026-12-18", likes: 5, comments: 1, views: 1200 },
          ],
        }}
      />,
    );
    expect(screen.getByText("Publicada em 17/12/2026")).toBeTruthy();
    expect(screen.getByText(/5 curtidas · 1 comentário · 1\.200 visualizações/)).toBeTruthy();
    expect(screen.getByText("em 18/12/2026")).toBeTruthy();
  });

  it("a draft has no status chip and no numbers", () => {
    const { container } = render(<PostCard post={{ ...POST, status: "draft", metrics: null }} />);
    expect(container.textContent).not.toContain("Rascunho");
    expect(container.textContent).not.toContain("curtida");
  });
});
