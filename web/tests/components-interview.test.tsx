import { act, fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { InterviewReturn } from "@/app/acoes";
import type { MapItem, Question } from "@/lib/interview";

const answerInterview = vi.fn<(prev: InterviewReturn, fd: FormData) => Promise<InterviewReturn>>();
vi.mock("@/app/acoes", () => ({ answerInterview: (prev: InterviewReturn, fd: FormData) => answerInterview(prev, fd) }));

import Interview from "@/components/Interview";
import { SEND_FAILED } from "@/components/useServerForm";

beforeEach(() => answerInterview.mockReset());

const q = (key: string, text: string, extra: Partial<Question> = {}): Question => ({ kind: "roles", key, target: "", text, hint: "Ex.: algo", priority: 10, ...extra });
const QUESTIONS = [
  q("roles:", "Quais cargos você procura?"),
  q("job_technology:Kafka", "Você tem história com Kafka?", { kind: "job_technology", term: "Kafka", jobs: 3 }),
  q("job_technology:dbt", "Você tem história com dbt?", { kind: "job_technology", term: "dbt", jobs: 1 }),
];
const MAP: MapItem[] = [
  { kind: "roles", label: "Cargos", missing: 1, enabled: true },
  { kind: "city", label: "Cidade", missing: 0, enabled: true },
];
const view = (questions: Question[], map?: MapItem[]) => (
  <Interview perfilId="p1" scope="base" questions={questions} map={map} title="Entrevista" intro="Uma por vez." done="Nada a perguntar." />
);
function setup(questions = QUESTIONS, map?: MapItem[]) {
  render(view(questions, map));
  const region = screen.getByRole("region", { name: "Entrevista" });
  const box = () => within(region).getByRole("textbox", { name: "Sua resposta" }) as HTMLTextAreaElement;
  const hidden = (name: string) => region.querySelector<HTMLInputElement>(`input[name=${name}]`)!.value;
  return { region, box, hidden };
}
const submit = () => act(async () => fireEvent.submit(screen.getByRole("button", { name: /Responder|Salvando/ }).closest("form")!));

describe("Interview", () => {
  it("shows the first question with its hint, the map and how many are left", () => {
    const { region, box, hidden } = setup(QUESTIONS, MAP);
    expect(within(region).getByText("Quais cargos você procura?")).toBeTruthy();
    expect(box().getAttribute("placeholder")).toBe("Ex.: algo");
    expect(within(region).getByText("3 perguntas")).toBeTruthy();
    expect(within(region).getByRole("list", { name: "Mapa do perfil" }).textContent).toBe("Cargos: falta 1Cidade ✓");
    expect(hidden("perfil_id")).toBe("p1");
    expect(hidden("scope")).toBe("base");
    expect(JSON.parse(hidden("question")).key).toBe("roles:");
  });

  it("shows the next question the answer brings, and a page revalidated later wins", async () => {
    const after = [QUESTIONS[2]];
    answerInterview.mockResolvedValueOnce({ history: [], questions: after, map: [{ kind: "roles", label: "Cargos", missing: 0, enabled: true }] });
    const { rerender } = render(view(QUESTIONS, MAP));
    const region = screen.getByRole("region", { name: "Entrevista" });
    fireEvent.change(within(region).getByRole("textbox", { name: "Sua resposta" }), { target: { value: "Engenheiro de Dados" } });
    await submit();
    // no new page yet: the answer itself carries the next question and the map
    expect(within(region).getByText("Você tem história com dbt?")).toBeTruthy();
    expect(within(region).getByRole("list", { name: "Mapa do perfil" }).textContent).toBe("Cargos ✓");
    // the revalidated page arrives afterwards: it is the newest, so it is shown
    const later = [QUESTIONS[1]];
    rerender(view(later, MAP));
    expect(within(region).getByText("Você tem história com Kafka?")).toBeTruthy();
    expect(within(region).getByRole("list", { name: "Mapa do perfil" }).textContent).toBe("Cargos: falta 1Cidade ✓");
  });

  it("keeps the page's map when the answer brings questions without one (a job page)", async () => {
    answerInterview.mockResolvedValueOnce({ history: [], questions: [QUESTIONS[2]] });
    const { region, box } = setup(QUESTIONS, MAP);
    fireEvent.change(box(), { target: { value: "x" } });
    await submit();
    expect(within(region).getByText("Você tem história com dbt?")).toBeTruthy();
    expect(within(region).getByRole("list", { name: "Mapa do perfil" }).textContent).toBe("Cargos: falta 1Cidade ✓");
  });

  it("skips to the next question for this visit, and says when nothing is left", () => {
    const { region } = setup();
    fireEvent.click(within(region).getByRole("button", { name: "Pular" }));
    expect(within(region).getByText("Você tem história com Kafka?")).toBeTruthy();
    expect(within(region).getByText("Pedida em 3 vagas coletadas.")).toBeTruthy();
    fireEvent.click(within(region).getByRole("button", { name: "Pular" }));
    expect(within(region).getByText("Pedida em 1 vaga coletada.")).toBeTruthy();
    expect(within(region).getByText("1 pergunta")).toBeTruthy();
    fireEvent.click(within(region).getByRole("button", { name: "Pular" }));
    expect(within(region).getByText("Nada a perguntar.")).toBeTruthy();
    expect(within(region).queryByRole("textbox")).toBeNull();
    expect(screen.queryByRole("list", { name: "Mapa do perfil" })).toBeNull();
  });

  it("sends the answer and shows it with what it added", async () => {
    let finish!: (r: InterviewReturn) => void;
    answerInterview.mockImplementationOnce(() => new Promise((r) => (finish = r)));
    const { region, box } = setup();
    fireEvent.change(box(), { target: { value: "Engenheiro de Dados" } });
    await submit();
    expect(screen.getByRole("button", { name: "Salvando…" }).hasAttribute("disabled")).toBe(true);
    expect(answerInterview.mock.lastCall![0]).toEqual({ history: [] });
    const fd = answerInterview.mock.lastCall![1];
    expect(fd.get("texto")).toBe("Engenheiro de Dados");
    expect(JSON.parse(String(fd.get("question"))).text).toBe("Quais cargos você procura?");

    await act(async () => finish({ history: [{ question: "Quais cargos você procura?", answer: "Engenheiro de Dados", summary: "Cargos: Engenheiro de Dados" }] }));
    const history = within(region).getByRole("list", { name: "Respostas desta visita" });
    expect(history.textContent).toBe("Quais cargos você procura?Engenheiro de DadosCargos: Engenheiro de Dados");
  });

  it("shows the error and puts the answer back in the box", async () => {
    answerInterview.mockResolvedValueOnce({ history: [], erro: "Perfil não encontrado.", texto: "minha resposta" });
    const { box } = setup();
    fireEvent.change(box(), { target: { value: "minha resposta" } });
    await submit();
    expect((await screen.findByRole("alert")).textContent).toContain("Perfil não encontrado.");
    expect(box().value).toBe("minha resposta");
  });

  it("keeps the exchanges already shown and the typed answer when the call fails", async () => {
    answerInterview.mockResolvedValueOnce({ history: [{ question: "Quais cargos você procura?", answer: "Engenheiro de Dados", summary: "Cargos: Engenheiro de Dados" }] });
    const { region, box } = setup();
    fireEvent.change(box(), { target: { value: "Engenheiro de Dados" } });
    await submit();
    answerInterview.mockRejectedValueOnce(new Error("offline"));
    fireEvent.change(box(), { target: { value: "uso Kafka" } });
    await submit();
    expect((await screen.findByRole("alert")).textContent).toContain(SEND_FAILED);
    expect(within(region).getByRole("list", { name: "Respostas desta visita" }).textContent).toContain("Engenheiro de Dados");
    expect(box().value).toBe("uso Kafka");
  });

});
