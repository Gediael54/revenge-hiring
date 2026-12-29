# Deterministic engines

The engines do, without any LLM, what the Claude calls do today: extract the job fields, decide whether the job
matches the profile, assemble a job-tailored resume and write the "Sobre Mim" text. They return the same dict as
the Claude path (`app.modules.enrichment.SCHEMA`), so the robot (`app.robot`) and `app.modules.resumes.pdf` work unchanged.
AI becomes optional per step through `config/fontes.yaml`.

Since 2026-12-18 the rules and the match decision live in the backend's modules (`api/app/modules`, see
`docs/architecture.md`); the robot (`app.modules.enrichment`) reaches them through `engines.py` and hands the writing to
`app.modules.resumes`.

| Where | Entry point | What it does |
|---|---|---|
| `api/app/modules/jobs` | `extract_fields(job, catalog)`, `job_skills(job, catalog)` | job fields; skills the job asks for |
| `api/app/modules/matching` | `decide(job, profile, catalog, settings)` | 0–100 score, eliminatory rules, the rule that decided |
| `api/app/modules/profiles` | `normalize`, `terms`, `match_skills(job_skills, profile)` | structured profile helpers, have/missing |
| `api/app/modules/rules` | `Catalog.from_rows`, `install`, `active_catalog`, `TrackRules`, `Doc`, `Vocabulary` | catalog and vocabulary (tables `catalog_*`, `technology_*`), tracks, accent-free term matching |
| `api/app/modules/enrichment/engines.py` | `posting(job)`, `decide(job, profile)` | `JobAd` and `SearchProfile` to the modules' types |
| `api/app/robot/store.py` | `RobotStore.catalog()` | the catalog tables, read once per run and installed (`rules.install`) |
| `api/app/modules/resumes` | `build_resume_from_stories(...)`, `write_about_me(...)` | resume content (`enrichment` `RESUME_SCHEMA` shape); "Sobre Mim", ≤ 900 chars |
| `api/app/modules/enrichment/engines.py` | `build_resume(...)`, `write_about_me(...)`, `skill_match(...)` | the robot's job handed to them; have/missing |
| `api/app/modules/enrichment/engines.py` | `enrich_without_ai(job, profile)` | everything together; raises `MissingBase` |

Everything is pure and deterministic: no network, no randomness; `today` can be passed for reproducible years.
Values shown on screen ("Remoto", "Não informado", the reason, the resume and "Sobre Mim") are in Portuguese
because they are user-facing; the code is in English.

## Switching AI on and off per step

```yaml
ai:
  triage: true       # false: score_job decides what goes on to the full analysis (no Haiku call)
  enrichment: true   # false: fields and match decision come from the engines
  about_me: true     # false: "Sobre Mim" assembled from the profile
  resume: true       # false: resume assembled from the structured profile
  fallback: true     # Claude writes both parts when the engines cannot (below); false: never
engines:
  match_threshold: 25
```

These are the defaults of the code. The repository's `config/fontes.yaml` sets `decision`, `triage`, `enrichment`
(2026-12-21), `about_me` and `resume` (2026-12-23) to `false`: the engines do everything and Claude writes only the
fallback. Combinations:

| enrichment | about_me / resume | Claude calls per job |
|---|---|---|
| true | both true | one full call (today) |
| true | one or both false | one call without those parts (`enriquecer(..., skip=...)`); the engines fill them |
| false | one or both true | none for non-matching jobs; for matching jobs (and manual requests) one short call that writes only those parts (`write_parts`) |
| false | both false | none |

**Fallback** (`needs_claude`): the engines cannot tailor to a job they know nothing about, nor write in a language the
profile is not in. For a matching job with a description under 600 characters, or in another language while a line of the
profile has no translation, Claude writes the resume and "Sobre Mim" (`write_parts`; it opens the page of a short one).
How many jobs come with a short description is not stored.

