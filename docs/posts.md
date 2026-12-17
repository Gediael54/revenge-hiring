# LinkedIn posts (plan step 6)

One draft a day per active profile, shown in "Publicações do LinkedIn" (`/publicacoes`). The person edits the text if
needed, approves it, publishes by hand ("Copiar texto" and "Baixar imagem"), marks it as published and later types in
the likes, comments and views LinkedIn shows. No LinkedIn API.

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
| Post rules check on edit (port of `rules.py`) | site | `web/lib/posts/rules.ts`, cases shared in `tests/fixtures/post_rules/cases.json` |
| Edit, approve, measure | site | `web/lib/posts/review.ts`, `web/components/Post{Text,Review,Metrics}.tsx`, tables `post_transitions`, `post_metrics` |
| Carousel script and its checks | robot | `src/vagas/content/carousel.py`, table `carousel_rules` |
| Tip carousel: contracts, problems, tips, script, checks | robot | `src/vagas/content/{contracts,problems,tips,script,coherence}.py`, tables `doc_sources`, `tips`, `carousel_templates`, `tip_rules`, `problem_phrases`, `content_focus` |
| Carousel scenes drawn by code | site | `web/lib/posts/scenes.ts` |
| Carousel art direction (palette) | site | `image_settings.carousel_theme`, defaults in `web/lib/posts/theme.ts` |
| Carousel slides, PDF | site | `web/lib/posts/carousel.ts`, `composeSlide` in `compose.tsx`, `pdf-lib` |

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
Adding a rule of an existing kind, changing a limit or turning one off is a row change, no deploy. A new **kind**
needs code on both sides (see "Edit, approve and measure").

## Edit, approve and measure (migration `20261217130000_posts_edit_approve.sql`)

