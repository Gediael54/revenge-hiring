import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import HelpTip from "@/components/HelpTip";

describe("HelpTip", () => {
  it("opens on click, closes on outside click and on Escape, without taking layout space", () => {
    render(
      <div>
        <p>outside</p>
        <HelpTip label="Método XYZ" align="right">
          texto da dica
        </HelpTip>
      </div>,
    );
    const button = screen.getByRole("button", { name: "Ajuda: Método XYZ" });
    expect(screen.queryByText("texto da dica")).toBeNull();
    fireEvent.click(button);
    expect(button.getAttribute("aria-expanded")).toBe("true");
    const card = screen.getByRole("dialog", { name: "Método XYZ" });
    // rendered in <body> with fixed position, so no sticky panel or overflow can cover or clip it
    expect(card.className).toContain("fixed");
    expect(card.parentElement).toBe(document.body);
    fireEvent.mouseDown(card); // a click inside keeps it open
    expect(screen.getByText("texto da dica")).toBeTruthy();
    fireEvent.mouseDown(screen.getByText("outside"));
    expect(screen.queryByText("texto da dica")).toBeNull();
    fireEvent.click(button);
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByText("texto da dica")).toBeNull();
    fireEvent.click(button);
    fireEvent.click(button); // toggles closed
    expect(screen.queryByText("texto da dica")).toBeNull();
  });
});
