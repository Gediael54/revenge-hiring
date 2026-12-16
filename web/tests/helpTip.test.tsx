import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import HelpTip from "@/components/HelpTip";

describe("HelpTip", () => {
  it("opens in the flow right after the button, and closes on outside click, Escape and a second click", () => {
    const { container } = render(
      <div className="flex flex-wrap">
        <p>outside</p>
        <HelpTip label="Método XYZ">texto da dica</HelpTip>
      </div>,
    );
    const button = screen.getByRole("button", { name: "Ajuda: Método XYZ" });
    expect(screen.queryByText("texto da dica")).toBeNull();
    fireEvent.click(button);
    expect(button.getAttribute("aria-expanded")).toBe("true");
    const card = screen.getByRole("note", { name: "Método XYZ" });
    // in the page, after the button: it pushes what is below instead of floating over it
    expect(card.parentElement).toBe(container.firstElementChild);
    expect(button.nextElementSibling).toBe(card);
    expect(card.className).toBe("ajuda-cartao");
    fireEvent.mouseDown(card); // a click inside keeps it open
    expect(screen.getByText("texto da dica")).toBeTruthy();
    fireEvent.mouseDown(screen.getByText("outside"));
    expect(screen.queryByText("texto da dica")).toBeNull();
    fireEvent.click(button);
    fireEvent.keyDown(document, { key: "Enter" });
    expect(screen.getByText("texto da dica")).toBeTruthy();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByText("texto da dica")).toBeNull();
    fireEvent.click(button);
    fireEvent.click(button); // toggles closed
    expect(screen.queryByText("texto da dica")).toBeNull();
  });
});
