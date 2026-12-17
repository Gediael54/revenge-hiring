import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

const refresh = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));
vi.mock("next/link", () => ({
  default: ({ href, children, ...p }: { href: string; children: React.ReactNode }) => (
    <a href={href} {...p}>
      {children}
    </a>
  ),
}));
vi.mock("next/image", () => ({
  // eslint-disable-next-line @next/next/no-img-element -- test double of next/image
  default: ({ src, alt, className }: { src: string; alt: string; className?: string }) => <img src={src} alt={alt} className={className} />,
}));

import PostActions from "@/components/PostActions";
import PostCard from "@/components/PostCard";
import PostCarousel from "@/components/PostCarousel";
import PostChips from "@/components/PostChips";
import PostImage, { BUSY_RETRY_MS } from "@/components/PostImage";
import type { ImageOutcome } from "@/lib/posts/image";
import * as zip from "@/lib/posts/zip";

afterEach(() => {
  vi.useRealTimers();
  refresh.mockClear();
});

const POST = { id: 3, created_on: "2026-12-16", title: "Carga de 12 h", body: "\nGancho forte\nresto", topic_label: "Airflow", image_path: null };

describe("PostCard", () => {
  it("links to the post with date, topic, title and first line", () => {
    render(<PostCard post={POST} />);
    const link = screen.getByRole("link");
    expect(link.getAttribute("href")).toBe("/publicacoes/3");
    expect(link.textContent).toContain("16/12/2026");
    expect(link.textContent).toContain("Airflow");
    expect(screen.getByRole("heading", { name: "Carga de 12 h" })).toBeTruthy();
    expect(screen.getByText("Gancho forte")).toBeTruthy();
    expect(screen.getByText("Imagem ao abrir")).toBeTruthy();
  });

  it("a carousel shows its cover and the 'carrossel · N' chip", () => {
    const slides = Array.from({ length: 6 }, () => ({ kind: "how" as const, caption: "c", scene: "s" }));
    render(<PostCard post={{ ...POST, format: "carousel", slides }} />);
    expect(screen.getByText("carrossel · 6")).toBeTruthy();
    expect(screen.getByText("Slides ao abrir")).toBeTruthy();
    const single = render(<PostCard post={{ ...POST, format: "single", slides: null }} />);
    expect(single.container.textContent).not.toContain("carrossel");
    const empty = render(<PostCard post={{ ...POST, format: "carousel", slides: null }} />);
    expect(empty.container.textContent).not.toContain("carrossel");
  });

  it("shows the thumbnail when the image exists", () => {
    const { container } = render(<PostCard post={{ ...POST, image_path: "p1/3-x.png" }} />);
    expect(container.querySelector("img")?.getAttribute("src")).toContain("/storage/v1/object/public/post-images/p1/3-x.png");
  });
});

describe("PostChips", () => {
  it("label plus chips with their tones; nothing when empty", () => {
    const { container } = render(
      <PostChips label="Por que:" chips={[{ text: "a", tone: "green" }, { text: "b", tone: "flower" }, { text: "c" }]} />,
    );
    expect(screen.getByText("Por que:")).toBeTruthy();
    expect(screen.getByText("a").className).toContain("etiqueta-verde");
    expect(screen.getByText("b").className).toContain("etiqueta-flor");
    expect(screen.getByText("c").className).not.toContain("etiqueta-");
    const empty = render(<PostChips label="x" chips={[]} />);
    expect(empty.container.innerHTML).toBe("");
    expect(container.innerHTML).not.toBe("");
  });
});

