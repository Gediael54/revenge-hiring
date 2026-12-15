"use client";

import { useRouter } from "next/navigation";

export default function SeletorPerfil({ perfis, atual }: { perfis: { id: string; nome: string }[]; atual: string }) {
  const router = useRouter();
  if (perfis.length < 2) return null;
  return (
    <label className="text-sm">
      <span className="suave mr-2">Perfil</span>
      <select
        className="campo inline-block w-auto"
        value={atual}
        onChange={(e) => router.push(`/?perfil=${e.target.value}`)}
      >
        {perfis.map((p) => (
          <option key={p.id} value={p.id}>
            {p.nome}
          </option>
        ))}
      </select>
    </label>
  );
}
