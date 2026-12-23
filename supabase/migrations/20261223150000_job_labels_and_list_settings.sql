-- Step 9 of docs/plan.md: the job list is filtered, sorted and paged by the API. Labelling every job on each click
-- would take seconds, so the robot stores each job's labels here at the end of every run. `version` identifies the
-- rule rows and the code that wrote them (app.modules.jobs Labeler.version): a row of another version is ignored
-- by the API, which then computes the labels itself until the robot's next run.
create table public.job_labels (
  job_id  bigint primary key references public.vagas (id) on delete cascade,
  version text not null check (length(version) > 0),
  labels  jsonb not null
);
alter table public.job_labels enable row level security;
revoke all on public.job_labels from anon, authenticated;
grant select on public.job_labels to authenticated;
grant select, insert, update, delete on public.job_labels to service_role;
-- whoever sees the job sees its labels (RLS of vagas applies inside the subquery)
create policy "job owner reads" on public.job_labels for select to authenticated
  using (exists (select 1 from public.vagas v where v.id = job_id));

-- a job rewritten by the robot (the same link added by hand again) loses its labels, which described the old text
create function public.drop_job_labels() returns trigger
language plpgsql set search_path = '' as $$
begin
  delete from public.job_labels where job_id = new.id;
  return null;
end $$;
create trigger vagas_labels_outdated after update on public.vagas for each row
  when ((old.titulo, old.requisitos, old.senioridade, old.tipo, old.salario, old.contrato, old.beneficios,
         old.plano_saude, old.empresa, old.origem)
        is distinct from
        (new.titulo, new.requisitos, new.senioridade, new.tipo, new.salario, new.contrato, new.beneficios,
         new.plano_saude, new.empresa, new.origem))
  execute function public.drop_job_labels();

-- what the site's code said about the list (web/lib/vagas.ts)
alter table public.job_list_settings drop constraint job_list_settings_key_check;
alter table public.job_list_settings add constraint job_list_settings_key_check check (key in (
  'not_informed_label', 'contract_other_label', 'unknown_company_label', 'unknown_platform_label',
  'contract_not_informed_pattern', 'benefits_not_informed_pattern', 'health_benefit_key',
  'yearly_salary_pattern', 'min_salary_value', 'max_notes_chars',
  'inactive_statuses', 'published_days', 'jobs_per_page'));
insert into public.job_list_settings (key, value) values
  ('inactive_statuses', 'Encerrada,Descartada,Não aderente,Arquivada'),
  ('published_days', '1,3,7,30'),
  ('jobs_per_page', '50');
