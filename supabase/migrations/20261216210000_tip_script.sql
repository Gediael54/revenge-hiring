-- Tip carousels (docs/carousel-engine.md, stages 2-5): a problem, the documented fix and a 7-slide script, made
-- without AI (Claude is optional). Everything that tunes it is data, changed without a deploy:
--   doc_sources          allow-list of official documentation base URLs per technology, and its Stack Overflow tag
--   tips                 the seed catalogue of tips, each from an official documentation page
--   carousel_templates   Portuguese wording per slide kind (+ publication title and the post's hook), slots {feature}...
--   tip_rules            the checks that the whole carousel makes sense (arc, one subject, terms, before/after...)
--   problem_phrases      phrases that mark manual or repeated work in jobs, profiles and Stack Overflow titles
--   content_focus        what a profile's posts are about (perfis.content_focus_id points at one)
--   post_settings        which script a carousel uses, Claude on/off, Stack Overflow and repository switches
--   post_rules.applies_to  which drafts each text rule checks (the tip post is a hook line and hashtags)
--   posts.tip_id         which tip a post used (a profile does not get the same tip twice while others are left)
-- The image re-check table (image_checks) belongs to the site side and is not created here.

-- ---------------------------------------------------------------- official documentation, per technology
-- technology is compared by the robot's skill key (Apache Airflow = airflow, Postgres = postgresql, Claude =
-- "anthropic claude"). A tip or a Claude proposal whose doc_url is not under one of base_urls is refused.
create table public.doc_sources (
  technology        text primary key check (length(trim(technology)) > 0),
  label             text not null check (length(trim(label)) > 0),       -- as captions write it ("Python")
  base_urls         text[] not null check (cardinality(base_urls) > 0 and base_urls::text !~ 'http://'),
  stackoverflow_tag text not null default '',                              -- '' = no Stack Overflow search
  active            boolean not null default true
);

insert into public.doc_sources (technology, label, base_urls, stackoverflow_tag) values
  ('python', 'Python', '{https://docs.python.org/3/,https://tenacity.readthedocs.io/en/latest/}', 'python'),
  ('airflow', 'Airflow', '{https://airflow.apache.org/docs/}', 'airflow'),
  ('postgresql', 'PostgreSQL', '{https://www.postgresql.org/docs/}', 'postgresql'),
  ('git', 'Git', '{https://git-scm.com/docs/}', 'git'),
  ('docker', 'Docker', '{https://docs.docker.com/}', 'docker'),
  ('bash', 'Bash', '{https://www.gnu.org/software/bash/manual/}', 'bash'),
  ('linux', 'Linux', '{https://man7.org/linux/man-pages/}', 'linux'),
  ('claude', 'Claude', '{https://platform.claude.com/docs/,https://docs.claude.com/}', 'claude');

-- ---------------------------------------------------------------- the catalogue of tips
-- Portuguese pieces fill the templates: pain is an infinitive ("pare de {pain}"), symptom/why are sentences, fix is
-- one short sentence. feature_code must appear in `after`; keywords match Problems (title words or tags) and also
-- let a topic find the tip ("llm" finds the Claude tip). Every doc_url was opened on 2026-12-16.
create table public.tips (
  id           text primary key check (id ~ '^[a-z][a-z0-9-]*$'),
  technology   text not null references public.doc_sources (technology),
  feature      text not null check (length(trim(feature)) > 0),
  feature_code text not null check (length(trim(feature_code)) > 0),
  doc_url      text not null check (doc_url ~ '^https://'),
  doc_section  text not null check (length(trim(doc_section)) > 0),
  pain         text not null,
  symptom      text not null,
  why          text not null,
  fix          text not null,
  before       text not null,
  after        text not null,
  language     text not null,
  terms        jsonb not null default '[]'::jsonb check (jsonb_typeof(terms) = 'array'),   -- [{"label", "term"}]
  hashtags     text[] not null default '{}',
  keywords     text[] not null default '{}',
  style_hint   text not null default 'sistema' check (style_hint in ('sistema', 'isometrico', 'rabisco', 'diagrama')),
  active       boolean not null default true,
  check (position(feature_code in after) > 0 and before <> after)
);

