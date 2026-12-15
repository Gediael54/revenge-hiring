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
web/  (TypeScript, Next.js)          api/  (Python 3.12, FastAPI)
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
- **collection** runs from GitHub Actions on a schedule (`python -m api.modules.collection run`); the same
  code is reachable from the API for "add this job" requests.
- **Deploy:** both on Vercel. Next.js as today; FastAPI as Python functions (same project through Vercel
  Services, or a second project). Database migrations through the Supabase CLI in CI, as today.

## Why Python for the backend

The collectors (17 sources), the engines and their tests already exist in Python and are reused. Python has
the strongest libraries for scraping and for reading PDF/.docx files. FastAPI with Pydantic and mypy in strict
mode gives typed contracts. Go would be faster, but the bottleneck is the job sites, not our code, and a
rewrite would cost weeks without changing results.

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
