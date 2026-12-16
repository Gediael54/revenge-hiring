import Image from "next/image";
import Link from "next/link";
import { firstLine, imageUrl, postDate } from "@/lib/posts/view";
import type { Post } from "@/lib/posts/types";

export type PostSummary = Pick<Post, "id" | "created_on" | "title" | "body" | "topic_label" | "image_path">;

/** One post in the blog-style list: thumbnail, date, title and the first line. */
export default function PostCard({ post }: { post: PostSummary }) {
  return (
    <Link href={`/publicacoes/${post.id}`} className="painel cartao-vaga flex min-w-0 gap-3 p-3">
      <div className="relative aspect-[4/5] w-24 flex-none overflow-hidden rounded-lg border-2 sm:w-28" style={{ borderColor: "var(--borda)", background: "var(--copa)" }}>
        {post.image_path ? (
          <Image src={imageUrl(post.image_path)} alt="" fill sizes="112px" className="object-cover" />
        ) : (
          <span className="absolute inset-0 flex items-center justify-center p-2 text-center text-[11px] font-semibold" style={{ color: "var(--fundo)" }}>
            Imagem ao abrir
          </span>
        )}
      </div>
      <div className="min-w-0 flex-1 space-y-1">
        <p className="suave text-xs">
          {postDate(post.created_on)} · <span className="etiqueta etiqueta-verde">{post.topic_label}</span>
        </p>
        <h2 className="break-words text-lg font-semibold leading-snug" style={{ fontFamily: "var(--fonte-titulo)" }}>
          {post.title}
        </h2>
        <p className="suave line-clamp-2 break-words text-sm">{firstLine(post.body)}</p>
      </div>
    </Link>
  );
}