insert into public.tips (id, technology, feature, feature_code, doc_url, doc_section, pain, symptom, why, fix,
                         before, after, language, terms, hashtags, keywords) values
('python-tenacity-retry', 'python', '@retry do tenacity', '@retry',
 'https://tenacity.readthedocs.io/en/latest/#waiting-before-retrying', 'Waiting before retrying',
 'escrever laço de nova tentativa na mão',
 'Cada chamada instável ganha seu próprio for, try/except, sleep e contador.',
 'O laço feito à mão erra a espera, esquece o limite e engole o erro original.',
 'Vira um decorador: quantas vezes tentar e quanto esperar.',
$c$for tentativa in range(5):
    try:
        resposta = buscar_vagas()
        break
    except ConnectionError:
        time.sleep(2 ** tentativa)
else:
    raise RuntimeError("falhou 5 vezes")$c$,
$c$@retry(stop=stop_after_attempt(5),
       wait=wait_exponential(multiplier=1, max=30),
       retry=retry_if_exception_type(ConnectionError),
       reraise=True)
def buscar_vagas():
    ...$c$,
 'python',
 '[{"label": "Quantas vezes", "term": "stop_after_attempt"}, {"label": "Espera crescente", "term": "wait_exponential"}]',
 '{python,tenacity,boaspraticas}',
 '{retry,retries,retrying,backoff,tenacity,transient,connectionerror,timeout,nova tentativa}'),

('airflow-pools', 'airflow', 'pools do Airflow', 'pool=',
 'https://airflow.apache.org/docs/apache-airflow/stable/administration-and-deployment/pools.html', 'Pools',
 'limitar na mão quantas tarefas usam o banco',
 'Várias DAGs disparam juntas e derrubam o banco de origem com conexões demais.',
 'Um limite dentro de cada DAG não enxerga as outras; o banco recebe a soma de todas.',
 'Um limite só, com N vagas, para todas as DAGs.',
$c$with DAG("carga_vendas", max_active_tasks=4):
    extrair = PythonOperator(
        task_id="extrair",
        python_callable=extrair_vendas,
    )
# e outras 9 DAGs, cada uma com o seu limite$c$,
$c$# airflow pools set banco_origem 4 "Banco de origem"
extrair = PythonOperator(
    task_id="extrair",
    python_callable=extrair_vendas,
    pool="banco_origem",
)$c$,
 'python',
 '[{"label": "Limite por DAG", "term": "max_active_tasks"}, {"label": "Pool compartilhado", "term": "banco_origem"}]',
 '{airflow,engenhariadedados,dataengineering}',
 '{pool,pools,concurrency,parallelism,queued,slots,max_active_tasks,connections,too many connections}'),

('python-functools-cache', 'python', 'functools.cache', 'functools.cache',
 'https://docs.python.org/3/library/functools.html#functools.cache', 'functools.cache',
 'guardar resultados num dicionário feito à mão',
 'Toda função cara ganha um dicionário global e um if para ver se já calculou.',
 'O dicionário caseiro se repete em cada função e mistura cache com regra de negócio.',
 'Um decorador guarda o resultado por argumento, sem mudar a função.',
$c$_taxas = {}

def taxa(moeda):
    if moeda not in _taxas:
        _taxas[moeda] = buscar_taxa(moeda)
    return _taxas[moeda]$c$,
$c$@functools.cache
def taxa(moeda):
    return buscar_taxa(moeda)$c$,
 'python',
 '[{"label": "Guarda por argumento", "term": "functools.cache"}]',
 '{python,cache,boaspraticas}',
 '{cache,caching,memoize,memoization,lru_cache,lru cache}'),

