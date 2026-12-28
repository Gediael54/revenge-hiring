import Link from "next/link";
import { notFound } from "next/navigation";
import PageHeader from "@/components/PageHeader";
import PostActions from "@/components/PostActions";
import CarouselStudio from "@/components/CarouselStudio";
import PostChips from "@/components/PostChips";
import PostImage from "@/components/PostImage";
import PostMetrics from "@/components/PostMetrics";
import PostReview from "@/components/PostReview";
import PostText from "@/components/PostText";
import {
  checkPostText,
  deletePostMetric,
  makeCarouselSet,
  makePostImage,
  movePost,
  redoCarouselSlide,
  savePostMetric,
  savePostText,
  savePublicationTitle,
} from "@/app/publicacoes/acoes";
import { callApi } from "@/lib/api";
import type { PostPage } from "@/lib/posts/review";
import { scriptOfPost } from "@/lib/posts/styles/script";
import { publicationTitle, startStyle, studioSets } from "@/lib/posts/styles/sets";
import { downloadName, imageUrl, postDate } from "@/lib/posts/view";

// making the image (AI calls + drawing + upload; a carousel set draws, re-checks and uploads 3 to 10 slides) runs in
// this function
export const maxDuration = 60;

export default async function Publicacao({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  if (!/^\d+$/.test(id)) notFound();
  const r = await callApi<PostPage>(`/posts/${id}`);
  if (r.erro !== undefined) {
    if (r.status === 404) notFound();
    return <PageHeader title="Publicações do LinkedIn" context={r.erro} />;
  }
  const { post, metrics, moves, limits, today: day, image_size: size, carousel_style: style } = r.data;
  const width = post.image_width ?? size?.width ?? 1080;
  const height = post.image_height ?? size?.height ?? 1350;
  const src = post.image_path ? imageUrl(post.image_path) : null;
  const make = makePostImage.bind(null, post.id);
  const script = post.format === "carousel" && post.carousel?.slides.length ? scriptOfPost(post.carousel, post.title) : null;
  const legacy = script && post.slide_paths?.length ? post.slide_paths.map((p) => imageUrl(p)) : null;

  const text = (
    <section className="min-w-0 space-y-3">
      <PostActions text={post.body} download={script ? undefined : src ? { href: src, name: downloadName(post.created_on, post.topic_label) } : null} />
      <PostText
        text={{ title: post.title, subtitle: post.subtitle, body: post.body }}
        results={post.rule_results}
        limits={limits}
        editable={post.status === "draft"}
        check={checkPostText.bind(null, post.id)}
        save={savePostText.bind(null, post.id)}
      />
      {post.image_source === "code" && post.image_error ? (
        <p className="suave text-xs">
          {script ? "Slides desenhados" : "Imagem desenhada"} sem IA ({post.image_error}).
        </p>
      ) : null}
    </section>
  );

  return (
    <div className="mx-auto max-w-[2000px] space-y-4">
      <Link href="/publicacoes" className="suave text-sm hover:underline">
        ← Publicações do LinkedIn
      </Link>
      <header className="space-y-2">
        <h1 className="titulo-pagina break-words">{post.title}</h1>
        <p className="suave">
          Criada em {postDate(post.created_on)} · tema {post.topic_label}
          {script ? ` · carrossel de ${script.slides.length} quadros: “${publicationTitle(post)}”` : ""}
        </p>
        <PostChips label="Por que este tema:" chips={post.reasons.map((text) => ({ text, tone: "green" as const }))} />
        <PostReview
          status={post.status}
          publishedOn={post.published_on ?? null}
          moves={moves}
          createdOn={post.created_on}
          today={day}
          move={movePost.bind(null, post.id)}
        />
      </header>
      {script ? (
        <div className="space-y-5">
          <CarouselStudio
            count={script.slides.length}
            captions={script.slides.map((s) => s.caption)}
            width={1080}
            height={1350}
            initialStyle={startStyle(post, style)}
            sets={studioSets(post, imageUrl)}
            legacy={legacy}
            title={publicationTitle(post)}
            zipName={downloadName(post.created_on, post.topic_label, "zip")}
            generate={makeCarouselSet.bind(null, post.id)}
            redo={redoCarouselSlide.bind(null, post.id)}
            saveTitle={savePublicationTitle.bind(null, post.id)}
          />
          {text}
        </div>
      ) : (
        <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,540px)_minmax(0,1fr)]">
          <PostImage src={src} alt={`Imagem da publicação: ${post.title}`} width={width} height={height} make={make} />
          {text}
        </div>
      )}
      {post.status === "published" || metrics.length ? (
        <PostMetrics
          metrics={metrics}
          publishedOn={post.published_on ?? post.created_on}
          today={day}
          canAdd={post.status === "published"}
          save={savePostMetric.bind(null, post.id)}
          remove={deletePostMetric.bind(null, post.id)}
        />
      ) : null}
    </div>
  );
}
