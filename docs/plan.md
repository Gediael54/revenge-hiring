# Plan: everything requested, in order

Status: proposed (2026-12-16). This is the single queue of the project. Each step becomes a GitHub issue (existing
issue numbers in brackets); the architecture behind steps 5-11 is in `docs/architecture.md`.

Owner of every step: Claude, with the decisions marked **Decision** taken by Gediael first.

## What was asked (sources: sessions of 2026-12-15 and 2026-12-16, issues #1-#28)

| Request | Where it lands |
|---|---|
| Deterministic match: "if the job meets the rules it comes in, otherwise it does not"; AI out of the decision | Step 2 |
| Rules in the database, editable without a deploy; tests as the specification; 100% coverage | Steps 1, 2, 5 |
| Code entirely in English ("frente" too) | Steps 1, 11 |
| Broader frentes | Step 1 (done: 18 tracks) |
| Profile mapping engine: an interview chat, a raw-data box that organizes and keeps adding, and the job page using it to build the resume | Step 4 |
| One profile per account; "Perfis" gives way to "Publicações do LinkedIn" | Step 3 |
| LinkedIn posts about topics of the profile's area, with AI-generated images, following LinkedIn's best practices, one a day | Step 6 |
| Modular monolith, Python backend, Next.js as BFF | Steps 5, 7-11 |
| Captured jobs: only the previous day, sources returning 0, sample check | Step 12 (#19, #20, #21) |
| Old jobs must not pile up; sidebar layout | Done on 2026-12-15 (archiving after 21/90 days) |
| Tokens, login and environments | Step 13 (#1, #3, #4, #5, #6, #9) |

## Step 1 - Finish phase 1: track rules in the database [#22]

Branch `phase-1-track-rules`. Done: tables and seed, robot engine and site reading them, integration tests on both
sides with the same cases, YAML/JSON removed.

- [x] Web coverage at 100% (lines, branches, functions; `web/vitest.config.ts` thresholds, checked by CI)
- [x] Admin screen to edit tracks, rules, neighbors and promotions (2026-12-28): `/regras`, over `GET`/`PUT
      /rules/tracks` and `POST /rules/tracks/check` (what is wrong with a draft, and which of the person's newest jobs
      it would move to another track). Administrators are the accounts with `"role": "admin"` in `app_metadata`; the
      whole set is saved in one transaction by `save_track_rules`, under RLS
- [x] Admin screen to edit technologies and areas (2026-12-28): `/tecnologias`, over `GET`/`PUT /rules/catalog` and
      `POST /rules/catalog/check` (which of the newest jobs would change area, or where a technology would be found or
      missed); saved in one transaction by `save_catalog`, same administrators. The groups (`catalog_track_groups`) are
      not edited there: their names are values stored in `vagas.frente`
- [x] Technologies and areas as tables (`catalog_*`, `technology_*`): backend and robot read them, YAML removed
- [x] The site reads the technology tables too (`web/lib/technologies.ts`; `tecnologias.json` and its generator removed)
- [x] Pull request, CI green, merge, deploy

## Step 2 - Match decision without AI (aderente / não aderente) [#18, #24]

Measured on 2026-12-16 over 1,744 jobs already decided by Claude, using only the track rule:

| Profile | Agreement | Engine says yes, Claude no | Engine says no, Claude yes |
|---|---|---|---|
| Profile B | 91% | 12 | 62 |
| Profile C | 80% | 10 | 101 |
| Gediael | 77% | 84 | 6 |

Why they differ:
1. **"Funções correlatas".** Profile C asks for data analysis/engineering/BI "and related roles"; Claude accepted
   101 AI, ML and data science jobs that the track rule refuses. **Decision:** which tracks are related to which
   (stored as `track_neighbors`, so it is data, not code).
2. **Eliminatory rules the engine skips without a structured profile.** Most of Gediael's 84: hybrid outside the
   accepted city, must live abroad, affirmative job for another group, pre-sales, BI area the person does not want.
   Profile C has no structured profile, so every job went to Claude.
3. **Rule gaps.** "Data Center Engineer" falls into BI through the generic "data" rule; "Analista Financeiro -
   Power BI" counts as a tech role.

Tasks:
- [x] Seed the neighbors (1): `closeness` 'serves' or 'related' (2026-12-16); default data <-> AI related tracks
      in `20261217120000_related_tracks_default.sql`, **pending the owner's confirmation**
- [x] Decide the neighbors (1) with the owner (2026-12-21): data <-> AI related (kept); only the job's main track
      makes it related (a side "| IA" does not); "Arquitetura" means data architecture (data architect titles are
      Engenharia de Dados, other architects no longer serve data profiles). "Backend related to data" was approved,
      measured and dropped with the owner: Profile B 91% -> 80%, Profile C 90% -> 72%. Result: Profile B 91%, Profile C 89% -> 90%,
      Gediael 86% (`20261221100000_track_decisions.sql`)
- [x] The engine decides for every profile, with or without a structured profile, behind `ai.decision`
      (2026-12-16): track rule + eliminatory rules (closed, abroad, work mode, salary, unwanted title and track);
      skill overlap rules a job out only with a structured profile
- [x] Missing eliminatory rules (decided 2026-12-21): `city` (on-site/hybrid job in a place outside
      `perfis.cidades_aceitas`; empty = rule off; the interview asks for the list) and `affirmative` (job reserved
      for a group not in `perfis.grupos_afirmativos`, optional and self-declared; "preferencialmente" reserves
      nothing). Patterns are data: `affirmative_groups`, `match_settings`
      (`20261221110000_city_and_affirmative_rules.sql`); 71 reserved titles among 3,268 production jobs, no false
      positive. Until each person declares their groups, the 18 exclusive jobs Claude accepted count as
      disagreements (Gediael 86% -> 85%, Profile C 90% -> 89%)
- [x] Then (decided 2026-12-21): `ai.triage`/`ai.enrichment` false (the engines decide and read the fields; Claude
      writes only the resume and "Sobre Mim"); `scripts/redecide_jobs.py --only-new` re-decides only the jobs
      still in status "Nova" (dry run on production: 251 of 1,705 leave Nova)
- [x] Each rule named (`match_rule`, `match_score` stored per job); the reason shown is the first rule the job fails
- [x] `scripts/compare_with_claude.py`: agreement per profile and the disagreements grouped by rule; `--rules-json`
      to measure rules not yet deployed
- [x] Run in CI as a report: step in `.github/workflows/robo.yml` writes the agreement table to the run summary
      (first names and counts only; never fails the run; says so while production lacks the track tables)
- [x] Disagreement report against production: [research/match-disagreements-2026-12-17.md](research/match-disagreements-2026-12-17.md)
      (Profile C 80% -> 89% with the related tracks; Profile B 91%, Gediael 86%)
- [ ] Review the disagreements with Gediael; each accepted case becomes a unit test
- [ ] Target: every disagreement either fixed or accepted as the engine being right; then `ai.triage: false` and
      `ai.enrichment: false`, and re-decide the stored jobs with the engine (status and reason)

## Step 3 - One profile per account, "Perfis" replaced by "Publicações do LinkedIn"

Decided on 2026-12-16: each account has exactly one profile, created at sign-up and edited in "Meu perfil"; the
profiles list, the profile selector and "new profile" leave the site; the menu entry becomes "Publicações do
LinkedIn" (step 6). Gediael, Profile B and Profile C keep their accounts and data.

- [x] Migration: `perfis.dono` unique (check first that no account has two profiles)
  (`20261217100000_one_profile_per_account.sql`: stops with the list of accounts if any has two profiles; trigger
  `account_profile` on `auth.users` creates the profile with the account, paused until "Meu perfil" is filled;
  accounts without a profile get one; signed-in people can only read and edit theirs, not create or delete)
- [x] Site: remove /perfis list, profile selector and "novo perfil"; "Meu perfil" opens the account's profile
  (`/perfil` and `/perfil/base`; "Adicionar vaga" has no profile choice; branch `feature/one-profile-per-account`)
- [x] Robot unchanged (it already loops over active profiles); `scripts/importar_perfil.py` fills the account's
  profile instead of creating one
- [x] Apply the migration in production (`supabase db push` on deploy) and check Gediael, Profile B and Profile C have one
  profile each before it runs (checked 2026-12-18: 3 profiles, one per account)

## Step 4 - Profile mapping engine (interview, raw data, resume per job) [#14, #15, #16, #17]

Raw text is organized into stories without AI (#14; since 2026-12-21 in the API, `api/app/modules/profiles`);
the interview below maps the rest of the profile (#15) and the job page uses it (#16, #17).

How it works (deterministic, the same principle as the match):
1. **Profile map**: what the engine needs to know: roles wanted, work mode, salary, city; for each experience:
   company, period, stack; for each story: context, action, result, number, technologies.
2. **Question engine**: walks the map and the gaps, and asks one question at a time, most valuable first
   (missing roles > experience without stories > story without number > technology the jobs ask for that the base
   lacks, from the collected jobs).
3. **Interview chat** (Minha base): shows the question, takes the answer, sends it through the organizer, shows
   what was added; "paste anything" stays as the raw-data box; everything is added, never overwritten, and the
   original text is kept (`profile_entries`).
4. **Job page**: "Você tem história com Kafka?" for the job's missing terms (#16), and the resume assembled from
   the stories in XYZ form with the job's words (#17).

**Decided (2026-12-17):** the interview runs without AI: fixed questions per gap, answers parsed by rules. Branch
`feature/profile-interview`.

- [x] Profile map and question engine with unit tests (each gap -> question): `web/lib/interview.ts` (`findGaps`,
  `buildQuestions`, `profileMap`, `answerQuestion`); the wording, priority, map label and on/off of each gap are rows
  of `interview_questions` (`20261217140000_interview_questions.sql`, read by every signed-in user), not code.
  Order: roles (10) > work mode (15) > first experience (20) > experience without stories (30) > story without
  number (40) > technology the collected jobs ask for (50, from the newest 300 matching jobs) > experience role (60)
  and period (70) > story context (80), result (90), technologies (100) > city (110) > minimum salary (120).
  Roles, work mode, salary and city are read here; story and experience answers go through `organizar.ts`
  (`[#id campo]` marks, `destino` for an experience). Added, never overwritten; "não tenho" (a short negative
  answer) marks the gap dismissed in the entry's report and it is not asked again
- [x] Interview chat screen + e2e test: `components/Interview.tsx` on top of Minha base (one question, "Responder",
  "Pular", the last 3 exchanges with what each added, the map as chips); the raw-text box stays below as
  "Colar qualquer coisa"; each answer is kept as typed in `profile_entries` with its question
  (`e2e/interview.spec.ts`)
- [x] Job page questions (#16): "Você tem história com <termo>?" for each dictionary technology the job names and the
  base lacks, with the same component, server action and rules (`jobQuestions`)
- [x] Resume from stories (#17): `web/lib/resumeFromStories.ts`, the site's twin of `src/vagas/engines/resume.py`
  (XYZ bullets with the job's technologies as tags and in its wording, ranked by how many they name; skills with
  the job's first; nothing the base lacks). It returns the robot's `Curriculo` shape and is saved as the job's
  `curriculo_editado`, so the existing editor (`EditorCurriculo`) and PDF (`CurriculoPdf`) show and print it.
  Button "Montar currículo das minhas histórias" on the job page (asks before replacing an edited resume)
- [x] The old question list of #15 (`relatorio.perguntas`), no longer shown, removed (2026-12-28)
- [x] One resume engine for the site and the robot (2026-12-22); the engines moved to the Python modules (step 8)
- [x] The robot writes the resume and "Sobre Mim" without Claude (2026-12-23), also for text-only profiles; "Sobre Mim"
      rewritten in `app.modules.resumes.about` (first person, from the person's summary and achievements). Claude is left
      with jobs in another language than the profile and with descriptions too short (`ai.fallback`, docs/engines.md)
- [x] An English version of the profile's lines, so jobs in English need no Claude either (2026-12-28): each line is
      translated once and stored (`profile_translations`), with rules that refuse a changed number or technology
      (docs/engines.md)
- [x] The person sees and corrects the translated lines (2026-12-28): "Meu perfil" > "Ver traduções"
      (`/perfil/traducoes`, `GET` and `PUT /resumes/translations`). The robot only adds missing lines, so a correction
      is never replaced; one with other numbers or technologies is saved with a warning

## Step 5 - Backend skeleton [#23]

FastAPI in `api/`, auth with the Supabase JWT, health check, CI with ruff, mypy strict and 100% coverage, deploy.
Built on branch `feature/backend-skeleton` (2026-12-17); layout, auth and the deploy decision are in
`docs/architecture.md`, "Backend skeleton".

- [x] `api/` package: `app/main.py`, `shared/` (settings, Supabase JWT dependency), empty modules with an import
      boundary test
- [x] `GET /health` (no auth) and `GET /me` (user id from the token); tests at 100% lines and branches
- [x] CI job `api`: ruff, ruff format, mypy --strict, pytest at 100%
- [x] **Decision:** deploy as a second Vercel project (`revenge-hiring-api`, root `api/`); Vercel Services
      revisited at step 9
- [x] Production signs user tokens with ES256 (checked 2026-12-17): the API verifies them against the
      project's JWKS; HS256 only with `SUPABASE_JWT_SECRET`, which production does not set
- [ ] Owner: create the Vercel project, its `SUPABASE_URL` env (no secret), the `VERCEL_API_PROJECT_ID` secret
      and `VERCEL_TOKEN` (#1)
- [ ] Add the deploy step (written in `docs/architecture.md`), pull request, merge, `/health` live

## Step 6 - LinkedIn posts, one a day, with AI images (new `content` module)

Analysis:
- **Topics from data we already have.** The collected jobs say which technologies and themes the market asks for in
  the profile's tracks this week; the profile says what the person has done. Topic = something in demand that the
  person has a story about (deterministic pick, no repeats within 30 days).
- **Text by Claude, in the person's voice,** from the chosen story; this is content, not a match decision, so AI is
  acceptable here. **Decision:** confirm.
- **Image by an image model.** Claude does not generate images. Recommended: the Vercel AI Gateway, which the
  project already has (OIDC token, no new account or key), so the model can change without code changes. One
  image a day per person is about 30 a month; at $0.02-0.05 an image that is $0.60-1.50 a month per person.
  The text on the image (title, number) is rendered by us over the AI illustration, so it is exact and cheap.
  **Decision:** model, after a test with the same 5 prompts on 3 models.
- **Best practices as rules in a table** (`post_rules`), checked before a draft is shown, so they can be tuned
  without a deploy. Starting set, to be confirmed against LinkedIn's own guidance and the person's results: a hook
  in the first two lines (before "ver mais"); one idea per post; short paragraphs; a concrete number or lesson;
  ending with a question; 3-5 hashtags; no external link in the body; square or portrait image; publish on
  weekdays in the morning.
- **One a day per person**: each morning a draft is created and shown in "Publicações do LinkedIn".
  **Decided on 2026-12-16:** each person publishes by hand (copy the text, download the image); no LinkedIn API.
- Measure: likes, comments and views typed in or imported, to adjust topics and rules.

Built on branch `feature/posts-engine` (2026-12-16), details in `docs/posts.md`; cost test blocked, see
`docs/research/image-cost-test.md`.

- [x] `posts` and `post_rules` tables, topic picker with tests
- [x] Draft generation (text + image), daily schedule (behind `post_settings.daily_drafts_enabled`, off)
- [ ] Image model: run the 3-model cost test (needs a credit card on the Vercel AI Gateway), then
      `image_settings.source = 'ai'`; until then the image background is drawn by code
- [x] Image storage and cache: each image is generated once and stored (Supabase Storage), served from the CDN
      with a long immutable cache (`Cache-Control: public, max-age=31536000, immutable`, a new file name when it
      changes) and through `next/image` (resized, WebP/AVIF, lazy below the fold, fixed size so nothing jumps); the
      list shows thumbnails, the full image only on the draft
- [x] "Publicações" screen: list (history) and the post with copy/download and "Por que este tema" chips
- [x] Edit and approve on the screen; measure likes, comments and views (branch `feature/posts-edit-approve`):
      text edited on a draft with the post rules checked live and on save (TypeScript port of `rules.py`, both run
      on the same rows and the same cases in `tests/fixtures/post_rules/cases.json`); statuses draft -> approved ->
      published or rejected along `post_transitions` (rows), owner only (column grants + RLS + trigger); numbers
      typed in per day in `post_metrics` (history), shown on the post and as the latest in the list
- [ ] Import the numbers instead of typing them (LinkedIn export or API), then use them to rank topics and tune rules
- [x] Carousel format (branch `feature/posts-carousel`): a story in 6-8 slides with a metaphor, script by Claude
      checked by `carousel_rules`, slides drawn by code (or AI with a fixed style), PDF for LinkedIn's document post;
      off until `post_settings.carousel_weekdays` lists a day
- [x] Tip carousel, robot side (branch `feature/tip-script`): Problem/Tip/Script contracts, Stack Overflow + jobs +
      profile problem sources, 11 seed tips from official docs, template script with Claude optional and template
      fallback (stored as `draft`), story coherence checks in `tip_rules`, content focus per profile
- [x] Tip carousel, site side: style select, renderers per `scene_id`, image re-check (`image_checks`), editable title
- [ ] Problems from the person's repositories (access decision open; stub in place)
- [ ] Link the owner's profile to the `under_the_hood` focus (one update, see `docs/posts.md`)
- [ ] Video from the same script (Shorts/Reels): **not now** (decided 2026-12-16), documented in `docs/video.md`

## Steps 7-11 - Architecture phases [#24-#28]

7. matching + rules modules (step 2's engine moves here) [#24]
   - [x] `rules` module (2026-12-18): text helpers, catalog and track rules in `api/app/modules/rules`, strict types,
         100% tests; the robot imports them (`-e ./api` in `requirements.txt`) and its copies are deleted
   - [x] `matching` module (2026-12-18): `decide()` with its named rules in `api/app/modules/matching`, the job
         fields in `jobs` (`JobPosting`, `extract_fields`, `job_skills`) and the structured profile in `profiles`
         (`ProfileView`, `normalize`, `terms`, `match_skills`); the robot reaches them through
         `src/vagas/engines/adapters.py`. Checked on the 2,481 production jobs: the old and the new engine agree
         on every decision, score, rule, reason and extracted field
8. profiles module (step 4's engine in Python; TypeScript engines deleted) [#25]. One PR per engine, each checked
   against what the TypeScript engine gives for every input the site's tests use (a parity fixture recorded
   before the port, in `api/tests/fixtures/`), plus the production profiles locally (read only, not committed)
   - [x] `profiles.base` (2026-12-21): `perfil.ts` (full shape, story line, text the robot reads, reading an old
         text-only profile); 131 fixture cases and the 3 production profiles give the same output
   - [x] `profiles.organizer` + `rules.TechDictionary` (2026-12-21): `organizar.ts` and `buildTechDictionary`;
         342 fixture cases and the one text pasted in production give the same output. The report has English
         fields (`stories`, `not_understood`...); the site maps them when it calls the API
   - [x] `profiles.document` (2026-12-21): `documento.ts` (a whole resume into the profile); 20 fixture cases
         and the resume pasted in production give the same output
   - [x] `profiles.interview` (2026-12-21): `interview.ts` (gaps, questions, answers); 134 fixture cases, and
         the gaps, job demand and questions of the 3 production profiles (200 jobs each) are the same
   - [x] `resumes.stories` (2026-12-21): `resumeFromStories.ts`, ported as it is; 12 fixture cases and 300
         production resumes (3 profiles x 100 jobs) are the same
   - [x] The resume engine chooses by weighted coverage (2026-12-22, `resumes/coverage.py`), reads the
         catalog's terms inside the person's own items ("GitLab CI/CD" shows CI/CD), keeps those items whole
         and never copies the job's level into the subtitle. In 360 production jobs (3 profiles) it lists
         94-98% of what the job asks and the base has, above both old engines in every profile
   - [x] (2026-12-22) One resume engine with the robot's `resume.py` (what is left there serves
         "Sobre Mim", which moves in step 10)
   - [x] API routes (2026-12-21, owner: "a ideia é bff", "nada do front ter regra de negócio"): the API reads and
         writes Supabase as the user (`app.shared.db`: PostgREST with the public key + the user's token, RLS
         applies; `SUPABASE_ANON_KEY` set in the API's Vercel env). `POST /profiles/raw-text`,
         `GET /profiles/interview?scope=base|job:<id>`, `POST /profiles/interview/answers`,
         `POST /resumes/from-stories`: limits, messages, which engine reads a text and what is saved are there
   - [x] The site calls these routes (2026-12-21): `web/lib/api.ts` sends the person's token to `API_URL` (set in
         the site's Vercel env) and shows the API's message; the server actions and page loaders only pass input
         along. The CI e2e starts the API (`pip install -e "api[serve]"`, uvicorn) against the local Supabase.
         Deleted: `organizar.ts`, `documento.ts`, `interview.ts`, `resumeFromStories.ts` and their tests;
         `tecnologiasEm` moved to `web/lib/technologies.ts` (the job list's "Frente" and tech chips use it)
   - [x] The job list's track and tech chips moved to the API in step 9 (below)
9. jobs module + site as BFF [#26]
   - [x] The job list's labels as data (2026-12-21): tables `job_label_rules` (level, work mode, contract,
         benefit, platform patterns), `salary_bands`, `job_list_settings`, seeded with the site's lists;
         `jobs.ListingRules` reads them. Same labels as the site for the 3,268 production jobs and 487 calls of
         the site's tests (`api/tests/fixtures/job_listing_parity.json`). The tech chips are
         `profiles.technologies_in` (same on all 3,268)
   - [x] `GET /jobs?q=` and `GET /jobs/{id}` (2026-12-21): the account's jobs (as the user, RLS) with their
         labels, the filters' options and the last run; the search box goes to the database's full-text search
         (`jobs.search_query`, same as the site's `databaseQuery` on 31 inputs). The track is the match engine's
         `rules.job_track` (the site's copy disagreed on 44 of 3,268 jobs, e.g. "Analista de Ciência de Dados"
         shown as Backend). The site's list and job page call them; `lib/tracks.ts`, `jobFields.ts`,
         `beneficios.ts`, `dbSearch.ts`, `technologies.ts` and the label helpers of `lib/vagas.ts` deleted.
         Migration `20261221160000_work_mode_order.sql` keeps the work mode options in the order the site showed
   - [x] `PATCH /jobs/{id}` (2026-12-21): status (the database's `vagas_status_check` says which are valid),
         notes (cut at `job_list_settings.max_notes_chars`) and the edited resume (`resumes.complete` +
         `drop_empty`; null restores the robot's). The site's actions only pass them; `statusValido` deleted
   - [x] "Meu perfil" (2026-12-22): `GET /profiles/me` (the profile, its sections always complete, and the form's
         options), `PUT /profiles/me` (the form as typed; limits and messages in `profiles/form.py`) and
         `POST /profiles/text` (the text the robot reads, for the preview). The site's text format, normalization
         and form validation are deleted; `lib/perfil.ts` keeps the shapes and the live preview of a story's line
   - [x] Jobs added by hand and career sites (2026-12-23): `/job-requests` (`jobs`) and `/career-sites`
         (`collection`), GET, POST and DELETE; both screens read and write through them. The words that say a page
         lists jobs are the table `career_page_signs`; the guard against internal addresses now also checks what
         the host resolves to and every redirect. `lib/careerSites.ts`, `formulario.ts`, `github.ts` deleted
   - [x] The resume and Minha base's texts (2026-12-28): `GET /jobs/{id}` answers the resumes with every field filled
         and no placeholder ("[PREENCHER]"), `PATCH /jobs/{id}` answers the resume as it was stored;
         `GET /profiles/entries` and `DELETE /profiles/entries/{id}`. `normalizar` and the placeholder rule deleted from
         `lib/curriculo.ts`, which keeps how the PDF is drawn (titles, glyphs, blank lines left out while typing)
   - [x] Filtering, sorting, counting and paging the list in the API (2026-12-23): `GET /jobs` takes the search, the
         filters, the order and `limit`, and answers the first 50 jobs, the total, the jobs of each status and every
         filter's options with their counts (`jobs/filters.py`, `jobs/search.py`; same answers as the site's old
         code on 3,000 random queries over 700 jobs). The robot stores each job's labels in `job_labels` at the end of
         every run, with the version of the rules that wrote them; the API computes them itself when the version is
         not the current one, so a rule change shows at once, only slower until the next run. With 3,000 jobs in the
         local database: 0.1 s and 69 KB a request (0.5 s without stored labels; it was 3.5 MB). The browser asks
         through `web/app/api/jobs`. `lib/busca.ts` and the filters of `lib/vagas.ts` deleted
   - [x] The search box reads plain sentences ("python remoto sem estágio no itaú", 2026-12-23): `jobs/sentence.py`,
         with the words in the table `search_words`. Level, work mode and contract are matched by the job's labels, not
         by its text; every other word is searched for. The site's unused `lib/naturalQuery.ts` deleted
10. collection, resumes and content modules [#27]
   - [x] The robot runs from the backend (2026-12-28), one PR per slice: sources, filter and web search
         (`collection`), triage, reading, engines and translations (`enrichment`), post drafts
         (`content.drafting`) and the daily run itself (`app.robot`). `src/vagas` deleted. Each slice was
         compared with the old code on production data, writing nothing: same requests, rows and texts
11. English everywhere: tables and columns renamed by migrations (`vagas.frente`, `perfis`, ...) [#28]
   - [x] `career_sites`, `robot_runs`, `job_requests` and `profile_entries` (2026-12-28)
   - [x] `profiles` (was `perfis`), with its columns (2026-12-29); the keys inside `structured` are stored data and stay
   - [ ] `jobs` (was `vagas`), and `perfil_id` in `posts` and `profile_translations`
   - [ ] Last migration: drop the views with the old names, once the API, the site and the robot are live

## Step 12 - Reliable collection [#19, #20, #21, #11, #13]

Only the previous day's jobs; sources returning 0 without an error raise an alert; sample check of what the source
shows against what arrived; slow layout sweep; React key warning.

Built on branch `feature/reliable-collection` (2026-12-17), code in `api/app/modules/collection/daily.py`, thresholds in the
table `collection_settings` (migration `20261217110000_reliable_collection.sql`):

- Window [#20]: each source keeps the jobs published since its last good run (`source_runs`) minus
  `window_overlap_hours`; `window_fallback_days` (1) when it never ran; never older than `window_max_days` (7). A date
  without a time counts for the whole day. Jobs without a date (IBM, career pages, web search, InHire/Workday before
  the detail) count from the first time the robot saw them (`job_sightings`); the first read of a source new to the
  robot is its backlog: recorded, never kept.
- Alerts [#19]: a configured source (or career page) with fewer than `min_jobs_per_source` jobs and no error becomes
  a GitHub Actions warning, a "Alertas da coleta" section of the run summary, a `source_runs.alert` and, for career
  pages, the status on "Sites de carreira". Errors are listed there too.
- Sample check [#21]: `sample_sites_per_run` sites (daily rotation) of the sources read are read again on their own;
  `sample_jobs_per_site` jobs some profile would search for (fixed sample by link hash) must have arrived (collected
  now or already stored). Below `sample_min_coverage_pct` it alerts; every check goes to `sample_checks`.

## Step 13 - Configuration and security [#1, #3, #4, #5, #6, #9, #7]

VERCEL_TOKEN so CI deploys by itself (2026-12-18: the repository secret exists but is **empty**, so the deploy job
fails after the migrations and the site is published by hand; owner: create a token at vercel.com/account/tokens and
`gh secret set VERCEL_TOKEN`, then check `VERCEL_API_PROJECT_ID` the same way); Google login; own SMTP; dedicated GitHub and Supabase tokens; preview
environment per pull request; complete the production profile (resume uploaded in Minha base).

## Decisions needed before starting

1. Related tracks for "funções correlatas" (step 2)
2. ~~Interview with or without Claude phrasing questions (step 4)~~ decided 2026-12-17: without Claude
3. Posts: AI text confirmed; image model after the 3-model test (step 6)
