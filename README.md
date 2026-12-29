# Revenge Hiring

Busca diária de vagas para várias pessoas (perfis), com um **currículo ATS e um "Sobre Mim" feitos para cada vaga**,
e um site para acompanhar as candidaturas e editar o currículo antes de enviar.

```
                    08:00 todo dia (ou na hora, quando alguém adiciona uma vaga no site)
GitHub Actions ─────────────────────────────────────────────────────────────────────────┐
  robô (Python)                                                                         │
   1. lê os perfis ativos e os sites de carreira no Supabase                            │
   2. coleta vagas em ~20 fontes (LinkedIn sem login, Gupy, Solides, InHire, Greenhouse, │
      Lever, Ashby, SmartRecruiters, Workday, Workable, Eightfold, Amazon, Capgemini,   │
      IBM, páginas de carreira e busca web pelo Claude)                                 │
   3. filtra por perfil e descarta o que já está no banco (link e empresa+título)       │
   4. para cada vaga nova: Claude (assinatura, `claude -p`) decide se é aderente,       │
      extrai os campos, escreve o Sobre Mim e o conteúdo do currículo                   │
   5. grava no Supabase ────────────────────────────────────────────────┐               │
                                                                        ▼               │
Supabase (Postgres + Auth)  ◀──────────────  Site (Next.js na Vercel)                   │
  profiles, vagas, job_requests, career_sites, login por link no e-mail                  │
  execuções; RLS: cada usuário só vê o        vagas com filtros e status                │
  que é dele                                  editor de currículo com PDF ao vivo       │
                                              meu perfil, adicionar vaga, sites ────────┘
```

## O que o site faz

- **Vagas**: lista do seu perfil com busca e filtros (status, modalidade, frente, plano de saúde). Vagas que o robô
  achou fracas ficam em "Não aderente", com o motivo, e podem ser recuperadas.
- **Vaga**: atividades, requisitos, benefícios, salário, contrato; **Sobre Mim** com botão de copiar; **Candidatar**
  (abre a vaga, copia o Sobre Mim, baixa o PDF e marca "Candidatei"); notas.
- **Editor de currículo**: cada seção editável (resumo, competências, experiências e tópicos, projetos, formação,
  idiomas), com reordenação, pré-visualização do PDF ao vivo e **Baixar PDF**. A edição fica salva à parte;
  "Restaurar original" volta ao que o robô gerou. O PDF é gerado no navegador (coluna única, texto selecionável).
- **Meu perfil**: um por conta, criado pelo banco junto com a conta (começa pausado). Tem o "Meu Perfil", cargos, o
  que não quer, modalidades, salário mínimo, benefícios desejados, termos de busca extras e limite de vagas por dia.
- **Publicações do LinkedIn**: posts sobre temas da área do perfil, com imagens, um por dia.
- **Adicionar vaga**: cola link ou texto de uma vaga vista fora das fontes (post do LinkedIn, grupo). O site dispara
  o robô na hora.
- **Sites de carreira**: lista compartilhada de páginas "trabalhe conosco" que o Claude lê todo dia.

O robô **não se candidata sozinho**: portais pedem login, captcha e perguntas próprias, e o LinkedIn proíbe
candidatura automática. O botão Candidatar deixa tudo pronto para você enviar em um minuto.

## Configuração de produção (uma vez)

### Login nas CLIs (uma vez por máquina)

As CLIs do Supabase e da Vercel abrem o navegador para autorizar, e isso **exige um terminal interativo**.
Rode num terminal normal; não funciona pelo `!` do Claude Code (dá `LoginMissingTokenError`, "non-TTY"):

```bash
npx supabase@2 login     # abre o navegador; o acesso fica no chaveiro do sistema
npx vercel login
```

Nenhum token passa pelo chat nem vai para o Git.

### MCPs no Claude Code (opcional)

`.mcp.json` liga este projeto aos MCPs oficiais do **Supabase** (só leitura, preso ao projeto
`gudoyxletymnedeixxad`) e da **Vercel**. Na primeira vez que o Claude Code usar cada um, ele abre o navegador para
você autorizar (OAuth), sem token no chat. Para deixar o Supabase escrever (criar tabela, rodar SQL), troque
`read_only=true` por `read_only=false` em `.mcp.json`; mudança de banco continua indo por migração no Git.

### 1. Supabase

Projeto de produção: **revenge-hiring** (ref `gudoyxletymnedeixxad`, us-east-1), criado pelo painel.

```bash
npx supabase@2 projects list                                 # confere o login e mostra o ref
npx supabase@2 link --project-ref gudoyxletymnedeixxad       # liga esta pasta ao projeto
npx supabase@2 db push --dry-run                             # mostra o que vai ser aplicado
npx supabase@2 db push                                       # cria tabelas, RLS e permissões
```

Chaves sem copiar e colar: o comando abaixo grava URL, `anon` e `service_role` em `.env.producao` (no
`.gitignore`, permissão 600) e os secrets do robô vão para o GitHub direto do arquivo:

```bash
npx supabase@2 projects api-keys --project-ref gudoyxletymnedeixxad -o json   # anon e service_role
set -a; . ./.env.producao; set +a
printf '%s' "$SUPABASE_URL"              | gh secret set SUPABASE_URL
printf '%s' "$SUPABASE_SERVICE_ROLE_KEY" | gh secret set SUPABASE_SERVICE_ROLE_KEY
printf '%s' "$SUPABASE_PROJECT_REF"      | gh secret set SUPABASE_PROJECT_REF
```

