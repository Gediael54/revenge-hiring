import { act, fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { SEND_FAILED, useServerForm } from "@/components/useServerForm";

type State = { erro?: string; ok?: string };

function Form({ action }: { action: (prev: State, fd: FormData) => Promise<State> }) {
  const [state, onSubmit, pending] = useServerForm<State>(action, {});
  return (
    <form onSubmit={onSubmit}>
      <input name="url" aria-label="Link" />
      <button disabled={pending}>{pending ? "Enviando…" : "Enviar"}</button>
      <p>{state.erro ?? state.ok ?? "nada"}</p>
    </form>
  );
}

describe("useServerForm", () => {
  it("passes the last state and the form data, keeps the boxes on an error and clears them after a success", async () => {
    const action = vi.fn<(prev: State, fd: FormData) => Promise<State>>().mockResolvedValueOnce({ erro: "Falta o link." }).mockResolvedValueOnce({ ok: "Enviada." });
    render(<Form action={action} />);
    const link = screen.getByLabelText("Link") as HTMLInputElement;
    fireEvent.change(link, { target: { value: "https://x.com/1" } });

    await act(async () => fireEvent.submit(link.form!));
    expect(screen.getByText("Falta o link.")).toBeTruthy();
    expect(link.value).toBe("https://x.com/1");
    expect(action.mock.calls[0][0]).toEqual({});
    expect(action.mock.calls[0][1].get("url")).toBe("https://x.com/1");

    await act(async () => fireEvent.submit(link.form!));
    expect(screen.getByText("Enviada.")).toBeTruthy();
    expect(link.value).toBe("");
    expect(action.mock.calls[1][0]).toEqual({ erro: "Falta o link." });
  });

  it("ignores a second submit while the first is running", async () => {
    let finish!: (s: State) => void;
    const action = vi.fn(() => new Promise<State>((r) => (finish = r)));
    render(<Form action={action} />);
    const form = screen.getByRole("button").closest("form")!;
    await act(async () => fireEvent.submit(form));
    expect(screen.getByRole("button", { name: "Enviando…" }).hasAttribute("disabled")).toBe(true);
    await act(async () => fireEvent.submit(form));
    expect(action).toHaveBeenCalledTimes(1);
    await act(async () => finish({ ok: "Enviada." }));
    expect(screen.getByRole("button", { name: "Enviar" }).hasAttribute("disabled")).toBe(false);
  });

  it("shows a send failure when the action cannot be reached", async () => {
    render(<Form action={() => Promise.reject(new Error("Failed to fetch"))} />);
    await act(async () => fireEvent.submit(screen.getByRole("button").closest("form")!));
    expect(screen.getByText(SEND_FAILED)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Enviar" }).hasAttribute("disabled")).toBe(false);
  });
});
