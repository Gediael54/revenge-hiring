import Link from "next/link";
import PageHeader from "@/components/PageHeader";
import PostCard from "@/components/PostCard";
import { callApi } from "@/lib/api";
import type { PostList } from "@/lib/posts/review";
import { discardedNote, rejectedNote } from "@/lib/posts/view";

/** How many posts the list shows at first and adds on each "Mostrar mais" (docs/ui-rules.md, rule 1). */
const PAGE = 6;

export default async function Publicacoes({ searchParams }: { searchParams: Promise<{ ver?: string }> }) {
  const { ver } = await searchParams;
  const shown = Math.max(PAGE, Math.min(Math.floor(Number(ver)) || PAGE, 600));
  const r = await callApi<PostList>(`/posts?limit=${shown}`);
  if (r.erro !== undefined) return <PageHeader title="Publicações do LinkedIn" context={r.erro} />;
  const { posts, total, rejected, discarded } = r.data;

  return (
    <div className="mx-auto max-w-[2000px] space-y-5">
      <header className="space-y-1">
        <h1 className="titulo-pagina">Publicações do LinkedIn</h1>
        <p className="suave max-w-[75ch]">
          Um rascunho por dia sobre um tema que as suas vagas pedem e que você já fez. Abra, ajuste o texto, aprove, copie
          o texto, baixe a imagem e publique no LinkedIn. Depois, anote as curtidas, os comentários e as visualizações.
        </p>
      </header>
      {posts.length ? (
        <ul className="grid gap-4 [grid-template-columns:repeat(auto-fill,minmax(min(100%,420px),1fr))]">
          {posts.map((p) => (
            <li key={p.id} className="min-w-0">
              <PostCard post={p} />
            </li>
          ))}
        </ul>
      ) : (
        <p className="painel-leve border-dashed p-4 text-sm">
          Nenhuma publicação ainda. O robô cria um rascunho por dia quando as publicações estão ligadas.
        </p>
      )}
      {total > posts.length && (
        <Link href={`/publicacoes?ver=${shown + PAGE}`} className="botao" scroll={false}>
          Mostrar mais
        </Link>
      )}
      {rejected ? <p className="suave text-xs">{rejectedNote(rejected)}</p> : null}
      {discarded ? <p className="suave text-xs">{discardedNote(discarded)}</p> : null}
    </div>
  );
}
