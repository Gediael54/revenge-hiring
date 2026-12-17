-- Step 4 of docs/plan.md: the profile interview without AI. Each gap the engine finds in the profile map
-- (web/lib/interview.ts) has one row here: the fixed question asked for it, its place in the queue and the label
-- of that part of the map. The detection of a gap is code (it reads the profile); the wording, the order and
-- whether it is asked at all are data, editable without a deploy.
--
-- priority: lower is asked first. Owner's order (2026-12-17): missing roles > experience without stories > story
-- without number > technology the collected jobs ask for that the base lacks; the rest after those.
-- template: "{target}" is replaced by what the gap is about (a story, an experience, a technology).
-- enabled: false keeps the row (and the map item) but never asks the question.

create table public.interview_questions (
  gap      text primary key check (gap in (
             'roles', 'work_mode', 'first_experience', 'experience_without_stories', 'story_metric',
             'job_technology', 'experience_role', 'experience_period', 'story_context', 'story_result',
             'story_technologies', 'city', 'salary')),
  priority integer not null unique check (priority > 0),
  label    text not null check (length(trim(label)) > 0),     -- the map item, shown to the user
  template text not null check (length(trim(template)) > 0),  -- the question, shown to the user
  hint     text not null default '',                         -- an example answer, shown in the box
  enabled  boolean not null default true
);

alter table public.interview_questions enable row level security;
revoke all on public.interview_questions from anon, authenticated;
grant select on public.interview_questions to authenticated;
create policy "signed in users read" on public.interview_questions for select to authenticated using (true);

insert into public.interview_questions (gap, priority, label, template, hint) values
  ('roles', 10, 'Cargos que você procura',
   'Quais cargos você procura? Separe por vírgula.',
   'Ex.: Engenheiro de Dados, Analytics Engineer'),
  ('work_mode', 15, 'Modalidade',
   'Como você quer trabalhar: remoto, híbrido ou presencial?',
   'Ex.: remoto ou híbrido'),
  ('first_experience', 20, 'Experiências',
   'Onde você trabalha ou trabalhou? Empresa, cargo e período, um por linha.',
   'Ex.: Unimed Caruaru — Engenheiro de Software (mai/2026 – atual)'),
  ('experience_without_stories', 30, 'Histórias em cada experiência',
   'Conte uma coisa que você fez em {target}: o que fez, como e o que mudou depois.',
   'Ex.: Reduzi o fechamento de 3 dias para 4 horas automatizando a conciliação com Python.'),
  ('story_metric', 40, 'Número em cada história',
   'Teve número em "{target}"? Tempo antes e depois, %, volume, R$, pessoas atendidas…',
   'Ex.: de 12 h para 11 min'),
  ('job_technology', 50, 'Tecnologias que as vagas pedem',
   'Você tem história com {target}? Conte o que você fez com essa tecnologia.',
   'Ex.: Montei a fila de eventos de pagamento, de 2 mil para 40 mil mensagens por minuto.'),
  ('experience_role', 60, 'Cargo em cada experiência',
   'Qual era o seu cargo em {target}?',
   'Ex.: Analista de Dados'),
  ('experience_period', 70, 'Período de cada experiência',
   'Qual o período em {target}?',
   'Ex.: jan/2024 – atual'),
  ('story_context', 80, 'Situação de cada história',
   'Qual era a situação ou o problema antes de "{target}"?',
   'Ex.: O relatório saía com 2 dias de atraso e o time conferia tudo à mão.'),
  ('story_result', 90, 'Resultado de cada história',
   'O que mudou depois de "{target}"? Para o time, o cliente ou o negócio.',
   'Ex.: O fechamento passou a sair no mesmo dia.'),
  ('story_technologies', 100, 'Tecnologias de cada história',
   'Com quais ferramentas ou tecnologias você fez "{target}"?',
   'Ex.: Python, Airflow e PostgreSQL'),
  ('city', 110, 'Cidade',
   'Em que cidade você mora?',
   'Ex.: Recife, PE'),
  ('salary', 120, 'Salário mínimo',
   'Qual o salário mínimo que você aceita, por mês?',
   'Ex.: R$ 8.000');