**Translations** (`api/app/modules/enrichment/translations.py`, table `profile_translations`): at the start of a run, Claude translates the
profile's lines that have no translation yet (Portuguese <-> English), one call per profile, not per job; a line that
changes is translated again, the others are kept. `profiles.faithful` refuses a translation with another number or
another technology name; a refused line is asked again once, then in the next run. `profiles.translate` gives the whole
profile in the other language or nothing, so a resume is never half in each. Names, companies, institutions, contacts and
technology tags are not translated. The person corrects any line in "Meu perfil" > "Ver traduções"; the robot only adds
the missing ones. The site's "Montar currículo das minhas histórias" uses the same lines. Measured on
2026-12-28 (production, read only): 105 lines of the 3 profiles, all accepted, about 15 s per profile; 891 of the 2,872
matching jobs stored (31%) are in another language than the profile.

If `write_parts` fails, the engines' version is kept (logged as a warning). The engines write from `SearchProfile.base`: the
structured profile, or the profile's text read by rules (`profiles.from_text`). Only a profile with neither takes the
full Claude path. The match decision still tells the two apart: skill overlap rules a job out only with a structured
profile. Triage with `triage: false` works for every profile.

`python -m app.robot --dry-run --profile perfil.json` reads a structured profile from a `.json` file (same shape as
`perfis.perfil_estruturado`), so the engines can be tried without the database.

## Extractor rules

- **tipo**: the source's own `modalidade` wins, except a "remote" job whose text asks for office days (Híbrido).
  Otherwise text cues, in order: hybrid ("híbrido", "2x por semana", "3 days a week"), "não é remoto" (Presencial),
  remote ("100% remoto", "remote-first", "home office"), on-site ("presencial", "on-site"), then the location
  field. Nothing stated → `"Não informado"` (the Claude path always picks one of the three).
- **senioridade**: title words (Jr/Júnior, Pl/Pleno, Sr/Sênior/Senior, Staff/Lead/Principal/Especialista,
  Estágio/Intern) and roman numerals I/II/III/IV; several levels are joined ("Pleno/Sênior"). Then the source's
  field, an explicit "Nível: X" in the text, and the years asked ("5+ anos" → Sênior, 3–4 → Pleno, less → Júnior).
- **salario**: the first currency amount or range (R$, US$, USD, BRL, €, "$" = BRL in Portuguese jobs), "k"/"mil",
  and the period (mês/ano/hora). Lines about benefits ("auxílio de R$ 150") are skipped; "a combinar" →
  "Não informado". For the eliminatory check: BRL only, the range's ceiling, yearly ÷ 12, no period and ≥ 60,000
  → yearly, hourly ignored.
- **contrato**: CLT (also "efetivo"), PJ ("pessoa jurídica", "contractor"), Cooperado, Estágio; several →
  "CLT ou PJ".
- **plano_saude**: "Sim" when health insurance is mentioned, "Não" only when the job says it has none.
- **atividades / requisitos / beneficios**: the description is split by section headers in PT and EN
  (Responsabilidades, O que você vai fazer, Requisitos, Qualificações, Diferenciais, Benefícios, What you'll do,
  Requirements, Nice to have, Benefits, …), including headers written inline in one-line descriptions.
  Nice-to-haves go after "Diferenciais:" in requisitos. Without headers: requirement-like sentences
  ("experiência com", "knowledge of", "anos de") vs. the first four other sentences. Each field ≤ 900 characters,
  cut at item boundaries. An application deadline is appended to atividades ("Prazo de inscrição: …").
- **idioma**: Portuguese vs. English stopword counts (ties → pt).
- **frente**: the title's catalog family (+5) plus keywords that belong to only one track; "Misto" when nothing
  matches or a second track scores ≥ 3 and ≥ 60% of the first. Areas map to tracks: backend, plataforma, arquitetura
  → Backend; dados, analytics, BI, ciência de dados → Engenharia de Dados; ia_agentes_llm → Agentes de IA.
