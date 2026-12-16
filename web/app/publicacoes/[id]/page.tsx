import Link from "next/link";
import { notFound } from "next/navigation";
import PostActions from "@/components/PostActions";
import PostChips from "@/components/PostChips";
import PostImage from "@/components/PostImage";
import { makePostImage } from "@/app/publicacoes/acoes";
import type { Post } from "@/lib/posts/types";
import { downloadName, imageUrl, postDate } from "@/lib/posts/view";
import { supabaseServidor } from "@/lib/supabase/server";

// making the image (AI call + drawing + upload) runs in this route's function
export const maxDuration = 60;

export default async function Publicacao({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const supabase = await supabaseServidor();
  const [{ data }, { data: size }] = await Promise.all([
    supabase.from("posts").select("*").eq("id", Number(id)).maybeSingle(),
    supabase.from("image_settings").select("width, height").maybeSingle(),
  ]);
  if (!data) notFound();
  const post = data as Post;
  const width = post.image_width ?? size?.width ?? 1080;
  const height = post.image_height ?? size?.height ?? 1350;
  const src = post.image_path ? imageUrl(post.image_path) : null;

  return (
    <div className="mx-auto max-w-[2000px] space-y-4">
      <Link href="/publicacoes" className="suave text-sm hover:underline">
        ← Publicações do LinkedIn
      </Link>
      <header className="space-y-2">
        <h1 className="titulo-pagina break-words">{post.title}</h1>
        <p className="suave">
          Rascunho de {postDate(post.created_on)} · tema {post.topic_label}
        </p>
        <PostChips label="Por que este tema:" chips={post.reasons.map((text) => ({ text, tone: "green" as const }))} />
      </header>
      <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,540px)_minmax(0,1fr)]">
        <PostImage src={src} alt={`Imagem da publicação: ${post.title}`} width={width} height={height} make={makePostImage.bind(null, post.id)} />
        <section className="min-w-0 space-y-3">
          <PostActions text={post.body} download={src ? { href: src, name: downloadName(post.created_on, post.topic_label) } : null} />
          <div className="painel-leve max-w-[75ch] whitespace-pre-line break-words p-4 text-[15px] leading-relaxed">{post.body}</div>
          <PostChips
            label="Boas práticas:"
            chips={post.rule_results.map((r) => ({ text: `${r.passed ? "✓" : "✗"} ${r.label}`, tone: r.passed ? ("" as const) : ("flower" as const) }))}
          />
          {post.image_source === "code" && post.image_error ? (
            <p className="suave text-xs">Imagem desenhada sem IA ({post.image_error}).</p>
          ) : null}
        </section>
      </div>
    </div>
  );
}
