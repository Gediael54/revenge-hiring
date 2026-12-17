import Image from "next/image";
import Link from "next/link";
import { StatusChip } from "@/components/PostReview";
import { latestByPost, metricSummary } from "@/lib/posts/review";
import { carouselChip, firstLine, imageUrl, postDate } from "@/lib/posts/view";
import type { Metric, Post, Slide } from "@/lib/posts/types";

export type PostSummary = Pick<Post, "id" | "created_on" | "title" | "body" | "topic_label" | "image_path"> &
  Partial<Pick<Post, "format" | "status" | "published_on">> & {
    slides?: Slide[] | null;
    metrics?: Pick<Metric, "post_id" | "measured_on" | "likes" | "comments" | "views">[] | null;
  };

/** One post in the blog-style list: thumbnail (a carousel's cover), date, status, title, the first line and, once
 * published, the latest numbers typed in. */
export default function PostCard({ post }: { post: PostSummary }) {
  const slides = post.format === "carousel" ? (post.slides?.length ?? 0) : 0;
  const latest = latestByPost(post.metrics ?? []).get(post.id);
  return (
    <Link href={`/publicacoes/${post.id}`} className="painel cartao-vaga flex min-w-0 gap-3 p-3">
      <div className="relative aspect-[4/5] w-24 flex-none overflow-hidden rounded-lg border-2 sm:w-28" style={{ borderColor: "var(--borda)", background: "var(--copa)" }}>
        {post.image_path ? (
          <Image src={imageUrl(post.image_path)} alt="" fill sizes="112px" className="object-cover" />
        ) : (
          <span className="absolute inset-0 flex items-center justify-center p-2 text-center text-[11px] font-semibold" style={{ color: "var(--fundo)" }}>
            {slides ? "Slides ao abrir" : "Imagem ao abrir"}
          </span>
        )}
      </div>
      <div className="min-w-0 flex-1 space-y-1">
        <p className="suave flex flex-wrap items-center gap-1 text-xs">
          {postDate(post.created_on)} · <span className="etiqueta etiqueta-verde">{post.topic_label}</span>
          {slides ? <span className="etiqueta">{carouselChip(slides)}</span> : null}
          {post.status && post.status !== "draft" ? <StatusChip status={post.status} publishedOn={post.published_on} /> : null}
        </p>
        <h2 className="break-words text-lg font-semibold leading-snug" style={{ fontFamily: "var(--fonte-titulo)" }}>
          {post.title}
        </h2>
        <p className="suave line-clamp-2 break-words text-sm">{firstLine(post.body)}</p>
        {latest ? (
          <p className="break-words text-xs font-semibold">
            {metricSummary(latest)} <span className="suave font-normal">em {postDate(latest.measured_on)}</span>
          </p>
        ) : null}
      </div>
    </Link>
  );
}
