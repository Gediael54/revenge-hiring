import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({ usePathname: () => "/" }));
vi.mock("@/app/acoes", () => ({ sair: vi.fn() }));

import AccountMenu from "@/components/AccountMenu";

describe("AccountMenu", () => {
  const open = () => fireEvent.click(screen.getByRole("button", { name: "Conta: ana@x.com" }));

  it("shows only the profile icon until clicked, then the e-mail, Meu perfil and Sair", () => {
    render(<AccountMenu email="ana@x.com" profileHref="/perfis/p1" />);
    expect(screen.getByText("A")).toBeTruthy();
    expect(screen.queryByRole("menu")).toBeNull();
    open();
    expect(screen.getByRole("button", { name: "Conta: ana@x.com" }).getAttribute("aria-expanded")).toBe("true");
    expect(screen.getByText("ana@x.com")).toBeTruthy();
    expect(screen.getByRole("menuitem", { name: "Meu perfil" }).getAttribute("href")).toBe("/perfis/p1");
    expect(screen.getByRole("menuitem", { name: "Sair" })).toBeTruthy();
    expect(screen.getByRole("menu").className).toContain("top-full");
  });

  it("closes on Escape, on a click outside and on a second click", () => {
    render(<AccountMenu email="ana@x.com" profileHref="/perfis/p1" opensUp />);
    open();
    expect(screen.getByRole("menu").className).toContain("bottom-full");
    fireEvent.keyDown(document, { key: "Enter" });
    expect(screen.getByRole("menu")).toBeTruthy();
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByRole("menu")).toBeNull();
    open();
    fireEvent.mouseDown(screen.getByRole("menu"));
    expect(screen.getByRole("menu")).toBeTruthy();
    fireEvent.mouseDown(document.body);
    expect(screen.queryByRole("menu")).toBeNull();
    open();
    open();
    expect(screen.queryByRole("menu")).toBeNull();
  });

  it("uses ? when there is no e-mail", () => {
    render(<AccountMenu email="" profileHref="/perfis/novo" />);
    expect(screen.getByText("?")).toBeTruthy();
  });
});