No painel, em *Authentication*:
- *Sign In / Providers → Email*: desligue **Allow new users to sign up**. Só entra quem for convidado, porque o
  robô roda na assinatura do Claude de quem administra.
- *URL Configuration*: **Site URL** = endereço do site na Vercel; em **Redirect URLs** inclua `https://<site>/**`.
- *Users → Invite user*: convide cada pessoa pelo e-mail (ou use o script de importação abaixo, que cria o usuário).
- *Emails → SMTP Settings*: o e-mail padrão do Supabase só entrega para membros da organização e tem limite baixo
  por hora. Para outras pessoas receberem o link de acesso, configure um SMTP próprio (Resend, Brevo ou o
  Gmail com senha de app).

Essas três configurações de login também estão em `supabase/config.toml`, bloco `[remotes.producao]`, e podem ser
aplicadas com `npx supabase@2 config push` (mostra a diferença e pede confirmação).

Importar quem já usava a planilha do Gemini (preenche o perfil da conta e traz as vagas, mantendo os status):
```bash
set -a; . ./.env.producao; set +a
python scripts/importar_perfil.py --email ana@exemplo.com --nome Ana --xlsx "Vagas de Analista de Dados.xlsx"
python scripts/importar_perfil.py --email eu@exemplo.com --nome Gediael --perfil perfil-gediael.md
```

### 2. Vercel
```bash
npx vercel login
cd web && npx vercel link        # projeto "revenge-hiring", Root Directory = web
```
Variáveis do projeto (Production): `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY` e `API_URL`.
Para disparar o robô na hora em que alguém adiciona uma vaga, no projeto da **API**:
`ROBOT_REPOSITORY=Gediael54/revenge-hiring` e `ROBOT_GITHUB_TOKEN` (token *fine-grained* só deste repositório,
permissão **Actions: Read and write**).

### 3. GitHub (Settings → Secrets and variables → Actions)
| Secret | Para quê |
|---|---|
| `CLAUDE_CODE_OAUTH_TOKEN` | robô: saída de `claude setup-token` (assinatura, sem chave de API) |
| `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` | robô: grava as vagas (a service_role nunca vai para o site) |
| `SUPABASE_ACCESS_TOKEN`, `SUPABASE_PROJECT_REF`, `SUPABASE_DB_PASSWORD` | CI/CD: aplica as migrações |
| `VERCEL_TOKEN`, `VERCEL_ORG_ID`, `VERCEL_PROJECT_ID` | CI/CD: publica o site (`web/.vercel/project.json` tem os ids) |

Variáveis opcionais: `CLAUDE_MODEL` (padrão `sonnet`), `LLM_PARALELO` (padrão 4; o robô a lê como `CLAUDE_PARALLEL`).

## CI/CD

`.github/workflows/ci.yml`, em todo push e pull request:
1. **API e robô**: ruff, mypy strict e testes com 100% de cobertura.
2. **Site**: lint, TypeScript, testes (Vitest) com limites de cobertura, build.
3. **Integração**: sobe o Supabase no próprio runner, testa as permissões do banco (RLS) e roda o site de ponta a
   ponta no navegador (Playwright: login pelo link do e-mail, editar currículo, baixar PDF, status, perfil, pedido,
   site de carreira).
4. **Deploy** (só na `main` e só se tudo passar): `supabase db push` e publicação na Vercel.

`.github/workflows/robo.yml`: a busca diária às 08:00 e o modo "só pedidos" disparado pelo site.

## Desenvolvimento local

```bash
npx supabase start            # Postgres, Auth, e-mails de teste em http://127.0.0.1:54324
python -m venv .venv && .venv/bin/pip install -e "./api[collection,dev]"
cd web && npm ci && cp .env.exemplo .env.local && npm run dev
```

| Comando | O quê |
|---|---|
| `cd api && pytest` | testes da API e do robô, com 100% de cobertura |
| `pytest` | permissões do banco (`tests/integracao`; precisam do Supabase local) |
| `python -m app.robot --collect-only` | só coleta e filtra, sem Claude; do banco só lê o catálogo |
| `python -m app.robot --dry-run --profile perfil.md --max 3` | grava os PDFs em `./saida` e nada no banco (exemplo de perfil: `api/tests/fixtures/perfil_exemplo.md`) |
| `cd web && npm run test:cobertura` | testes do site |
| `cd web && npm run e2e` | navegador de ponta a ponta (semeie antes com `web/e2e/semear.sql`) |

## Fontes e filtros

Fontes fixas em `config/fontes.yaml` (empresas por sistema de recrutamento, termos, filtros padrão). O filtro rápido
pelo título só tira o que claramente não é da área (estágio, vendas, banco de talentos…); o resto fica com o Claude,
que segue a regra "na dúvida, é aderente". Cada perfil pode trocar as listas de palavras no site.

Avisos:
- **LinkedIn**: só páginas públicas, sem login; às vezes devolve 429 para IPs do GitHub. Os termos do LinkedIn
  proíbem coleta automatizada; a sua conta nunca é usada.
- **Workable**: não teste muitas empresas de uma vez; ela bloqueia o IP por 24h.
- **Minutos do GitHub Actions**: repositório privado tem 2.000 min/mês grátis. Cada vaga é uma chamada ao Claude;
  ajuste o "Vagas por dia" de cada perfil, ou torne o repositório público (o código não tem dados pessoais).
- O GitHub desativa agendamentos após 60 dias sem commits; reative em *Actions* se acontecer.
