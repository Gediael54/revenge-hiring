# Architecture: target and migration plan

Status: proposed (2026-12-15). This document describes where the project is going and the order of the steps.
Each phase is a GitHub issue under the milestone "Delivery 5: Professional architecture".

## Principles

1. **English in code.** Identifiers, files, folders, comments, tests and commit messages are in English.
   Portuguese appears only in what the user reads (UI strings and data such as frente names).
2. **No hardcoded rules.** Frentes, technologies, areas, synonyms and match criteria live in database tables
   and are edited from an admin screen, without a deploy. The repository keeps only the seed migration.
3. **Deterministic decisions.** A job is brought to a profile when it meets every rule, and left out with the
   name of the first rule it fails. No AI in the decision path. Claude's past decisions are only a yardstick.
4. **Tests are the specification.** Every rule has unit tests; every module has integration tests against a
   local Supabase. Coverage is 100% on both sides and CI fails below it.
5. **Modular monolith.** One backend deployable, split into modules with explicit public interfaces. A module
   never reaches into another module's tables or internals.

## Target

```
web/  (TypeScript, Next.js)          api/app/  (Python 3.12, FastAPI)
  screens                               modules/
  BFF: server actions and route   ───►    rules/      frentes, technologies, areas (tables + cache)
  handlers that call the API with         profiles/   structured profile, raw text and resume import
  the user's Supabase token               jobs/       listing, search, filters, status
  no business rules                       matching/   rule pipeline: job + profile -> decision + reason
                                          collection/ sources (LinkedIn, Gupy, ATS…) and the daily run
                                          resumes/    tailored resume, "about me", PDF
                                        shared/     db access, auth (Supabase JWT), settings, logging
                                                  │
                                      Supabase (Postgres + RLS + auth)
```

- **web** renders and validates input; every read and write goes through the API (BFF style). The browser
  never talks to the API directly.
- **api** checks the Supabase JWT and queries as that user, so Row Level Security keeps applying.
- **collection** runs from GitHub Actions on a schedule (`python -m app.robot`); the same
  code is reachable from the API for "add this job" requests.
- **Deploy:** both on Vercel. Next.js as today; FastAPI as a second Vercel project (decided in phase 2, see
  "Backend skeleton" below). Database migrations through the Supabase CLI in CI, as today.

## Why Python for the backend

The collectors (17 sources), the engines and their tests already exist in Python and are reused. Python has
the strongest libraries for scraping and for reading PDF/.docx files. FastAPI with Pydantic and mypy in strict
mode gives typed contracts. Go would be faster, but the bottleneck is the job sites, not our code, and a
rewrite would cost weeks without changing results.

## Backend skeleton (phase 2, decided 2026-12-17)

### Layout

```
api/
  pyproject.toml        dependencies (pinned), ruff, mypy strict, pytest with --cov-fail-under=100
  app/
    main.py             ASGI entrypoint: `app = create_app()`; Vercel detects this file
    system.py           GET /health (no auth), GET /me (the caller's user id)
    shared/             settings.py (environment), auth.py (Supabase JWT dependency), jwks.py (key cache)
    robot/              the daily run and the post drafts, run by GitHub Actions
    modules/            collection, content, enrichment, jobs, matching, profiles, resumes, rules (filled by steps 7-10;
                        since 2026-12-18: rules = text helpers, catalog, track rules; jobs = JobPosting and
                        its fields; profiles = structured profile, ProfileView; matching = decide())
  tests/                pytest + Starlette TestClient; test_module_boundaries.py checks the import rules
```

