# vagas-dados-bot

Busca diária (08:00, horário de Brasília) de vagas **remotas** de **backend** (Python, Go, Java), **engenharia de
dados** (ETL, Airflow, SQL) e **agentes de IA** (AI Engineer, MCP, LLM em produção). O que é aderente fica em
`preferencias` no `config/fontes.yaml`: cargos, o que não quer, modalidade, salário mínimo e benefícios desejados.
Para cada vaga nova e aderente:

1. extrai os campos da aba **Vagas** (tipo, local, senioridade, atividades, requisitos, benefícios, origem, link);
2. escreve o **"Sobre Mim"** pronto para colar no formulário, no idioma da vaga;
3. gera um **currículo ATS em PDF** com os dados da aba **Meu Perfil** (regras em `prompts/criacao-curriculo-ats.md`),
   salva na pasta do Drive e põe o link na planilha;
4. insere as vagas do dia **no topo** da aba Vagas, com Status `Nova`, sem repetir links já cadastrados.

O resumo do dia (por fonte, portal direto x plataforma, Dados x Agentes) aparece na página da execução no GitHub
Actions, e os PDFs ficam também como artefato da execução por 7 dias.

## Fontes

| Fonte | Como | Arquivo |
|---|---|---|
| LinkedIn Vagas | páginas públicas `jobs-guest`, **sem login** (últimas 24h, geo Brasil) | `fontes/linkedin.py` |
| Gupy | busca pública do portal (`__NEXT_DATA__`) | `fontes/gupy.py` |
| Solides Vagas | busca pública `vagas.solides.com.br/vagas/<termo>` (payload do Next.js) | `fontes/solides.py` |
| InHire | API pública por empresa (`X-Tenant`): Deloitte, KPMG, Cielo, Hotmart, Loggi, Olist, Magalu, Dock, Sympla, Indicium, Zallpy… | `fontes/inhire.py` |
| Greenhouse | iFood, Stone, Inter, XP, BTG, C6, QuintoAndar, AB InBev, Databricks, VTEX, Agibank… | `fontes/ats.py` |
| Lever | CI&T, Neon, banco BV, Swile, Zippi | `fontes/ats.py` |
| Ashby | Nubank, Deel, Oscilar, Pyyne, Truelogic, DevSavant… | `fontes/ats.py` |
| SmartRecruiters | Bosch, Continental, Experian, A3Data | `fontes/ats.py` |
| Workday | Accenture, J&J, Global Payments, Santander, Natura, Salesforce, PwC | `fontes/ats.py` |
| Workable (widget) | Azumo, Netguru | `fontes/ats.py` |
| Gupy (página da empresa) | Itaú, PagBank, Stefanini, Sicredi, Ambev, Localiza, Raízen, Hapvida, Rede D'Or, Dasa, Unimed Nacional | `fontes/gupy.py` |
| Portais próprios com JSON | Mercado Livre e Microsoft (Eightfold), Amazon, Capgemini, IBM | `fontes/corporativos.py` |
| Páginas de carreira sem API (Onetopia, Implanta…) | o Claude abre a página e lista as vagas | `fontes/web.py` |
| Remotar, Nerdin, Quero Home, Indeed, Glassdoor, Catho, GeekHunter, ProgramaThor, Revelo, posts do LinkedIn, portais das consultorias | busca web feita pelo Claude | `fontes/web.py` |

Para incluir empresas, termos ou páginas, edite `config/fontes.yaml` (tokens de Greenhouse/Lever/Ashby,
tenants InHire, sites Workday, termos de busca, filtros de título e localização). Para descobrir o token de uma
empresa, abra a página de vagas dela: `job-boards.greenhouse.io/<token>`, `jobs.lever.co/<token>`,
`jobs.ashbyhq.com/<token>`, `<token>.inhire.app`, `<host>/<site>` no Workday.

