-- Step 2 of docs/plan.md, the two missing eliminatory rules (owner's decisions, 2026-12-21):
-- * city: an on-site or hybrid job in a city the profile does not accept is out. The profile lists the cities it
--   accepts (empty = the rule is off for that profile); the interview asks for them.
-- * affirmative: a job reserved for a group the profile did not declare is out. The groups are optional and
--   self-declared (sensitive data: only the profile's owner reads them, through the existing RLS on perfis). A
--   title that only prefers a group ("preferencialmente para mulheres") reserves nothing.
-- Read by the backend's matching module (EligibilityRules.from_rows); patterns run on the plain title (lowercase,
-- accent-free). Measured on the 3,268 production jobs: 71 reserved titles, no false positive.

alter table public.perfis
  add column cidades_aceitas    text[] not null default '{}',
  add column grupos_afirmativos text[] not null default '{}';

create table public.affirmative_groups (
  id       text primary key check (id ~ '^[a-z][a-z0-9_]*$'),
  position integer not null unique,
  label    text not null check (length(trim(label)) > 0),   -- shown on the profile screen
  pattern  text not null check (length(pattern) > 0)        -- a title naming the group reserves the job for it
);

create table public.match_settings (
  key   text primary key check (key in ('affirmative_preference_pattern', 'placeless_location_pattern')),
  value text not null check (length(value) > 0)
);

do $$
declare t text;
begin
  foreach t in array array['affirmative_groups', 'match_settings'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from anon, authenticated', t);
    execute format('grant select on public.%I to authenticated', t);
    execute format('create policy "signed in users read" on public.%I for select to authenticated using (true)', t);
  end loop;
end $$;

insert into public.affirmative_groups (id, position, label, pattern) values
  ('women', 10, 'Mulheres', '\bmulher(es)?\b'),
  -- plural or "pessoas ...": "Ribeirão Preto", "Ouro Preto" and "Rio Negro" are places
  ('black_people', 20, 'Pessoas negras (pretas e pardas)', 'pessoas? (pretas?|negras?|pardas?)|\bpretas? e pardas?|\bnegr[ao]s\b'),
  ('disability', 30, 'Pessoas com deficiência (PcD)', '\bpcds?\b|com deficiencia'),
  ('lgbtqia', 40, 'Pessoas LGBTQIA+', 'lgbt'),
  ('trans_people', 50, 'Pessoas trans', 'pessoas? trans\b|\btrans(genero|gender|exua)'),
  ('people_50_plus', 60, 'Pessoas 50+', '\b[56]0 ?\+|\b50 anos|pessoas? (idosas|maduras)'),
  ('indigenous', 70, 'Pessoas indígenas', 'indigena');

insert into public.match_settings (key, value) values
  ('affirmative_preference_pattern', 'preferencial|prioritari|preferencia para|preferivelmente'),
  -- a location made only of these words names no place: the city rule does not apply
  ('placeless_location_pattern',
   '(brasil|brazil|\bbr\b|remoto|remote|home office|latam|america latina|latin america|nao informad[oa]|qualquer (lugar|cidade)|anywhere|[ ,;/().-])*');

-- the interview asks for the accepted cities when the profile accepts on-site or hybrid work
alter table public.interview_questions drop constraint interview_questions_gap_check;
alter table public.interview_questions add constraint interview_questions_gap_check check (gap in (
  'roles', 'work_mode', 'first_experience', 'experience_without_stories', 'story_metric',
  'job_technology', 'experience_role', 'experience_period', 'story_context', 'story_result',
  'story_technologies', 'city', 'salary', 'accepted_cities'));
insert into public.interview_questions (gap, priority, label, template, hint) values
  ('accepted_cities', 17, 'Cidades para presencial ou híbrido',
   'Em quais cidades você aceita trabalhar presencial ou híbrido? Separe por vírgula.',
   'Ex.: Recife, Caruaru');