describe("PostActions", () => {
  it("copies the text", async () => {
    const writeText = vi.fn(async () => undefined);
    Object.assign(navigator, { clipboard: { writeText } });
    render(<PostActions text="o post" download={{ href: "https://s/x.png", name: "publicacao.png" }} />);
    fireEvent.click(screen.getByRole("button", { name: "Copiar texto" }));
    expect(await screen.findByRole("button", { name: "Texto copiado" })).toBeTruthy();
    expect(writeText).toHaveBeenCalledWith("o post");
    const link = screen.getByRole("link", { name: "Baixar imagem" });
    expect(link.getAttribute("href")).toBe("https://s/x.png?download=publicacao.png");
    expect(link.getAttribute("download")).toBe("publicacao.png");
  });

  it("explains when copying fails and disables the download without an image", async () => {
    Object.assign(navigator, { clipboard: { writeText: vi.fn(async () => Promise.reject(new Error("no"))) } });
    render(<PostActions text="x" download={null} />);
    fireEvent.click(screen.getByRole("button", { name: "Copiar texto" }));
    expect((await screen.findByRole("alert")).textContent).toContain("Não consegui copiar");
    expect((screen.getByRole("button", { name: "Baixar imagem" }) as HTMLButtonElement).disabled).toBe(true);
  });
});

describe("PostImage", () => {
  const props = { alt: "Imagem", width: 1080, height: 1350 };

  it("shows the image when it exists and never asks for it", () => {
    const make = vi.fn();
    render(<PostImage {...props} src="https://s/x.png" make={make} />);
    expect(screen.getByRole("img", { name: "Imagem" }).getAttribute("src")).toBe("https://s/x.png");
    expect(make).not.toHaveBeenCalled();
  });

  it("asks the server to make it, then refreshes", async () => {
    const make = vi.fn(async (): Promise<ImageOutcome> => ({ status: "ready", path: "p/x.png" }));
    render(<PostImage {...props} src={null} make={make} />);
    expect(screen.getByText(/Gerando a imagem/)).toBeTruthy();
    await waitFor(() => expect(refresh).toHaveBeenCalled());
    expect(make).toHaveBeenCalledTimes(1);
  });

  it("waits while another request makes it", async () => {
    vi.useFakeTimers();
    const outcomes: ImageOutcome[] = [{ status: "busy" }, { status: "ready", path: "p" }];
    const make = vi.fn(async () => outcomes.shift()!);
    render(<PostImage {...props} src={null} make={make} />);
    await act(async () => {});
    expect(make).toHaveBeenCalledTimes(1);
    await act(async () => {
      vi.advanceTimersByTime(BUSY_RETRY_MS);
    });
    expect(make).toHaveBeenCalledTimes(2);
    expect(refresh).toHaveBeenCalled();
  });

  it("gives up after many busy answers", async () => {
    vi.useFakeTimers();
    const make = vi.fn(async (): Promise<ImageOutcome> => ({ status: "busy" }));
    render(<PostImage {...props} src={null} make={make} />);
    for (let i = 0; i < 16; i++)
      await act(async () => {
        vi.advanceTimersByTime(BUSY_RETRY_MS);
      });
    expect(screen.getByRole("alert").textContent).toContain("A imagem não ficou pronta.");
    expect(screen.getByText("Sem imagem por enquanto.")).toBeTruthy();
  });

  it("shows the error and tries again on request", async () => {
    const outcomes: ImageOutcome[] = [{ status: "error", message: "upload: denied" }, { status: "ready", path: "p" }];
    const make = vi.fn(async () => outcomes.shift()!);
    render(<PostImage {...props} src={null} make={make} />);
    expect((await screen.findByRole("alert")).textContent).toContain("upload: denied");
    fireEvent.click(screen.getByRole("button", { name: "Tentar de novo" }));
    await waitFor(() => expect(refresh).toHaveBeenCalled());
  });

  it("a failing server call becomes an error message", async () => {
    const make = vi.fn(async (): Promise<ImageOutcome> => Promise.reject(new Error("offline")));
    render(<PostImage {...props} src={null} make={make} />);
    expect((await screen.findByRole("alert")).textContent).toContain("offline");
  });
});