('python-itertools-batched', 'python', 'itertools.batched', 'itertools.batched',
 'https://docs.python.org/3/library/itertools.html#itertools.batched', 'itertools.batched',
 'fatiar listas em lotes com índice na mão',
 'Cada envio em lote repete o range com passo, o fatiamento e o cuidado com o último lote.',
 'Conta de índice feita à mão erra o último lote e se repete em todo lugar.',
 'Desde o Python 3.12, uma chamada entrega os lotes prontos.',
$c$for i in range(0, len(ids), 500):
    lote = ids[i:i + 500]
    enviar(lote)$c$,
$c$for lote in itertools.batched(ids, 500):
    enviar(lote)$c$,
 'python',
 '[{"label": "Lotes de 500", "term": "batched"}]',
 '{python,itertools,boaspraticas}',
 '{chunk,chunks,batch,batches,batching,split list,lote,lotes}'),

('python-subprocess-check', 'python', 'check=True do subprocess.run', 'check=True',
 'https://docs.python.org/3/library/subprocess.html#subprocess.run', 'subprocess.run',
 'conferir o returncode de cada comando na mão',
 'Cada comando externo vem seguido de um if que olha o returncode.',
 'Basta esquecer um if para o script seguir em frente depois de uma falha.',
 'Comando com falha levanta CalledProcessError na hora.',
$c$r = subprocess.run(["pg_dump", "-f", "dump.sql", banco])
if r.returncode != 0:
    raise RuntimeError("pg_dump falhou")$c$,
$c$subprocess.run(["pg_dump", "-f", "dump.sql", banco],
               check=True)$c$,
 'python',
 '[{"label": "Falha vira exceção", "term": "check=True"}]',
 '{python,automacao,boaspraticas}',
 '{subprocess,returncode,exit code,calledprocesserror}'),

('postgresql-on-conflict', 'postgresql', 'INSERT ... ON CONFLICT', 'ON CONFLICT',
 'https://www.postgresql.org/docs/current/sql-insert.html#SQL-ON-CONFLICT', 'ON CONFLICT Clause',
 'consultar antes de inserir para não duplicar',
 'Toda carga faz um SELECT, decide entre INSERT e UPDATE e ainda assim duplica.',
 'Duas execuções ao mesmo tempo passam pelo SELECT e gravam a mesma linha duas vezes.',
 'O índice único decide, numa instrução só.',
$c$SELECT 1 FROM vagas WHERE url = $1;
-- não achou:
INSERT INTO vagas (url, titulo) VALUES ($1, $2);
-- achou:
UPDATE vagas SET titulo = $2 WHERE url = $1;$c$,
$c$INSERT INTO vagas (url, titulo) VALUES ($1, $2)
ON CONFLICT (url)
DO UPDATE SET titulo = EXCLUDED.titulo;$c$,
 'sql',
 '[{"label": "Linha que tentou entrar", "term": "EXCLUDED"}]',
 '{postgresql,sql,engenhariadedados}',
 '{upsert,on conflict,duplicate key,unique constraint,insert or update,reprocessamento}'),

('git-bisect-run', 'git', 'git bisect run', 'git bisect run',
 'https://git-scm.com/docs/git-bisect#_bisect_run', 'Bisect run',
 'testar commit por commit para achar onde quebrou',
 'O teste quebrou e alguém faz checkout de commit em commit até achar o culpado.',
 'Na mão é um commit por vez; a busca binária testa cerca de 10 em 1.000 commits.',
 'Um script julga cada commit e o Git acha o primeiro ruim.',
$c$git checkout a1b2c3d && pytest
git checkout e4f5a6b && pytest
git checkout c7d8e9f && pytest
# ... até achar o commit que quebrou$c$,
$c$git bisect start HEAD v1.4.0
git bisect run pytest -x
git bisect reset$c$,
 'bash',
 '[{"label": "Último bom", "term": "v1.4.0"}, {"label": "Juiz de cada commit", "term": "pytest -x"}]',
 '{git,debugging,boaspraticas}',
 '{bisect,regression,which commit,git bisect,first bad commit}'),

