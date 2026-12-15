import { execSync } from "node:child_process";
import type { NextConfig } from "next";

/** The commit this build came from: CI checks that production serves it after a deploy. */
function commit(): string {
  const sha = process.env.GITHUB_SHA || process.env.VERCEL_GIT_COMMIT_SHA;
  if (sha) return sha.slice(0, 7);
  try {
    return execSync("git rev-parse --short=7 HEAD", { stdio: ["ignore", "pipe", "ignore"] }).toString().trim();
  } catch {
    return "local";
  }
}

/** Security headers for every page. The resume preview uses blob: iframes, so frames from the same origin stay allowed. */
const securityHeaders = [
  { key: "X-Frame-Options", value: "SAMEORIGIN" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), payment=()" },
  { key: "Strict-Transport-Security", value: "max-age=63072000; includeSubDomains" },
  { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
];

const nextConfig: NextConfig = {
  poweredByHeader: false,
  env: { NEXT_PUBLIC_COMMIT: commit() },
  // Browser-side cache of visited pages: going back to a screen seen less than 30 s ago (3 min for back/forward and
  // prefetched loading screens) is instant. It lives in each user's browser, so nobody sees another person's data,
  // and every server action calls revalidatePath, which clears it right after a change.
  experimental: { staleTimes: { dynamic: 30, static: 180 } },
  async headers() {
    return [{ source: "/:path*", headers: securityHeaders }];
  },
};

export default nextConfig;
