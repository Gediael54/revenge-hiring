import { type Historia, novaHistoria, type PerfilEstruturado } from "@/lib/perfil";

/** A profile with every section empty, as the API sends it. */
export function vazio(): PerfilEstruturado {
  return {
    contatos: { nome: "", email: "", telefone: "", cidade: "", linkedin: "", github: "", portfolio: "" },
    resumo: "",
    skills: [],
    experiencias: [],
    formacao: [],
    certificacoes: [],
    idiomas: [],
    projetos: [],
    preferencias_texto: "",
  };
}

export const historia = (parts: Partial<Historia> = {}): Historia => ({ ...novaHistoria(), ...parts });