('docker-multi-stage', 'docker', 'build multi-stage', 'COPY --from=',
 'https://docs.docker.com/build/building/multi-stage/', 'Use multi-stage builds',
 'entregar a imagem com o compilador dentro',
 'A imagem de produção leva compilador, cache e código-fonte só porque o build precisou.',
 'Tudo que fica na imagem pesa no download e é mais coisa exposta em produção.',
 'Compila num estágio e copia só o binário para a imagem final.',
$c$FROM golang:1.26
WORKDIR /src
COPY . .
RUN go build -o /bin/app .
CMD ["/bin/app"]$c$,
$c$FROM golang:1.26 AS build
WORKDIR /src
COPY . .
RUN CGO_ENABLED=0 go build -o /bin/app .

FROM scratch
COPY --from=build /bin/app /bin/app
CMD ["/bin/app"]$c$,
 'dockerfile',
 '[{"label": "Estágio de build", "term": "AS build"}, {"label": "Imagem final vazia", "term": "scratch"}]',
 '{docker,devops,boaspraticas}',
 '{image size,multi-stage,multistage,smaller image,build stage,dockerfile}'),

('bash-set-euo-pipefail', 'bash', 'set -euo pipefail', 'set -euo pipefail',
 'https://www.gnu.org/software/bash/manual/bash.html#The-Set-Builtin', 'The Set Builtin',
 'testar o $? depois de cada comando',
 'O script de backup tem um if depois de cada linha, e ainda falha calado.',
 'Um if esquecido e o script segue depois do erro, como se nada tivesse acontecido.',
 'Para no erro, em variável não definida e em pipe que falha.',
$c$cp dump.sql /backup/
if [ $? -ne 0 ]; then exit 1; fi
gzip /backup/dump.sql
if [ $? -ne 0 ]; then exit 1; fi$c$,
$c$#!/usr/bin/env bash
set -euo pipefail
cp dump.sql /backup/
gzip /backup/dump.sql$c$,
 'bash',
 '[{"label": "Para no primeiro erro", "term": "-e"}, {"label": "Erro no meio do pipe", "term": "pipefail"}]',
 '{bash,linux,shellscript}',
 '{set -e,pipefail,exit code,error handling,shell script,$?}'),

('linux-flock', 'linux', 'flock -n', 'flock -n',
 'https://man7.org/linux/man-pages/man1/flock.1.html', 'flock(1)',
 'criar arquivo .pid na mão para o cron não rodar duas vezes',
 'A carga das 5 em 5 minutos atrasa, a próxima começa junto e as duas brigam.',
 'Um .pid esquecido por uma execução que morreu trava todas as próximas.',
 'A trava é do kernel e se solta sozinha quando o processo termina.',
$c$[ -f /tmp/carga.pid ] && exit 0
echo $$ > /tmp/carga.pid
./carga.sh
rm /tmp/carga.pid$c$,
$c$# crontab
*/5 * * * * flock -n /var/lock/carga.lock ./carga.sh$c$,
 'bash',
 '[{"label": "Desiste se já está rodando", "term": "-n"}]',
 '{linux,cron,devops}',
 '{flock,cron,crontab,lock,pid file,lock file,overlapping,shell script}'),

