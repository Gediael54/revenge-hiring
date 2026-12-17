-- Reliable daily collection (docs/plan.md step 12; issues #19, #20, #21). Read by src/vagas/collection.py.

-- Thresholds of the collection, editable without a deploy.
create table public.collection_settings (
  key         text primary key check (key in (
                'window_fallback_days', 'window_max_days', 'window_overlap_hours', 'history_days',
                'min_jobs_per_source', 'sample_sites_per_run', 'sample_jobs_per_site', 'sample_min_coverage_pct')),
  value       integer not null check (value >= 0),
  description text not null default ''
);

insert into public.collection_settings (key, value, description) values
  ('window_fallback_days', 1, 'Janela, em dias, de uma fonte que nunca rodou com sucesso: só vagas publicadas nesse período.'),
  ('window_max_days', 7, 'A janela nunca volta mais que isto, mesmo que a última execução boa seja mais antiga.'),
  ('window_overlap_hours', 2, 'Folga antes do início da última execução boa, para não perder vaga publicada durante ela.'),
  ('history_days', 30, 'Quantos dias de source_runs o robô lê para achar a última execução boa e as fontes já conhecidas.'),
  ('min_jobs_per_source', 1, 'Uma fonte que volta com menos vagas que isto, sem erro, gera alerta.'),
  ('sample_sites_per_run', 3, 'Sites relidos por execução na conferência por amostra (em rodízio diário).'),
  ('sample_jobs_per_site', 5, 'Vagas sorteadas (de forma fixa) por site na conferência por amostra.'),
  ('sample_min_coverage_pct', 80, 'Abaixo desta porcentagem de vagas da amostra que chegaram, a conferência gera alerta.');

-- One row per source per run: how many jobs came back, the error, and the alert when it came back empty.
create table public.source_runs (
  id             bigint generated always as identity primary key,
  run_started_at timestamptz not null,
  source         text not null,
  label          text not null default '',
  found          integer not null default 0,
  error          text,
  alert          text,
  created_at     timestamptz not null default now()
);

create index source_runs_source_idx on public.source_runs (source, run_started_at desc);
create index source_runs_run_idx on public.source_runs (run_started_at desc);

-- Sample check: a site read again on its own; which sampled jobs had not arrived.
create table public.sample_checks (
  id         bigint generated always as identity primary key,
  checked_at timestamptz not null,
  site_url   text not null,
  label      text not null default '',
  sampled    integer not null default 0,
  found      integer not null default 0,
  missing    jsonb not null default '[]'::jsonb,
  error      text,
  created_at timestamptz not null default now()
);

create index sample_checks_checked_idx on public.sample_checks (checked_at desc);

-- First time the robot saw a job that has no publication date. backlog = seen on the first read of a source new to
-- the robot: an old job, never kept.
create table public.job_sightings (
  chave_url     text primary key,
  source        text not null default '',
  backlog       boolean not null default false,
  first_seen_at timestamptz not null default now()
);

create index job_sightings_seen_idx on public.job_sightings (first_seen_at) where not backlog;

-- settings, runs and checks: signed-in users read (the site may show them); only the robot (service role) writes.
do $$
declare t text;
begin
  foreach t in array array['collection_settings', 'source_runs', 'sample_checks'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from anon, authenticated', t);
    execute format('grant select on public.%I to authenticated', t);
    execute format('create policy "signed in users read" on public.%I for select to authenticated using (true)', t);
  end loop;
end $$;

-- sightings are the robot's bookkeeping: nobody else reads them
alter table public.job_sightings enable row level security;
revoke all on public.job_sightings from anon, authenticated;
