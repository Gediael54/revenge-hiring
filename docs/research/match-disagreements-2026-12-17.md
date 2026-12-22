# Match disagreements, engine vs Claude (2026-12-17)

Step 2 of [docs/plan.md](../plan.md). Input for the owner's review: nothing was flipped (`ai.*` unchanged) and no
stored job was re-decided.

## How it was measured

- Jobs and profiles: production, **read only** (`scripts/compare_with_claude.py --jobs-env .env.producao`), every
  job Claude decided (no `match_rule` stored): 2,229 jobs over the 3 active profiles.
- Track rules: production does not have the track tables yet (steps 1 and 2 are not deployed there), so the rules
  were built by applying every migration up to `20261217120000_related_tracks_default.sql` to a throwaway Postgres
  and passed with `--rules-json`. Nothing was written to production.
- "Before" = those rules without any `related` neighbor pair; "after" = with the default related tracks (the pairs
  seeded in `20261216120000_match_rules.sql` plus the 4 added by `20261217120000_related_tracks_default.sql`).
- The 4 pairs added on 2026-12-17 (BI and analytics engineering jobs for AI profiles, AI jobs for analytics
  engineering profiles) change **no** number today: no active profile wants an AI track without already wanting the
  data tracks. The whole effect below comes from the AI -> data pairs.

## Agreement per profile

| Profile | Jobs | Agreement before | Agreement after | Engine yes, Claude no (before -> after) | Engine no, Claude yes (before -> after) |
|---|---|---|---|---|---|
| Profile B | 946 | 91% | 91% | 14 -> 14 | 75 -> 75 |
| Gediael | 529 | 86% | 86% | 30 -> 30 | 45 -> 45 |
| Profile C | 754 | 80% | 89% | 14 -> 37 | 139 -> 46 |

Profile C: the related tracks turn 93 "engine no, Claude yes" into agreements (45 data science/ML jobs, 36 AI jobs,
12 with both or with Backend) and add 23 "engine yes, Claude no" (group 2 below). Net: 80% -> 89%.

Wanted tracks the engine reads from the profiles: Profile B: Analytics Engineering, Análise de Dados e BI, Arquitetura,
Ciência de Dados e ML, Engenharia de Dados, IA e Agentes. Profile C: Analytics Engineering, Análise de Dados e BI,
Arquitetura, Engenharia de Dados. Gediael: none of his disagreements comes from the track rule.

## Disagreements after the related tracks, by rule

247 in all: 81 where the engine says yes and Claude no, 166 the other way.

### 1. `track`: engine no, Claude yes (121: Profile B 75, Profile C 46)

The job's track is not one the profile wants nor a neighbor of one; Claude accepted it as close enough.

- **Backend** (Profile B 51, Profile C 26, plus 5 with Backend and another track). Software engineering jobs with data or
  Python work; Claude calls them "correlata ao perfil de dados".
  - "Evergreen - FDE Brazil (Sr. Forward Deployed Engineer)" (Databricks)
  - "Engenheiro de Software - Sênior (Construção base de dados)" (V.tal)
  - "Analista de Sistemas Pleno" (Buckler Group)
  - "Pessoa Desenvolvedora RPA Sênior (Python) | Híbrido| Maringá ou Porto Alegre" (Zallpy Digital)
  - "Desenvolvedor(a) Sênior de Research e Dados de Mercado | Digital Equites" (BTG Pactual)
- **Outras áreas** (Profile B 14, Profile C 12). An exclusive "other" word in the title ("financeiro", "auxiliar",
  "pre-sales", "auditoria", "marketing") wins over the data or AI part.
  - "Analista de IA - Aplicada ao Mercado Financeiro" (KPMG)
  - "Analista Financeiro - Power BI" (Cushman & Wakefield)
  - "Pre-Sales Data and AI Architect" (Salesforce)
  - "Auxiliar em Tecnologia - ADI" (Grant Thornton Brasil)
  - "Consultor/Consultora Salesforce Marketing Cloud - Data Cloud" (Capgemini)
- **Produto e Agilidade, Suporte de TI, Segurança, ERP, DevOps** (Profile B 7, Profile C 6): one to three each, where the
  description is BI or data work.
  - "AI Implementation Lead" (Jobgether)
  - "Assistente Suporte TI - Power BI" (Vivo Vita)
  - "Analista de Segurança da Informação (Cyber & Dados) Sênior" (Itaú Unibanco)
  - "ORACLE ERP/EPM-ANALISTA DE SISTEMAS FUNCIONAL" (Stefanini Group)
  - "Cloud Analyst - AWS" (EY)