('claude-prompt-caching', 'claude', 'prompt caching', 'cache_control',
 'https://platform.claude.com/docs/en/build-with-claude/prompt-caching', 'Prompt caching',
 'pagar de novo pelo mesmo prompt longo a cada chamada',
 'Cada pergunta reenvia o mesmo manual de 20 páginas, e a conta vem cheia toda vez.',
 'O começo do prompt é igual em todas as chamadas, mas é processado do zero toda vez.',
 'O começo igual fica em cache e sai mais barato nas próximas chamadas.',
$c$client.messages.create(
    model=MODELO,
    max_tokens=1024,
    system=[{"type": "text", "text": MANUAL}],
    messages=[{"role": "user", "content": pergunta}],
)$c$,
$c$client.messages.create(
    model=MODELO,
    max_tokens=1024,
    system=[{"type": "text", "text": MANUAL,
             "cache_control": {"type": "ephemeral"}}],
    messages=[{"role": "user", "content": pergunta}],
)$c$,
 'python',
 '[{"label": "Marca o que fica em cache", "term": "cache_control"}]',
 '{ia,llm,claude}',
 '{prompt caching,cache,caching,tokens,latency,llm,claude,anthropic,ia,ai,ia generativa,inteligencia artificial}');

-- ---------------------------------------------------------------- wording of each slide, the title and the hook
-- Slots: {feature} {feature_code} {technology} {pain} {symptom} {why} {fix} {doc_section} {doc_host}.
-- scene_id is one of the closed vocabulary in src/vagas/content/contracts.py (SCENE_IDS).
create table public.carousel_templates (
  id         text primary key check (id ~ '^[a-z][a-z0-9_]*$'),
  position   integer not null unique,
  kind       text not null check (kind in ('cover', 'problem', 'why', 'fix', 'before_after', 'doc', 'question',
                                           'publication_title', 'post_hook')),
  template   text not null check (length(trim(template)) > 0),
  scene_id   text check (scene_id in ('cover', 'manual', 'repeat', 'flow', 'fix', 'checklist', 'code', 'doc',
                                      'question')),
  with_terms boolean not null default false,   -- the tip's chips go on this slide
  active     boolean not null default true,
  check ((kind in ('publication_title', 'post_hook')) = (scene_id is null))
);

insert into public.carousel_templates (id, position, kind, template, scene_id, with_terms) values
  ('cover', 10, 'cover', 'Pare de {pain}: use {feature}.', 'cover', false),
  ('problem', 20, 'problem', '{symptom}', 'manual', false),
  ('why', 30, 'why', '{why}', 'flow', false),
  ('fix', 40, 'fix', 'A saída: {feature}. {fix}', 'fix', false),
  ('before_after', 50, 'before_after', 'Antes, na mão. Depois, com {feature}.', 'code', true),
  ('doc', 60, 'doc', '{feature} na documentação oficial: seção {doc_section}.', 'doc', false),
  ('question', 70, 'question', 'E você: o que ainda faz na mão que o {technology} já resolve?', 'question', false),
  ('publication_title', 80, 'publication_title', 'Pare de {pain}: use {feature}', null, false),
  ('post_hook', 90, 'post_hook', 'Você ainda precisa {pain}? Deslize e veja a saída: {feature}.', null, false);

-- ---------------------------------------------------------------- the carousel must make sense
-- kind says which check runs (src/vagas/content/coherence.py); params tune it; label is what the screen shows.
create table public.tip_rules (
  id       text primary key check (id ~ '^[a-z][a-z0-9_]*$'),
  position integer not null unique,
  kind     text not null check (kind in (
             'slide_count', 'has_kinds', 'first_kind', 'last_asks_question', 'caption_max_words', 'caption_max_chars',
             'arc_order', 'one_subject', 'doc_allow_listed', 'terms_introduced', 'before_after', 'code_max_lines',
             'no_repeats', 'scene_allowed', 'title_max_chars', 'title_names_feature')),
  params   jsonb not null default '{}'::jsonb,
  label    text not null check (length(trim(label)) > 0),
  active   boolean not null default true
);

