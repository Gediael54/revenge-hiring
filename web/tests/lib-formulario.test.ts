import { describe, expect, it } from "vitest";
import { pedidoDoFormulario } from "@/lib/formulario";

describe("forms with absent fields", () => {
  it("a job request without profile id keeps it empty", () => {
    const fd = new FormData();
    fd.append("url", "https://x.com/v");
    expect(pedidoDoFormulario(fd)).toEqual({
      dados: { perfil_id: "", url: "https://x.com/v", descricao: "", titulo: "", empresa: "", observacoes: "" },
    });
  });
});
