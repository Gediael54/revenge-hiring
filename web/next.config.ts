import type { NextConfig } from "next";

/** The commit this build came from (CI passes it; a Git-connected Vercel build has its own): CI checks production serves it. */
const commit = (process.env.GITHUB_SHA || process.env.VERCEL_GIT_COMMIT_SHA || "local").slice(0, 7);

/** Security headers for every page. The resume preview uses blob: iframes, so frames from the same origin stay allowed. */
const securityHeaders = [
  { key: "X-Frame-Options", value: "SAMEORIGIN" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), payment=()" },
  { key: "Strict-Transport-Security", value: "max-age=63072000; includeSubDomains" },
  { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
];

/** Post images live in Supabase Storage; next/image resizes them (WebP/AVIF) from this host only. */
const supabase = process.env.NEXT_PUBLIC_SUPABASE_URL ? new URL(process.env.NEXT_PUBLIC_SUPABASE_URL) : null;

const nextConfig: NextConfig = {
  poweredByHeader: false,
  images: {
    remotePatterns: supabase
      ? [{ protocol: supabase.protocol.replace(":", "") as "http" | "https", hostname: supabase.hostname, port: supabase.port, pathname: "/storage/v1/object/public/post-images/**" }]
      : [],
    // the images never change (new name on change): keep the resized copies for a year
    minimumCacheTTL: 31536000,
  },
  // the fonts the post image and the carousel slides are drawn with are read from disk at run time
  // (lib/posts/compose.tsx, lib/posts/styles/text.ts)
  outputFileTracingIncludes: { "/publicacoes/**": ["./lib/posts/fonts/*.ttf"] },
  env: { NEXT_PUBLIC_COMMIT: commit },
  // Browser-side cache of visited pages: going back to a screen seen less than 30 s ago (3 min for back/forward and
  // prefetched loading screens) is instant. It lives in each user's browser, so nobody sees another person's data,
  // and every server action calls revalidatePath, which clears it right after a change.
  // resumes sent to "Minha base" (up to 4 MB, checked in lerArquivo)
  experimental: { staleTimes: { dynamic: 30, static: 180 }, serverActions: { bodySizeLimit: "5mb" } },
  // pdfjs reads PDFs and resvg rasterises the carousel slides on the server (resvg is a native module); fontkit shapes
  // the slide text and its unicode data is read with new URL(..., import.meta.url), which the bundler breaks:
  // loaded from node_modules as is, not bundled
  serverExternalPackages: ["pdfjs-dist", "@resvg/resvg-js", "fontkit"],
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
};

export default nextConfig;