insert into public.tip_rules (id, position, kind, params, label) values
  ('slides', 10, 'slide_count', '{"min": 6, "max": 8}', 'Carrossel de 6 a 8 slides'),
  ('arc', 20, 'arc_order',
     '{"order": ["cover", "problem", "why", "fix", "before_after", "doc", "question"]}',
     'Na ordem: capa, problema, por quê, solução, antes e depois, documentação, pergunta'),
  ('parts', 30, 'has_kinds',
     '{"kinds": ["cover", "problem", "why", "fix", "before_after", "doc", "question"]}', 'Tem todas as partes da dica'),
  ('question_last', 40, 'last_asks_question', '{"kind": "question"}', 'Último slide faz uma pergunta'),
  ('one_subject', 50, 'one_subject', '{}', 'Um assunto só: o mesmo recurso na capa, na solução e na documentação'),
  ('doc_allowed', 60, 'doc_allow_listed', '{}', 'Documentação oficial da tecnologia'),
  ('terms', 70, 'terms_introduced', '{}', 'Todo termo aparece antes de virar etiqueta'),
  ('before_after', 80, 'before_after', '{}', 'Antes e depois diferentes, e o depois usa o recurso'),
  ('code_size', 90, 'code_max_lines', '{"max_lines": 12, "max_chars": 60}', 'Código de até 12 linhas de 60 caracteres'),
  ('no_repeats', 100, 'no_repeats', '{"max_similarity": 0.8}', 'Nenhuma legenda repete outra'),
  ('scenes', 110, 'scene_allowed',
     '{"scenes": {"cover": ["cover"], "problem": ["manual", "repeat"], "why": ["flow", "repeat"], "fix": ["fix", "checklist"], "before_after": ["code"], "doc": ["doc"], "question": ["question"]}}',
     'Cada slide com a cena do seu tipo'),
  ('caption_words', 120, 'caption_max_words', '{"max": 18}', 'Legendas de até 18 palavras'),
  ('caption_chars', 130, 'caption_max_chars', '{"max": 95}', 'Legendas de até 95 caracteres'),
  ('title_length', 140, 'title_max_chars', '{"min": 20, "max": 90}', 'Título de 20 a 90 caracteres'),
  ('title_feature', 150, 'title_names_feature', '{}', 'O título nomeia o recurso');

-- ---------------------------------------------------------------- phrases of manual or repeated work
-- pattern: accent-free lowercase words, matched as whole words (src/vagas/content/problems.py). The Problem's
-- title is the label, never the job's or the profile's own text. tags hint which tips fit.
create table public.problem_phrases (
  id       text primary key check (id ~ '^[a-z][a-z0-9_]*$'),
  position integer not null unique,
  pattern  text not null check (pattern = lower(pattern) and length(trim(pattern)) > 0),
  kind     text not null check (kind in ('manual_work', 'repeated_code', 'misuse')),
  label    text not null check (length(trim(label)) > 0),
  sources  text[] not null check (sources <@ array['job', 'profile', 'stackoverflow'] and cardinality(sources) > 0),
  tags     text[] not null default '{}',
  active   boolean not null default true
);