Ao testar empresas novas, teste uma de cada vez: a Workable bloqueia o IP por 24h quando recebe muitas
consultas seguidas na busca dela. E confira a localização das vagas: o mesmo token pode ser de outra empresa
(ex.: `via` no Greenhouse é a Via de Nova York, não a Casas Bahia).

**Sobre o LinkedIn:** a coleta usa só o que o LinkedIn mostra a visitantes não logados, com pausas entre
requisições. Sua conta nunca é usada, então não há risco de bloqueio dela. Mesmo assim os Termos de Uso do
LinkedIn proíbem coleta automatizada, e o site às vezes devolve 429 para IPs de datacenter (como os do GitHub
Actions): nesses dias vêm menos vagas do LinkedIn, e as outras fontes seguem normalmente. Posts do feed exigem
login; eles entram só quando o Google os indexa, pela busca web do Claude.

## Como funciona o Claude aqui

O projeto chama o Claude Code em modo não interativo (`claude -p --json-schema ...`) usando a **sua assinatura**
(token de `claude setup-token`), sem chave de API. Uma chamada por vaga nova, mais duas de descoberta
(páginas de carreira e busca web). O limite por execução está em `max_vagas_por_execucao` (padrão 60), para não
consumir a cota da assinatura num dia com muitas vagas; as mais recentes vêm primeiro.

## Configuração (uma vez)

### 1. Token do Claude
Na sua máquina: `claude setup-token`. Copie o token e cadastre como secret `CLAUDE_CODE_OAUTH_TOKEN`.

### 2. Acesso ao Google (Sheets + Drive)
Conta de serviço **não** funciona para salvar PDF no seu Drive (não tem cota de armazenamento), então o projeto
usa OAuth com a sua conta:

1. No [Google Cloud Console](https://console.cloud.google.com/): crie um projeto, ative **Google Sheets API** e
   **Google Drive API**.
2. *APIs e serviços > Tela de consentimento OAuth*: tipo **Externo**, adicione seu e-mail como usuário de teste e
   depois clique em **Publicar app** (em produção). Se ficar em "Teste", o refresh token expira em 7 dias e a busca
   para de gravar na planilha.
3. *Credenciais > Criar credenciais > ID do cliente OAuth > App para computador*. Baixe o JSON.
4. Rode:
   ```bash
   pip install -r requirements.txt
   python scripts/autorizar_google.py ~/Downloads/client_secret_XXXX.json
   ```
   Autorize no navegador (o Google avisa que o app não é verificado: é o seu próprio app, pode seguir).
5. Cadastre os três valores impressos como secrets: `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GOOGLE_REFRESH_TOKEN`.

### 3. Variáveis do repositório
Em *Settings > Secrets and variables > Actions > Variables*:

| Variável | Valor |
|---|---|
| `PLANILHA_ID` | id da planilha "Vagas de Analista de Dados" |
| `PASTA_CURRICULOS_ID` | id da pasta "Currículos - Vagas Analista de Dados" |
| `CLAUDE_MODEL` | opcional; padrão `sonnet` |

### 4. Testar
*Actions > Busca diária de vagas > Run workflow*, com `max` = 2 para um teste curto.

## Rodar localmente

```bash
python -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
export PYTHONPATH=src

python -m vagas --so-coletar                    # lista o que as fontes trazem, sem Claude nem Google
python -m vagas --seco --perfil meu_perfil.md --max 3   # usa o Claude, grava PDFs e linhas em ./saida
python -m vagas                                  # completo (precisa das variáveis de ambiente acima)
pytest
```

Arquivos `perfil*.md` e `client_secret*.json` estão no `.gitignore`: seus dados pessoais ficam só na planilha.

## Avisos

- O GitHub desativa workflows agendados após 60 dias sem commits no repositório; se isso acontecer, reative em
  *Actions*.
- O cron do GitHub pode atrasar alguns minutos em horários de pico.
- Para regerar os currículos depois de mudar o Meu Perfil, rode `python -m vagas` normalmente: só vagas novas
  ganham PDF. A regeração das antigas ainda não existe neste projeto.