**Screen `/publicacoes/[id]`.**
- "Situação:" chip and the buttons of the changes allowed from it (rows of `post_transitions`, in their `position`):
  Rascunho → "Aprovar" (primary) or "Descartar" (danger, asks first); Aprovada → "Marcar como publicada" (opens the
  date field in the flow, default today in Brazil's time zone, between the draft's day and today) or
  "Voltar a editar". Publicada and Descartada are final. A discarded post leaves the list; the list counts the
  robot's rejections and the person's discards apart (`status_changed_at` is set only by a person's change).
- "Editar texto" (only on a draft): title, subtitle and body in the flow; the post rules run while typing as a
  preview ("Boas práticas (prévia)") and again on the server on "Salvar texto", which stores the text and
  `rule_results`. The text results are replaced; the carousel's and the tip's results (`carousel_rules`,
  `tip_rules`) are kept, since the body does not change the slides. Which rules apply follows `applies_to`:
  `single` for a single image, `tip` for a carousel with `tip_id`, `story` for the other carousels. A new title or
  subtitle on a single post clears `image_path`, so the image (which has the title drawn on it) is made again on the
  next open; the old file stays in the bucket (written once, never deleted by people).
- "Números no LinkedIn" (published posts): day, curtidas, comentários, visualizações; "Salvar números"; the history
  newest first, 6 shown and "Mostrar mais", each with "Apagar" (asks first). The list shows the latest numbers under
  each published post ("12 curtidas · 3 comentários · 450 visualizações em 18/12/2026").

**Metrics as a table, not columns.** `post_metrics` keeps one row per post and day (`unique (post_id, measured_on)`),
so the history stays: day 1 and day 7 tell how a post grew, which is what adjusting topics and rules needs. Columns
on `posts` would keep only the last numbers. Typing the same day again corrects that day's row.

**Who may change what (owner only, never wider).**

| What | Rule | Where |
|---|---|---|
| Whose rows | the owner of the post's profile (`perfis.dono = auth.uid()`), for every read and write | RLS on `posts` ("owner of the profile updates") and on `post_metrics` (select, insert, update, delete) |
| Which post columns | image columns (as before), `title`, `subtitle`, `body`, `rule_results`, `status`, `published_on`; never the robot's columns (`topic_*`, `reasons`, `carousel`, `perfil_id`, `created_on`...) nor `edited_at`/`status_changed_at` | column grants |
| When | the text only while `draft`; `status` only along `post_transitions`; `published_on` not in the future nor before `created_on`; `edited_at` and `status_changed_at` stamped | trigger `posts_person_update` (skipped for the service role: the robot is not affected) |
| Published needs a day | `(status = 'published') = (published_on is not null)` | check constraint |
| Numbers | only on a published post, measured between `published_on` and today; whole numbers from 0; the day and the post fixed once written | RLS `with check`, check constraints, column grants |

`rule_results` is written by the site after its check; someone calling the API directly could store other results,
but only on their own post and only for what they themselves see (the robot never reads it back).

**Post rules on both sides, and why not one.** The robot checks drafts in Python while Claude retries
(`src/vagas/content/rules.py`, unit-tested without a database); the site checks an edit in TypeScript, live while
typing and on save (`web/lib/posts/rules.ts`). Considered and refused: one SQL function called by both (the robot's
retry loop and its tests would need a database; Postgres regex and `unaccent` differ from both languages, so it would
still be a third dialect) and calling the robot from the site (no Python service yet; step 5 adds one, then this check
can move behind the API and the port be deleted). So the logic is written twice but **driven by the same rows and
proved equal on the same cases**: `tests/fixtures/post_rules/cases.json` holds the `post_rules` rows and 33 cases
(emoji length, Unicode `\w` and digits, accents, `.com.br`, `ASP.NET`...); `tests/test_post_rules_cases.py` and
`web/tests/posts-rules.test.ts` run them, and `tests/integracao/test_posts_edit_approve_rls.py` checks the fixture rows
are the table's. Changing a rule's params or label is still a row change; a new `kind` is code on both sides plus a
case in the shared file. The port keeps Python's semantics on purpose: lengths in code points (`[...s].length`),
Unicode `\w`/`\d`, `str.splitlines()` line breaks.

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

## Carousel ("imagens estilo animação, contando uma história")

On some days the draft is a carousel: 6 to 8 slides that tell what the topic's technology is as a short story built
on one metaphor ("O Airflow é o maestro da orquestra de dados"). LinkedIn publishes a carousel as a **document post**,
so the deliverable is a PDF (one 1080x1350 page per slide) plus the slide PNGs.

**Which days.** `post_settings.carousel_weekdays` lists ISO weekdays (1 = Monday ... 7 = Sunday); empty (the default)
means never. Example: `update post_settings set carousel_weekdays = '{3}';` makes Wednesday drafts carousels.

**Script (robot, Claude).** On a carousel day the same Claude call that writes the text also returns, in the same
schema-checked JSON, `metaphor` and `slides: [{kind, caption, scene}]`. Kinds, in order: `cover` (the metaphor as a
title), `problem`, `turn`, `how` (2 or 3), `lesson`, `question`. Captions are Portuguese and go on the slide; scenes
are English and say what the cartoon shows (the recurring character, objects, arrows), never text, logos, real
people or anything from the profile. The script is stored in `posts.carousel` with `posts.format = 'carousel'`.

**Checks (table `carousel_rules`).** Run with the text rules; a broken rule sends the draft back to Claude with the
rule named, like the text rules, and the results are listed with them ("Boas práticas"). Kinds: `slide_count` (6-8),
`first_kind` (cover), `last_asks_question` (last slide is a question ending in "?"), `has_kinds` (problem, turn,
lesson), `kind_count` (2-3 how), `caption_max_words` (14), `caption_max_chars` (95, fits the card),
`metaphor_max_chars` (120), `scene_forbidden_words` (text, logo, brand...). Limits are row changes, no deploy.

**Slides (site, first open).** Same make-once flow as the single image (claim, make, upload, record):

1. Background of each slide: AI when `image_settings.source = 'ai'`, the model is under the price cap and there is a
   credential. The prompt is `image_settings.carousel_style` (the same light editorial look as the code drawing, the
   character and the data-block creatures described in it, "no text, no logos, no real people") with `{scene}`
   replaced by the slide's scene. The calls run
   side by side. **If any slide fails, every slide is drawn by code**, so the story keeps one style.
2. Code drawing (`scenes.ts`). The carousel has its own art direction, not the site's dark green: a friendly
   editorial illustration on a light, warm sky that changes per slide (apricot, lilac, butter, sky, peach, mint, aqua,
   lilac), a ground plane with a hatch texture, soft shadows, dot textures and clouds. Two recurring casts: the
   character (curly hair, round glasses, yellow scarf, teal jacket) and little data-block creatures (cubes with
   faces) that carry the story. Scenes: cover = conducting the blocks on a stage under a spotlight; problem = storm,
   alarm clocks at different times, a tangle, dizzy blocks falling, hands on the head; turn = a lit bulb over a
   sunburst, the blocks marching in two neat lines; how 1 (flow) = numbered stations on posts joined by conveyor
   belts, 1 splits into two 2s that meet at 3, then 4 with a check, blocks riding the belts, the character pointing
   the baton at 1; how 2 (schedule) = the sun rising as a clock whose hand points at today's block jumping onto its
   calendar page, past days ticked; how 3 (watch) = a block trips on a hurdle (red x), a loop arrow marked 2 sends it
   back, it clears the hurdle, reaches the finish flag with a green check, and the character's phone shows the bell;
   lesson = the blocks stacked into a staircase, the character on top with a flag and confetti; question = waving
   next to a bubble with a big question mark, blocks looking up. Step numbers are drawn strokes (no `<text>`). The
   block colors are shuffled per topic and the small sparkles are seeded by it, so two topics do not look the same.
   **Palette as data:** `image_settings.carousel_theme` (jsonb) holds the character colors, the block colors and,
   per drawing (`cover`, `problem`, `turn`, `flow`, `schedule`, `watch`, `lesson`, `question`), `sky`, `glow`,
   `ground` and the card `accent`. A missing or invalid color falls back to the same default in `theme.ts`.
   Example: `update image_settings set carousel_theme = jsonb_set(carousel_theme, '{scenes,flow,sky}', '"#d8f0ff"');`
3. Each slide gets the carousel card: a light card with a soft shadow and a strip in the slide's accent, the topic
   chip, the beat's name in the accent ("O problema", "A virada", "Como funciona", "A lição", "E você?"), a big
   counter "2/8" in the corner, the caption in Fraunces (60/52/46 px; the cover 84/72/64/56 px by length), 60 px
   margins and, on the cover, the pill "Deslize para ver a história →".
4. PDF with `pdf-lib` (pure JavaScript): one page per slide, the page the size of the slide, title = the metaphor,
   no producer or date metadata.
5. Stored as `<profile>/<post>-<uuid>-1.png` ... `-N.png` and `<profile>/<post>-<uuid>.pdf` (same immutable cache);
   `image_path` is slide 1 (the list thumbnail), `slide_paths` and `pdf_path` hold the rest.

**Screen.** `/publicacoes/[id]` shows the slides in a grid that wraps (no inner scrollbar), then "Copiar texto",
"Baixar carrossel (PDF)" and "Baixar imagens" (the browser fetches the slides and saves one ZIP). The list shows the
cover with a "carrossel · N" chip.

**Sample.** `cd web && npm run carousel-sample` renders the hand-written Airflow script
(`web/tests/fixtures/carousel-airflow.json`) with the code drawing into `web/.carousel-sample/airflow/` (gitignored).
`npm run carousel-sample -- dbt` renders `carousel-dbt.json`; `-- airflow --stress` puts the longest caption the
rules allow on every slide, to check the card never covers the scene's key element.

**Cost per carousel at list price** (image only; the code drawing is free):

| Model | Per image | 6 slides | 8 slides | 4 carousels a month (one weekday) |
|---|---|---|---|---|
| `recraft/recraft-v4.1-flash-v2` | US$ 0.007 | US$ 0.042 | US$ 0.056 | ~US$ 0.17-0.22 |
| `meta/muse-image-1.0` | US$ 0.01 | US$ 0.06 | US$ 0.08 | ~US$ 0.24-0.32 |
| `bytedance/seedream-5.5` | US$ 0.02 | US$ 0.12 | US$ 0.16 | ~US$ 0.48-0.64 |
| code drawing | 0 | 0 | 0 | 0 |

`price_cap_usd` is per image; a carousel pays it up to 8 times.

## Tip carousel (decided 2026-12-16, robot side built)

The carousel teaches one specific tip from the official documentation (`docs/content-direction.md`); the full
pipeline, contracts and tests are in `docs/carousel-engine.md`. It works **without AI**: the tip comes from the
catalogue (`tips`), the script from the templates (`carousel_templates`), and Claude is an optional helper for the
script (`post_settings.tip_script_claude`, off). The draft is 7 slides: `cover`, `problem`, `why`, `fix`,
`before_after` (code before and after), `doc`, `question`, plus a publication title and a short body (hook line +
hashtags). It is stored in `posts.carousel` (version 1) with `posts.format = 'carousel'` and `posts.tip_id`.

Settings (`post_settings`): `carousel_script` (`tip` by default; `story` keeps the metaphor carousel),
`tip_script_claude` (off), `stackoverflow_enabled` (on), `stackoverflow_window_days` (365), `stackoverflow_page_size`
(30), `repo_problems_enabled` (off: repository access is undecided). Text rules: `post_rules.applies_to` says which
drafts each rule checks; the tip post uses `hook`, `one_idea_length`, `hashtags` and `no_links` (it has no question
or lesson in the text, the image says it).

Content focus per profile: `content_focus` holds presets (seed: `under_the_hood`, low level + AI + some programming);
a profile points at one with `perfis.content_focus_id`. Topics in the focus win over other topics; tips with more focus
terms win ties. The owner's profile is not set by the migration (it would need personal data); run once:
`update public.perfis set content_focus_id = 'under_the_hood' where id = '<owner profile id>';`

Optional profile field read by the robot: `perfil_estruturado.trabalho_manual` (list of strings, what the person
still does by hand). The site's editor does not have it yet; without it, only the achievements are scanned.

Adding a tip, a documentation source, a phrase or changing wording or a limit is a row change, no deploy.

## Storage and cache

Bucket `post-images`, public read (the URL has a random part and the image carries only the topic title, no contact
data), PNG and PDF (carousels), 20 MB. Each image is written once (`upsert: false`) under
`<profile id>/<post id>-<uuid>.png` with `Cache-Control: max-age=31536000`; a new image gets a new name. The site
shows it with `next/image` (resized to WebP/AVIF, `minimumCacheTTL` one year, fixed aspect ratio, lazy in the list).
"Baixar imagem" uses Supabase's `?download=<name>` so the browser saves the file.

## Turning it on

1. Apply the migration (CI does it on deploy).
2. `update post_settings set daily_drafts_enabled = true;` drafts start on the next robot run.
3. Optional: add a credit card to the Vercel team's AI Gateway, run `npm run image-cost-test` in `web/`, pick a
   model and `update image_settings set source = 'ai', model_id = '...';`.
