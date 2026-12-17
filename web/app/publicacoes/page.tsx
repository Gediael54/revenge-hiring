import Link from "next/link";
import PostCard, { type PostSummary } from "@/components/PostCard";
import { discardedNote, rejectedNote } from "@/lib/posts/view";
import { supabaseServidor } from "@/lib/supabase/server";

/** How many posts the list shows at first and adds on each "Mostrar mais" (docs/ui-rules.md, rule 1). */
const PAGE = 6;

export default async function Publicacoes({ searchParams }: { searchParams: Promise<{ ver?: string }> }) {
  const { ver } = await searchParams;
  const shown = Math.max(PAGE, Math.min(Number(ver) || PAGE, 600));
  const supabase = await supabaseServidor();
  const [{ data, count }, { count: rejected }, { count: discarded }] = await Promise.all([
    supabase
      .from("posts")
      .select(
        "id, created_on, title, body, topic_label, image_path, format, status, published_on, slides:carousel->slides, metrics:post_metrics(post_id, measured_on, likes, comments, views)",
        { count: "exact" },
      )
      .in("status", ["draft", "approved", "published"])
      .order("created_on", { ascending: false })
      .limit(shown),
    // the robot's rejections (failed the rules) and the person's (discarded on the screen) are told apart
    supabase.from("posts").select("id", { count: "exact", head: true }).eq("status", "rejected").is("status_changed_at", null),
    supabase.from("posts").select("id", { count: "exact", head: true }).eq("status", "rejected").not("status_changed_at", "is", null),
  ]);
  const posts = (data ?? []) as PostSummary[];
  const total = count ?? posts.length;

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