The import package is `app` (FastAPI's convention and one of the entrypoints Vercel detects); `api/` is the
deployable. Module boundary, enforced by a test: a module imports another only as `app.modules.<name>` (its
public interface in `__init__`), never `app.modules.<name>.<internal>`; `app.shared` never imports a module.

The robot is `app.robot` (since 2026-12-28), next to the modules and not one of them: like `app.main`, it composes
them (collection, enrichment, matching, resumes, content), so it may use their internals, and nothing imports it (a
test checks). `store` is its database access with the service_role key; `gathering` reads the sources, `selection`
picks each profile's new jobs, `processing` analyses them, `report` writes the summary and `daily_run` puts the
steps in order. It needs the `collection` extra of `api/pyproject.toml`, which the deployed API does not install.

### Auth

`app.shared.auth.get_current_user` is a FastAPI dependency (`CurrentUser` type alias). It reads
`Authorization: Bearer <token>` and verifies it with PyJWT. The token header's `alg` picks the key, from a fixed
allow-list:

- **ES256 / RS256** (production: checked on 2026-12-17, the project signs user tokens with an EC P-256 key):
  the public key whose `kid` the header names, from the project's JWKS at
  `<SUPABASE_URL>/auth/v1/.well-known/jwks.json`. Each key is bound to its own algorithm, so a token cannot
  ask for a key to be used with another algorithm.
- **HS256** (the local Supabase in development and CI still signs with the legacy secret): only when
  `SUPABASE_JWT_SECRET` is set. Production does not set it, so there HS256 is refused, which also closes the
  "HS256 signed with the public key" confusion.
- Anything else, `none` included: refused.

Then audience `authenticated` (`SUPABASE_JWT_AUDIENCE`, default `authenticated`), with `exp`, `sub` and `aud`
required. A token that fails any check is a 401 with `WWW-Authenticate: Bearer`. The token is kept on the user
object so later database calls run as that user and RLS keeps applying. These are the same tokens
`tests/integracao` builds by hand. No CORS: the browser never calls the API, the site's server does.

JWKS cache (`app.shared.jwks.JwksCache`, one per process): fetched on the first asymmetric token, kept for
`SUPABASE_JWKS_TTL_SECONDS` (default 600, Supabase's own edge cache time), fetched again once when a token names
an unknown `kid` (key rotation; at most every 10 s, so made-up kids cannot flood Supabase), 3 s HTTP timeout.
If the JWKS cannot be fetched or read the answer is **503** (`Retry-After: 5`), not 401: the token was never
judged, and a 401 would tell the site to drop a session that may be valid. A failed fetch is not cached.

### Deploy: a second Vercel project, `revenge-hiring-api`, with root directory `api/`

Options weighed:
- **Vercel Services in the site's project.** One deployment for both, and the API could be private (reachable
  only through a binding from the site's server), which fits the BFF. But Services is in beta, and it needs the
  existing project's root directory moved from `web/` to the repository root with a root `vercel.json`: a change
  to the working site deploy for an API that serves nothing yet. Revisit at phase 5 (jobs + BFF, step 9 of `docs/plan.md`), when the site
  starts calling the API.
- **Python functions inside the site's project.** They would have to live under `web/`, mixing the two stacks.
- **Second project (chosen).** Independent of the site, zero configuration (FastAPI is detected from
  `app/main.py`, Python from `.python-version`), `api/.vercelignore` keeps tests out of the bundle. The API is
  public, but every endpoint other than `/health` requires a valid Supabase token.

What the owner creates (nothing exists yet, nothing was deployed):
1. **The Vercel project.** From the repository root, with the Vercel CLI logged in to the team of
   `revenge-hiring`: `npx vercel project add revenge-hiring-api`, then in the dashboard set
   Settings -> Build and Deployment -> Root Directory = `api`. (Or Add New -> Project -> import the repository ->
   Root Directory `api`; then turn off automatic Git deploys if CI should be the only publisher, as for the site.)
   Note its Project ID (Settings -> General).
2. **Its environment variable** `SUPABASE_URL` (Production and Preview): the production project URL, the same
   value as the site's `NEXT_PUBLIC_SUPABASE_URL`. It is public; no secret is needed, because user tokens are
   checked against the project's public keys (JWKS). After linking (`npx vercel link --cwd api`):
   `npx vercel env add SUPABASE_URL production --cwd api` (and `preview`). Do **not** set
   `SUPABASE_JWT_SECRET` there: it would make the API accept HS256 tokens signed with the legacy secret.
3. **GitHub secret** `VERCEL_API_PROJECT_ID` (`gh secret set VERCEL_API_PROJECT_ID`), and the `VERCEL_TOKEN`
   already pending for the site (issue #1). `VERCEL_ORG_ID` is shared with the site.
4. **Deploy step** in the `deploy` job of `.github/workflows/ci.yml`, after the site's, and `api` added to its
   `needs`:

```yaml
      - name: Publish the API on Vercel
        if: env.VERCEL_API_PROJECT_ID != ''
        env:
          VERCEL_API_PROJECT_ID: ${{ secrets.VERCEL_API_PROJECT_ID }}
        run: |
          export VERCEL_PROJECT_ID="$VERCEL_API_PROJECT_ID"
          vercel pull --yes --environment=production --token="$VERCEL_TOKEN"
          vercel build --prod --token="$VERCEL_TOKEN"
          vercel deploy --prebuilt --prod --token="$VERCEL_TOKEN"
          curl -fsS --retry 10 --retry-delay 6 --retry-all-errors https://revenge-hiring-api.vercel.app/health
```

Done when `GET https://revenge-hiring-api.vercel.app/health` answers `{"status":"ok"}` and `GET /me` with a
signed-in user's access token answers that user's id.

## Phases

| # | Phase | Done when |
|---|-------|-----------|
| 1 | **Rules in the database.** Tables for frentes (rules, neighbors, exclusive flag, generic rules), technologies (terms, forms, area) and areas; seed migration from today's YAML/JSON; read through a cached repository; admin screen to edit. YAML/JSON removed. | Robot and site read rules from the database; integration tests seed and read them; nothing rule-like left in `config/` or `web/lib/*.json` |
| 2 | **Backend skeleton.** `api/` with FastAPI, module layout, auth, settings, health check; CI with ruff, mypy strict and pytest at 100%; deploy to Vercel. | `GET /health` live; CI enforces coverage |
| 3 | **matching + rules modules.** Move the engines into `matching/` as a pipeline of named rules (frente, unwanted frente, work mode, salary, location, open, abroad). | Same decisions as today on the 1,000 jobs; 100% coverage |
| 4 | **profiles module.** Raw-text organizer and resume import (today in TypeScript) move to Python; the site's Minha base calls the API. | TypeScript engines deleted; e2e tests pass unchanged |
| 5 | **jobs module + BFF.** Listing, search and filters served by the API; the site screens call it. | No Supabase queries left in web/ outside auth |
| 6 | **collection + resumes modules.** Robot code moves into modules; GitHub Actions calls the module entry point. | Daily run green; old `src/vagas` removed |
| 7 | **English everywhere.** Rename what is left (tables and columns through migrations, UI code identifiers). | No Portuguese identifiers in code |

Each phase is delivered on its own pull request with tests, keeps the site working, and is deployed before the
next one starts.
