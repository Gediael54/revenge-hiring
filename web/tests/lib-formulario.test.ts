import { describe, expect, it } from "vitest";
import { pedidoDoFormulario, perfilDoFormulario } from "@/lib/formulario";

describe("forms with absent fields", () => {
  it("asks for a name when the field is missing", () => {
    const fd = new FormData();
    fd.append("modalidades", "Remoto");
    expect(perfilDoFormulario(fd)).toEqual({ erro: "Dê um nome ao perfil (até 80 caracteres)." });
  });
  it("a job request without profile id keeps it empty", () => {
    const fd = new FormData();
    fd.append("url", "https://x.com/v");
    expect(pedidoDoFormulario(fd)).toEqual({
      dados: { perfil_id: "", url: "https://x.com/v", descricao: "", titulo: "", empresa: "", observacoes: "" },
    });
  });
});