### 2. `related_track`: engine yes, Claude no (23: Profile C)

New with the related tracks. The title mentions AI as a second track ("| Atendimento IA", "(AI Driven)"), so the
job counts as near a data track, but the main work is backend, full stack, security, product or operations.

- "[Tecnologia] Desenvolvedor(a) Backend Sênior | Atendimento IA" (Contabilizei)
- "Senior Full-Stack Engineer (TypeScript/AI Automation) - Real Estate - LATAM" (truelogic)
- "Staff Platform Engineer | IA e Developer Experience" (Mottu)
- "Senior AI Security Engineer"
- "Assistente de CSC -  Monitoria de IA (Maringá/PR)" (Vitru Educação)

### 3. `match`: engine yes, Claude no (58: Profile B 14, Gediael 30, Profile C 14)

Every rule passed. Causes, from Claude's reasons:
- **Architecture is a wanted track** (Profile B and Profile C want "Arquiteto de Dados"), so any architect passes: software,
  security, cloud governance, solutions/pre-sales architects.
  - "Pessoa Arquiteta de Software Java SR" (Zallpy Digital)
  - "ARQUITETO DE SEGURANÇA DA INFORMAÇÃO" (Stefanini Group)
  - "Governance Architect - Senior Manager | Cloud Migration & Data Center Exit" (EY)
  - "Senior Solutions Architect, LATAM Public Sector" (GitLab)
- **Facts no rule checks yet**: affirmative job for another group, residence abroad, city of on-site work, closed
  ad (404).
  - "Data Engineer II - Vaga afirmativa para mulheres" (Bradesco)
  - "Data Engineer, Expert" (FCamara: residence in Portugal)
  - "Analista de dados e BI" (on site in Criciúma, São Paulo or Campinas)
  - "SAP iXp Intern - Planning and Analytics Specialist" (SAP: Vancouver)
- **Gediael, areas he does not want that the "Não quero" text does not catch**: BI and dashboards, product
  management, front-end heavy full stack, infrastructure, SAP ABAP, mainframe.
  - "Analytics Engineer (Power BI & SAP) - Remote Work" (BairesDev)
  - "Product Management Expert (f/m/d) for Cloud Services"
  - "Desenvolvedor/a ABAP/Fiori Senior"
  - "Data Center Engineer"
  - "Tutor(a) de Avaliação - ENGENHARIA DE SOFTWARE"

### 4. `work_mode`: engine no, Claude yes (34: Gediael)

The stored work mode (Claude's own extraction) is Híbrido or Presencial and Gediael accepts only Remoto; Claude's
verdict says the mode is not stated or remote. Either the stored mode or the verdict is wrong: worth a sample check.

- "Software Development Engineer II, Amazon 1P Lending" (Amazon)
- "Lead Engineer, Digital Front Door AI" (Johnson & Johnson)
- "Senior Deployed AI Engineer" (Artefact)
- "Anti-Fraud Spec III (Data Analytics Sr)" (Santander)
- "Engenharia (Cloud Azure) Sênior" (DBC Company)

### 5. `unwanted_title`: engine no, Claude yes (9: Gediael)

The title matches "Não quero" (data scientist doing statistical modeling, data/BI analyst doing dashboards); Claude
read the description as engineering work and accepted it.

- "Cientista de Dados Sênior - Projeto Internacional" (dti digital)
- "Analista de Dados Pleno - Recife" (Deloitte)
- "Engenheiro de Machine Learning - Remoto" (Inmetrics)
- "Data Analyst (Spark & SQL) - Remote Work" (BairesDev)
- "Senior Application AI Engineer and Data Scientist - Globalization E-Invoicing Unit" (SAP)

### 6. `unwanted_track`: engine no, Claude yes (2: Gediael)

- "Pessoa Engenheira de Analytics Sênior" (Jobgether)
- "Java Full-Stack Engineer (Applied AI/ML)" (latamcent)

## Questions for the owner

1. Related tracks: keep the default (data <-> AI, both directions)? It is what moves Profile C from 80% to 89%.
2. Should a track the title only mentions on the side ("Backend | Atendimento IA") make a job related? Counting
   only the title's main track for `related` would remove most of group 2.
3. Is Backend related to the data tracks? Claude says yes for 77 jobs (group 1), mostly software jobs with data
   work.
4. Should "Arquitetura" in a data profile mean only data architecture (group 3)?
5. New eliminatory rules: affirmative job for another group, residence abroad, on-site city.
