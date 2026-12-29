# Credentials: where each one lives and how to rotate it

The repository is public: so are its issues, pull requests, Actions logs, run summaries and artifacts. Nothing
about a person goes there (names, e-mails, resumes, jobs' reasons); the robot calls each profile by the start of its
id and uploads no artifact.

No credential is ever committed. `.env`, `.env.producao` and `web/.env*` (except `web/.env.exemplo`) are in
`.gitignore`. Values are never pasted into issues, pull requests, logs or chat.

## Inventory

| Name | What it is | Where it is stored | Who uses it |
|------|------------|--------------------|-------------|
| `SUPABASE_URL` | Production project URL (not secret, but kept with the others) | GitHub secret · Vercel env (`NEXT_PUBLIC_SUPABASE_URL`) · local `.env.producao` | robot, site, CI deploy, API (`revenge-hiring-api` Vercel env `SUPABASE_URL`, **to create**: the API fetches the public signing keys from it) |
| `SUPABASE_ANON_KEY` | Public key; every query with it goes through Row Level Security | Vercel env (`NEXT_PUBLIC_SUPABASE_ANON_KEY`) · local `.env.producao` | site (browser and server) |
| `SUPABASE_SERVICE_ROLE_KEY` | **Bypasses RLS.** Full database access | GitHub secret · local `.env.producao` | robot only (GitHub Actions). Never in the site or the browser |
| `SUPABASE_ACCESS_TOKEN` | Personal token of the Supabase CLI, used to apply migrations | GitHub secret | CI deploy job (`supabase db push`) |
| `SUPABASE_PROJECT_REF` | Project id for the CLI | GitHub secret · local `.env.producao` | CI deploy job |
| `VERCEL_TOKEN` | Token to deploy the site | GitHub secret (**missing**, issue #1) | CI deploy job |
| `VERCEL_ORG_ID`, `VERCEL_PROJECT_ID` | Which Vercel project to deploy | GitHub secrets · `web/.vercel/project.json` (local, ignored) | CI deploy job, manual deploys |
| `SUPABASE_JWT_SECRET` | Legacy HS256 secret. Production signs user tokens with an asymmetric key (ES256, public keys in `<SUPABASE_URL>/auth/v1/.well-known/jwks.json`), so production needs no secret | Local only: the local Supabase's throwaway secret, read by the CI integration job and API tests. **Never** in the Vercel env of `revenge-hiring-api` (it would make the API accept HS256 tokens) | API in local/CI only (`api/app/shared/auth.py`), integration tests |
| `VERCEL_API_PROJECT_ID` | Which Vercel project receives the API | GitHub secret (**to create**) | CI deploy job (step 5 of `docs/plan.md`) |
| `CLAUDE_CODE_OAUTH_TOKEN` | Claude subscription token for the robot's AI steps | GitHub secret | robot only. Never in the site |
| `ROBOT_GITHUB_TOKEN` | Lets the API start the robot for a job added by hand (with `ROBOT_REPOSITORY`; unset, the job waits for the daily run) | Vercel env of `revenge-hiring-api` | API (`app/modules/jobs/robot.py`) |
| `CLAUDE_MODEL`, `LLM_PARALELO` | Model name and parallel calls, read as `CLAUDE_PARALLEL` (not secret) | GitHub variables | robot |

Local development uses the local Supabase (`npx supabase start`); its keys come from
`npx supabase status -o env` and are throwaway. Copy `web/.env.exemplo` to `web/.env.local` and fill it with
those local values.

## Commands

```bash
# GitHub Actions secrets (the value is read from the prompt, not from the command line)
gh secret list
gh secret set VERCEL_TOKEN

# Vercel environment variables (web/: the site; api/: the API)
cd api && npx vercel env ls
npx vercel env add ROBOT_GITHUB_TOKEN production

# Local file with production values, for read-only checks from your machine
cp .env.producao.exemplo .env.producao   # then fill in; never commit it
```

## Rotation

| Credential | When | How |
|------------|------|-----|
| `SUPABASE_SERVICE_ROLE_KEY`, anon key | If leaked, or yearly | Supabase dashboard → Project Settings → API → roll the JWT secret / API keys; then update the GitHub secret, the Vercel env and `.env.producao`; redeploy the site |
| `SUPABASE_ACCESS_TOKEN` | If leaked; prefer a CI-only token (issue #6) | supabase.com/dashboard/account/tokens → revoke and create; `gh secret set SUPABASE_ACCESS_TOKEN` |
| `VERCEL_TOKEN` | If leaked, or when it expires | vercel.com/account/tokens → revoke and create with an expiry; `gh secret set VERCEL_TOKEN` |
| `CLAUDE_CODE_OAUTH_TOKEN` | When it expires or if leaked | `claude setup-token` on your machine; `gh secret set CLAUDE_CODE_OAUTH_TOKEN` |
| `ROBOT_GITHUB_TOKEN` (API) | When it expires | GitHub → Settings → Developer settings → fine-grained token with "Actions: write" on this repository only; `npx vercel env add ROBOT_GITHUB_TOKEN production` in `api/`; redeploy |

After any rotation: run the CI on `main` (it uses the GitHub secrets) and open the site (it uses the Vercel env).

## Rules

- The service role key and the Claude token exist only in GitHub Actions. The site works with the anon key and
  the logged-in user's session, so RLS always applies to what users do.
- A new credential gets a row in the inventory above in the same pull request that starts using it.
- Tokens are created with the smallest scope and an expiry date whenever the provider allows it.

## GitHub Actions minutes

The repository is private, so Actions minutes are counted (2,000 per month on the free plan). The default
spending limit is $0: when the minutes run out, workflows stop until the next month and nothing is charged.
Check usage at github.com/settings/billing. The daily robot run is most of the usage (about 30 to 110 minutes);
the CI skips documentation-only pushes and cancels a run when a newer push arrives.
