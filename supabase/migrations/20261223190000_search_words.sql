-- Step 9 of docs/plan.md: the search box reads plain sentences ("python remoto sem estágio no itaú"). What each word
-- means is data; any word that is not here is searched for as it is. Read by the API (app.modules.jobs.sentence).
create table public.search_words (
  -- lowercase, without accents; one word or two ("home office")
  word    text primary key check (word ~ '^[a-z0-9-]+( [a-z0-9-]+)?$'),
  -- filler: says nothing; not: leaves out what comes next; or: either side;
  -- level, work_mode, contract: asks for that label (job_label_rules)
  meaning text not null check (meaning in ('filler', 'not', 'or', 'level', 'work_mode', 'contract')),
  label   text,
  check ((meaning in ('level', 'work_mode', 'contract')) = (label is not null))
);
alter table public.search_words enable row level security;
grant select on public.search_words to authenticated;
create policy "signed in users read" on public.search_words for select to authenticated using (true);

insert into public.search_words (word, meaning)
select unnest(string_to_array(
  'vaga vagas emprego empregos trabalho oportunidade oportunidades quero procuro procurando busco buscar buscando '
  'preciso de da do das dos para pra com que a o as os um uma e and em no na nos nas por ser seja area empresa', ' ')),
  'filler';
insert into public.search_words (word, meaning) values
  ('sem', 'not'), ('exceto', 'not'), ('menos', 'not'), ('nao', 'not'), ('tirando', 'not'), ('nem', 'not'),
  ('ou', 'or'), ('or', 'or');
insert into public.search_words (word, meaning, label) values
  ('estagio', 'level', 'Estágio'), ('estagios', 'level', 'Estágio'),
  ('junior', 'level', 'Júnior'), ('jr', 'level', 'Júnior'),
  ('pleno', 'level', 'Pleno'), ('pl', 'level', 'Pleno'),
  ('senior', 'level', 'Sênior'), ('sr', 'level', 'Sênior'),
  ('remoto', 'work_mode', 'Remoto'), ('remota', 'work_mode', 'Remoto'), ('remotos', 'work_mode', 'Remoto'),
  ('remotas', 'work_mode', 'Remoto'), ('home office', 'work_mode', 'Remoto'), ('home-office', 'work_mode', 'Remoto'),
  ('homeoffice', 'work_mode', 'Remoto'),
  ('hibrido', 'work_mode', 'Híbrido'), ('hibrida', 'work_mode', 'Híbrido'), ('hibridos', 'work_mode', 'Híbrido'),
  ('hibridas', 'work_mode', 'Híbrido'),
  ('presencial', 'work_mode', 'Presencial'), ('presenciais', 'work_mode', 'Presencial'),
  ('clt', 'contract', 'CLT'), ('pj', 'contract', 'PJ');
