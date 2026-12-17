import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { Suspense, startTransition, use, useState } from "react";
import { describe, expect, it, vi } from "vitest";
import type { Retorno } from "@/app/acoes";

// Issue #37: Next.js dispatches a router update in a transition for every server action. With the React build it
// vendors, that transition sometimes suspends and never commits, although the action answered. Here the fake action
// does the same (a transition suspended on a promise that never settles) before it returns: the form must still show
// the result and leave the "sending" state.
// like Next's useActionQueue: the router state is a value, or a promise of the next one that is unwrapped with use()
let setRouterState: (s: Promise<string>) => void = () => {};
function Router() {
  const [state, setState] = useState<string | Promise<string>>("ready");
  setRouterState = setState;
  return <span>{typeof state === "string" ? state : use(state)}</span>;
}
const strandRouter = () => startTransition(() => setRouterState(new Promise<string>(() => {})));

const adicionarPedido = vi.fn(async (): Promise<Retorno> => {
  strandRouter();
  await Promise.resolve();
  return { ok: "Vaga enviada." };
});
vi.mock("@/app/acoes", () => ({ adicionarPedido: () => adicionarPedido() }));

import FormPedido from "@/components/FormPedido";

describe("a form whose server action leaves the router transition stranded (issue #37)", () => {
  it("still shows the result and leaves the sending state", async () => {
    render(
      <>
        <Suspense fallback={null}>
          <Router />
        </Suspense>
        <FormPedido perfilId="p1" />
      </>,
    );
    await screen.findByText("ready");
    await act(async () => fireEvent.submit(screen.getByRole("button", { name: "Enviar para o robô" }).closest("form")!));
    await waitFor(() => expect(screen.getByRole("status").textContent).toContain("Vaga enviada."), { timeout: 2000 });
    expect(screen.getByRole("button", { name: "Enviar para o robô" }).hasAttribute("disabled")).toBe(false);
  });
});