insert into public.problem_phrases (id, position, pattern, kind, label, sources, tags) values
  ('relatorios_manuais', 10, 'relatorios manuais', 'manual_work', 'Relatórios montados à mão', '{job,profile}',
     '{sql,python,airflow}'),
  ('relatorio_manual', 20, 'relatorio manual', 'manual_work', 'Relatórios montados à mão', '{job,profile}',
     '{sql,python,airflow}'),
  ('manual_reports', 30, 'manual reports', 'manual_work', 'Relatórios montados à mão', '{job}', '{sql,python,airflow}'),
  ('planilhas', 40, 'planilhas', 'manual_work', 'Controles em planilhas', '{job,profile}', '{python,sql}'),
  ('processos_manuais', 50, 'processos manuais', 'manual_work', 'Processos manuais', '{job,profile}',
     '{python,airflow,bash}'),
  ('manual_processes', 60, 'manual processes', 'manual_work', 'Processos manuais', '{job}', '{python,airflow,bash}'),
  ('tarefas_repetitivas', 70, 'tarefas repetitivas', 'manual_work', 'Tarefas repetitivas', '{job,profile}',
     '{python,bash,linux}'),
  ('repetitive_tasks', 80, 'repetitive tasks', 'manual_work', 'Tarefas repetitivas', '{job}', '{python,bash,linux}'),
  ('automatizar', 90, 'automatizar', 'manual_work', 'Rotinas a automatizar', '{job,profile}', '{python,bash,airflow}'),
  ('automate', 100, 'automate', 'manual_work', 'Rotinas a automatizar', '{job}', '{python,bash,airflow}'),
  ('deploy_manual', 110, 'deploy manual', 'manual_work', 'Deploy feito à mão', '{job,profile}', '{docker,git}'),
  ('reprocessamento', 120, 'reprocessamento', 'misuse', 'Reprocessamento de cargas', '{job,profile}',
     '{airflow,postgresql,upsert}'),
  ('copiar_e_colar', 130, 'copiar e colar', 'repeated_code', 'Código copiado e colado', '{job,profile}', '{python}'),
  ('boilerplate', 140, 'boilerplate', 'repeated_code', 'Código repetido', '{job,stackoverflow}', '{python}'),
  ('manually', 150, 'manually', 'manual_work', 'Feito à mão', '{stackoverflow}', '{}');

-- ---------------------------------------------------------------- content focus of a profile
-- terms: technology keys and tags a profile's posts lean to (topics and tips in the focus come first).
create table public.content_focus (
  id     text primary key check (id ~ '^[a-z][a-z0-9_]*$'),
  label  text not null check (length(trim(label)) > 0),
  areas  text[] not null default '{}',
  terms  text[] not null default '{}'
);

insert into public.content_focus (id, label, areas, terms) values
  ('under_the_hood', 'Por baixo do capô: baixo nível, IA e um pouco de programação', '{low_level,ai,programming}',
   '{linux,bash,c,git,docker,postgresql,python,cpython,python-internals,performance,memory,concurrency,lock,cron,'
   'llm,claude,anthropic claude,ia,ai,cache}');

-- which focus a profile uses (null: no focus, the most asked topic wins). Set per profile, e.g.:
--   update public.perfis set content_focus_id = 'under_the_hood' where id = '<profile id>';
alter table public.perfis add column content_focus_id text references public.content_focus (id) on delete set null;

-- ---------------------------------------------------------------- switches of the tip carousel
alter table public.post_settings
  add column carousel_script text not null default 'tip' check (carousel_script in ('story', 'tip')),
  add column tip_script_claude boolean not null default false,       -- off: the template script, no AI
  add column stackoverflow_enabled boolean not null default true,
  add column stackoverflow_window_days integer not null default 365 check (stackoverflow_window_days between 30 and 730),
  add column stackoverflow_page_size integer not null default 30 check (stackoverflow_page_size between 1 and 100),
  add column repo_problems_enabled boolean not null default false;  -- repository access is still undecided

-- ---------------------------------------------------------------- text rules per kind of draft
-- 'single' (one image), 'story' (the metaphor carousel), 'tip' (the tip carousel: a hook line and hashtags only).
alter table public.post_rules
  add column applies_to text[] not null default '{single,story}' check (applies_to <@ array['single', 'story', 'tip']);
update public.post_rules set applies_to = '{single,story,tip}' where id in ('hook', 'one_idea_length', 'hashtags', 'no_links');

-- ---------------------------------------------------------------- which tip a post used
alter table public.posts add column tip_id text references public.tips (id) on delete set null;

-- ---------------------------------------------------------------- RLS: signed-in users read, only the robot writes
do $$
declare t text;
begin
  foreach t in array array['doc_sources', 'tips', 'carousel_templates', 'tip_rules', 'problem_phrases',
                           'content_focus'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from anon, authenticated', t);
    execute format('grant select on public.%I to authenticated', t);
    execute format('create policy "signed in users read" on public.%I for select to authenticated using (true)', t);
  end loop;
end $$;