- **vaga_aberta**: false when the text says the job is closed ("vaga encerrada", "no longer accepting
  applications").
- **job_skills**: catalog keywords plus a generic detector (acronyms like SQL/ETL/AWS, CamelCase names like
  PostgreSQL/FastAPI, `.NET`/`C#`/`Node.js`, capitalized names after a list separator or connector, versions
  "Java 17", product suffixes "dbt Cloud"/"SQL Server"), in the job's own wording, without repeats (synonyms and
  versions collapse; the more precise wording wins). Order: title, requirements, activities, nice-to-haves;
  benefits and company sections are ignored; the company's name is never a skill. At most 25.

## Scoring rules

`score = overlap (≤ 60) + title family (≤ 40) − 50 if the title is in "Não quero"`, clamped to 0–100.

- overlap = 60 × (matched + 1) / (job terms + 2): job terms are catalog keywords and profile skills found in the
  title, requirements and activities; a job with no terms gets 30 (neutral).
- title family: same catalog area as the profile 40, same track 30, title not in the catalog 20, other 0. The
  profile's areas come from the catalog titles in "cargos" and in past job titles, plus the areas whose keywords
  the profile mentions most.
- "Não quero": short pieces (≤ 3 words, e.g. "front-end", "QA") match the title by words; long pieces match through
  the catalog titles they mention ("Analista de Dados/BI focado em dashboards"). A hit makes the job not matching.
- Eliminatory, only when the job states the fact: work mode outside `modalidades`; salary ceiling below
  `salario_minimo`; candidates must live or be authorized to work abroad ("US only", "must be based in the UK");
  job closed.
- Below `engines.match_threshold` (default 25, lenient on purpose) → not matching.

## Resume rules

The profile is a database of facts; the resume is a per-job selection of them. Nothing is invented.

One engine for the site and the robot: `build_resume_from_stories` (`api/app/modules/resumes/stories.py`).

- **Weights**: each technology the job asks weighs 3 in the title, 2 in the requirements, 1 in the activities. A
  text shows a technology when it names it, when it holds it ("GitLab CI/CD" shows CI/CD) or when a skill implies it.
- **Choice** (`resumes/coverage.py`): greedy weighted coverage. The line that adds the most weight not shown yet is
  picked next; a technology already shown counts 1/4, and a number breaks ties. Used for achievements (at most 5
  per experience), projects (4) and skill groups (4).
- **competencias**: the profile's groups with the person's own items kept whole ("Airflow (18 DAGs)"), the ones the
  job asks first, at most 8 per group; an item that is exactly the job's technology takes the job's wording. What
  only the achievements name goes under "Outras competências" when a group is free. Missing skills never appear.
- **experiencias**: experiences keep their order; the first bullets are the ones that show the most of the job.
- **subtitulo**: the area's label (neutral, never the job's level) + the 3 heaviest technologies the profile has.
- **resumo**: the profile summary (≤ 450 chars) + "Experiência prática com …" (the 5 heaviest).
- **contatos**: e-mail (`mailto:`), phone, city, LinkedIn/GitHub/portfolio (`https://` added when missing).
- **formacao / certificacoes / idiomas** verbatim (status in parentheses after the period); **projetos** ranked, at
  most 4, link appended.

### Achievements: strings or stories

`perfil_estruturado.experiencias[].conquistas[]` accepts either a plain string or a story object:

```json
{
  "contexto": "As tabelas fato levavam 12 h para carregar",
  "acao": "reescrevendo a carga incremental",
  "resultado": "Reduzi o SLA das tabelas fato",
  "metrica": "de 12 h para 11 min",
  "tecnologias": ["Python", "Polars", "Apache Airflow"]
}
```

All fields are strings except `tecnologias` (list of strings); any may be empty, but a story needs `resultado` or
`acao`. The earlier keys `x` (→ resultado), `y` (→ metrica) and `z` (→ acao) are accepted as aliases. Anything
containing `[PREENCHER]` is dropped (a field, or the whole string achievement).

`compose_story` builds one bullet (Google XYZ):
`"<resultado> <metrica>, <acao> com <tags>."` — e.g. for a data job
"Reduzi o SLA das tabelas fato de 12 h para 11 min, reescrevendo a carga incremental com Python, Polars e Airflow."
and for a job that asks only Python: "…, reescrevendo a carga incremental com Python."