describe("PostActions for a carousel", () => {
  it("without downloads of its own (the studio has them), only the copy button", () => {
    const { container } = render(<PostActions text="x" />);
    expect(within(container).getAllByRole("button").map((b) => b.textContent)).toEqual(["Copiar texto"]);
    expect(within(container).queryByRole("link")).toBeNull();
  });

  const files = { pdf: { href: "https://s/a.pdf", name: "publicacao.pdf" }, slides: ["https://s/a-1.png", "https://s/a-2.png"], zipName: "publicacao.zip" };

  it("downloads the PDF and the slides as a ZIP", async () => {
    const zipSpy = vi.spyOn(zip, "slidesZip").mockResolvedValue(Uint8Array.from([1, 2]));
    const createObjectURL = vi.fn(() => "blob:zip");
    const revokeObjectURL = vi.fn();
    Object.assign(URL, { createObjectURL, revokeObjectURL });
    const click = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => undefined);
    render(<PostActions text="x" download={null} carousel={files} />);
    const pdf = screen.getByRole("link", { name: "Baixar carrossel (PDF)" });
    expect(pdf.getAttribute("href")).toBe("https://s/a.pdf?download=publicacao.pdf");
    expect(screen.queryByText("Baixar imagem")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Baixar imagens" }));
    await waitFor(() => expect(revokeObjectURL).toHaveBeenCalledWith("blob:zip"));
    expect(zipSpy).toHaveBeenCalledWith(files.slides);
    expect(click).toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Baixar imagens" })).toBeTruthy();
    zipSpy.mockRestore();
    click.mockRestore();
  });

  it("says when the slides could not be downloaded; disabled before they exist", async () => {
    const zipSpy = vi.spyOn(zip, "slidesZip").mockRejectedValue(new Error("404"));
    render(<PostActions text="x" download={null} carousel={files} />);
    fireEvent.click(screen.getByRole("button", { name: "Baixar imagens" }));
    expect(screen.getByRole("button", { name: "Preparando imagens…" })).toBeTruthy();
    expect((await screen.findByRole("alert")).textContent).toContain("Não consegui baixar as imagens");
    zipSpy.mockRestore();
    const before = within(render(<PostActions text="x" download={null} carousel={{ pdf: null, slides: null, zipName: "z" }} />).container);
    expect((before.getByRole("button", { name: "Baixar carrossel (PDF)" }) as HTMLButtonElement).disabled).toBe(true);
    expect((before.getByRole("button", { name: "Baixar imagens" }) as HTMLButtonElement).disabled).toBe(true);
  });
});

describe("PostCarousel", () => {
  const props = { count: 3, captions: ["Capa", "Problema"], width: 1080, height: 1350 };

  it("shows the slides in order with their captions and never asks for them", () => {
    const make = vi.fn();
    render(<PostCarousel {...props} slides={["https://s/1.png", "https://s/2.png", "https://s/3.png"]} make={make} />);
    expect(screen.getByRole("list", { name: "Carrossel de 3 slides" })).toBeTruthy();
    expect(screen.getAllByRole("img").map((i) => i.getAttribute("alt"))).toEqual(["Slide 1 de 3: Capa", "Slide 2 de 3: Problema", "Slide 3 de 3: "]);
    expect(make).not.toHaveBeenCalled();
  });

  it("placeholders while the slides are made, then a refresh", async () => {
    const make = vi.fn(async (): Promise<ImageOutcome> => ({ status: "ready", path: "p/1.png" }));
    render(<PostCarousel {...props} slides={null} make={make} />);
    expect(screen.getByText(/Gerando os slides/)).toBeTruthy();
    expect(screen.getByText("Slide 3")).toBeTruthy();
    await waitFor(() => expect(refresh).toHaveBeenCalled());
  });

  it("shows the error and tries again", async () => {
    const outcomes: ImageOutcome[] = [{ status: "error", message: "upload: denied" }, { status: "ready", path: "p" }];
    const make = vi.fn(async () => outcomes.shift()!);
    render(<PostCarousel {...props} slides={[]} make={make} />);
    expect((await screen.findByRole("alert")).textContent).toContain("Não consegui gerar os slides: upload: denied");
    expect(screen.getByText("Sem slides por enquanto.")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Tentar de novo" }));
    await waitFor(() => expect(refresh).toHaveBeenCalled());
  });
});
