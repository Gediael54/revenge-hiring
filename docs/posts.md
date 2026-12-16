# LinkedIn posts (plan step 6)

One draft a day per active profile, shown in "Publicações do LinkedIn" (`/publicacoes`). The person publishes by
hand: "Copiar texto" and "Baixar imagem". No LinkedIn API.

## Flow

```
GitHub Actions (robo.yml, after the job search)            Site (Vercel Function, first time the post is opened)
python -m vagas.content                                     /publicacoes/[id] -> makePostImage (server action)
  post_settings.daily_drafts_enabled? (default off)           posts row (RLS: owner only), claim it
  topic  = pick_topic(recent matching jobs, used topics)      image_settings + image_models
  text   = Claude (llm.claude_json), person's voice           background = AI Gateway  | code drawing (fallback)
  check  = post_rules; retry with the broken rules named      PNG = background + our title box (next/og, our fonts)
  insert posts (service role)                                 upload post-images/<profile>/<post>-<uuid>.png
                                                              update the post's image columns
```

| Piece | Where | Code |
|---|---|---|
| Topic picker (no AI) | robot | `src/vagas/content/topics.py` |
| Post rules check | robot | `src/vagas/content/rules.py`, table `post_rules` |
| Text (Claude) | robot | `src/vagas/content/drafts.py` |
| Daily job and switch | robot | `src/vagas/content/job.py`, table `post_settings`, step in `.github/workflows/robo.yml` |
| Background: AI | site | `web/lib/posts/gateway.ts`, tables `image_settings`, `image_models` |
| Background: code | site | `web/lib/posts/background.ts` (seeded shapes or the chart of the most asked skills) |
| Title on the image | site | `web/lib/posts/compose.tsx` (Fraunces and Inter files in `web/lib/posts/fonts`, OFL) |
| Make once, store, record | site | `web/lib/posts/image.ts`, `web/lib/posts/store.ts` |
| Screens | site | `web/app/publicacoes`, `web/components/Post*.tsx` |

## Topic (deterministic)

From the profile's matching jobs of the last `jobs_window_days` (14): each job's `competencias_vaga` says which
skills it asks and whether the profile has each one. The topic is the most asked skill the profile has, not used in
the last `no_repeat_days` (30); a skill with a story in the structured profile wins a tie, then the name. Fewer
than `min_jobs` (3) jobs with skills, or no candidate: no draft that day. The reasons become the chips under "Por
que este tema" ("Pedida em 6 de 20 vagas (30%)", "Vagas dos últimos 14 dias", "Você tem história em X", "Sem
repetir há 30 dias").

## Rules (table `post_rules`)

Checked by the robot before a draft is stored as `draft`. A draft that still fails after `max_attempts` Claude calls
is stored as `rejected`, not listed (the list says how many were left out). Kinds: `hook_max_chars` (first 2 lines
up to 210 characters, before "ver mais"), `mentions_topic` and `max_chars` (one idea), `paragraph_max_chars`,
`number_or_lesson`, `ends_with_question`, `hashtag_count` (3-5), `no_links`. Labels are what the screen shows.
Adding a rule of an existing kind, changing a limit or turning one off is a row change, no deploy.

## Where the image is made, and why the site

The image is made by the site, in the Vercel Function of `/publicacoes/[id]`, the first time the owner opens the
post. Reasons:

1. **No new secret.** On Vercel each function request carries a short-lived OIDC token
   (`x-vercel-oidc-token` header) that the AI Gateway accepts. The robot runs on GitHub Actions, where calling the
   gateway would need a long-lived `AI_GATEWAY_API_KEY` secret (or a Vercel token to pull a 12-hour OIDC token).
2. **No new dependency.** `next/og` (Satori + resvg) ships with Next.js and draws the title with our font files, so
   the accents are exact. In Python it would need Pillow, an SVG rasterizer and the same fonts.
3. **Pay only for what is seen.** A post nobody opens never calls the image model.
4. **Same session, same rules.** It runs with the person's session; RLS allows filling the image columns of their
   own posts only, and the Storage policy allows uploads only into their profile's folder.

Cost of the choice: the first open waits a few seconds (a placeholder of the same size is shown, so nothing jumps).
Two tabs opening at once do not pay twice: the first request claims the post (`image_claimed_at`); a claim older
than 2 minutes is considered abandoned.

The gateway credential order is: the request's OIDC header, then `AI_GATEWAY_API_KEY`, then `VERCEL_OIDC_TOKEN`
(local development, from `vercel env pull`).

## Image settings (table `image_settings`, one row)

| Column | Default | Meaning |
|---|---|---|
| `source` | `code` | `ai`: background from the gateway; `code`: drawn by code, no AI call at all |
| `model_id` | `bytedance/seedream-5.5` | a row of `image_models` (id as the gateway names it) |
| `width`, `height` | 1080 x 1350 | portrait; 1200 x 627 also works (the title box moves to the left) |
| `price_cap_usd` | 0.05 | a model whose `price_usd` is above it is not called (code drawing instead) |
| `prompt_template` | flat illustration, "no text, no letters..." | `{topic}` is replaced by the topic only |
| `code_style` | `shapes` | `chart`: bars of the most asked skills, labels written by us |

The default is `code` until the model is chosen (the cost test could not run, see
`docs/research/image-cost-test.md`). Switching to AI is one update:
`update image_settings set source = 'ai', model_id = '<id>';`.

Any AI failure (gateway down, no credit, unknown format) falls back to the code drawing; the reason is kept in
`posts.image_error` and shown in small print under the post.

**No personal data reaches the image model:** the prompt is the template plus the topic label (a skill name),
cleaned to letters, digits and a few signs. The title written on the image is ours, drawn locally.

**No "AI-generated" label** (owner's decision). Therefore models whose terms forbid removing AI markings are refused
by a check on `image_models.id`: Black Forest Labs (`bfl/`, FLUX) and xAI (`spacexai/`, Grok Imagine adds a visible
watermark whose removal its policy forbids). Seedream is called with `watermark: false` (ByteDance's visible mark is
optional); the gateway passing that field through is not verified yet. Composition re-encodes the image, so C2PA
metadata from a provider does not survive; invisible watermarks in the pixels (if any) may.

## Storage and cache

Bucket `post-images`, public read (the URL has a random part and the image carries only the topic title, no contact
data), PNG only, 5 MB. Each image is written once (`upsert: false`) under
`<profile id>/<post id>-<uuid>.png` with `Cache-Control: max-age=31536000`; a new image gets a new name. The site
shows it with `next/image` (resized to WebP/AVIF, `minimumCacheTTL` one year, fixed aspect ratio, lazy in the list).
"Baixar imagem" uses Supabase's `?download=<name>` so the browser saves the file.

## Turning it on

1. Apply the migration (CI does it on deploy).
2. `update post_settings set daily_drafts_enabled = true;` drafts start on the next robot run.
3. Optional: add a credit card to the Vercel team's AI Gateway, run `npm run image-cost-test` in `web/`, pick a
   model and `update image_settings set source = 'ai', model_id = '...';`.