- tags: up to 3 tags that match the job's skills, in the job's order and wording; none match → the first 2 tags;
  tags already written in the text are not repeated. Never a technology outside the tags.
- connector: "com"/"with"; "usando FastAPI" continues the list ("usando FastAPI, Docker e PostgreSQL"); an action
  that already has "com" gets ", usando …". Without `resultado`, the action leads and the measure goes in
  parentheses. Write `acao` as a gerund ("reescrevendo …") so the bullet reads "X, fazendo Z".
- `contexto` never goes into a bullet; it counts when the lines are chosen.
- plain strings keep their text; only a term that is a synonym of a job skill is swapped for the job's wording
  ("Golang" → "Go" when the job says Go). Versions and implied skills are never added.

### Have / missing (`competencias_vaga`)

A job skill is "have" when the profile's skills, achievements (text and tags), projects or certifications mention
it, a synonym (table `technology_synonyms`: Postgres/PostgreSQL, JS/JavaScript, Apache Airflow/Airflow, Golang/Go, k8s/Kubernetes,
MCP/Model Context Protocol, Claude/Anthropic Claude, …), the same skill without the version, or a skill that implies
it (table `technology_implications`: GitHub Actions/GitLab CI/Jenkins → CI/CD; PostgreSQL/MySQL/Oracle → SQL; PySpark → Spark; …).
The profile summary (`resumo`) is not used as evidence.

Every enriched job (Claude or engines) carries `competencias_vaga`: `[{"nome": str, "tem": bool}]`, the full list
of job skills in the job's wording and order. It is computed deterministically on every path (no LLM), from the
structured profile when there is one, else from the profile's free text. `app.robot.processing.job_row` sends it as the
`competencias_vaga` column (jsonb).

## "Sobre Mim" rules

`api/app/modules/resumes/about.py`. First person, in the profile's language or the translated profile's, ≤ 900 characters:

1. the start of the person's own summary: "Engenheira de dados, com …" → "Sou engenheira de dados, com …"; a summary
   already in the first person stays. Without one, "Atuo como <cargo> na empresa <empresa> e somo <N> anos …";
2. the two achievements that together show the most of the job (the resume's weighted coverage): "Na empresa X, reduzi
   … . Também migrei … ." A third-person line turns into the first person ("Reduziu" → "reduzi"); a line that is not
   about an action goes as "Entre as minhas entregas na empresa X: …";
3. up to 3 technologies the job asks and the base has that the text did not name yet;
4. "Quero levar essa experiência para a vaga de <título> na empresa <empresa>."

The job's area is never claimed as the person's.

Measured on 2026-12-23 on up to 200 stored jobs of each of the 3 profiles: of the technologies the job asks and the
person has, the engine's resume shows 98–100% (Claude's 93–98%); Claude's named 1.0 to 1.6 technologies per resume that
are not in the profile, the engine's none by construction.

## Known limits compared with the AI path

- **Translation is per line**: the lines are translated once, by Claude, without knowing the job (above).
- **No rewriting**: string achievements are kept verbatim; stories are composed by a template, so grammar depends on
  how the fields are written (`resultado` starting with a past-tense verb, `acao` as a gerund).
- **No reading between the lines**: skills are found by catalog keywords and surface patterns. Unusual tools in
  lowercase, skills described in prose ("experience moving data between systems") and implied requirements are
  missed; capitalized non-skill words in requirements can show up as "missing" skills.
- **No page fetching**: the Claude path opens the job page with WebFetch when the description is short; the engines
  only see what the source delivered, so short descriptions give "Não informado" fields and a neutral score.
- **Judgment**: the match decision is a keyword/title heuristic, lenient by design; borderline cases the AI would
  reason about (similar stacks, career changes, location nuances) are decided by the threshold.
- **Work mode** may be "Não informado" (the AI always picks one of the three).
- The `frente` enum has only four values; analytics, BI and data science count as "Engenharia de Dados".
