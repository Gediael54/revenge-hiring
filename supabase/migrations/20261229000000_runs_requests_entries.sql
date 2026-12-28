-- Step 11 (English everywhere), second slice: execucoes becomes robot_runs, pedidos job_requests and entradas_perfil
-- profile_entries, with their columns. The values of job_requests.status are data shown on the site and stay.
-- Views with the old names keep the previous version working, as in 20261228230000_career_sites.sql.

alter table public.execucoes rename to robot_runs;
alter table public.robot_runs rename column perfil_id to profile_id;
alter table public.robot_runs rename column iniciada_em to started_at;
alter table public.robot_runs rename column terminada_em to finished_at;
alter table public.robot_runs rename column novas to new_jobs;
alter table public.robot_runs rename column descartadas to ruled_out;
alter table public.robot_runs rename column falhas to failed;
alter table public.robot_runs rename column resumo to summary;
alter index public.execucoes_perfil_idx rename to robot_runs_profile_idx;
alter policy "execucoes: dono do perfil lê" on public.robot_runs rename to "profile owner reads";

alter table public.pedidos rename to job_requests;
alter table public.job_requests rename column perfil_id to profile_id;
alter table public.job_requests rename column titulo to title;
alter table public.job_requests rename column empresa to company;
alter table public.job_requests rename column descricao to description;
alter table public.job_requests rename column observacoes to notes;
alter table public.job_requests rename column erro to error;
alter table public.job_requests rename column vaga_id to job_id;
alter table public.job_requests rename column criado_em to created_at;
alter table public.job_requests rename column processado_em to processed_at;
alter index public.pedidos_pendentes_idx rename to job_requests_pending_idx;
alter policy "pedidos: dono do perfil lê" on public.job_requests rename to "profile owner reads";
alter policy "pedidos: dono do perfil cria" on public.job_requests rename to "profile owner adds";
alter policy "pedidos: dono do perfil apaga" on public.job_requests rename to "profile owner deletes";

alter table public.entradas_perfil rename to profile_entries;
alter table public.profile_entries rename column perfil_id to profile_id;
alter table public.profile_entries rename column texto to text;
alter table public.profile_entries rename column relatorio to report;
alter table public.profile_entries rename column criado_em to created_at;
alter index public.entradas_perfil_perfil rename to profile_entries_profile_idx;
alter policy "entradas: dono do perfil lê" on public.profile_entries rename to "profile owner reads";
alter policy "entradas: dono do perfil cria" on public.profile_entries rename to "profile owner adds";
alter policy "entradas: dono do perfil apaga" on public.profile_entries rename to "profile owner deletes";

create view public.execucoes with (security_invoker = true) as
  select id, profile_id as perfil_id, started_at as iniciada_em, finished_at as terminada_em, new_jobs as novas,
         ruled_out as descartadas, failed as falhas, summary as resumo
    from public.robot_runs;
create view public.pedidos with (security_invoker = true) as
  select id, profile_id as perfil_id, url, title as titulo, company as empresa, description as descricao,
         notes as observacoes, status, error as erro, job_id as vaga_id, created_at as criado_em,
         processed_at as processado_em
    from public.job_requests;
create view public.entradas_perfil with (security_invoker = true) as
  select id, profile_id as perfil_id, text as texto, report as relatorio, created_at as criado_em
    from public.profile_entries;

revoke all on public.execucoes, public.pedidos, public.entradas_perfil from public, anon, authenticated;
grant all on public.execucoes, public.pedidos, public.entradas_perfil to service_role;
grant select on public.execucoes to authenticated;
grant select, delete on public.pedidos to authenticated;
grant insert (perfil_id, url, titulo, empresa, descricao, observacoes) on public.pedidos to authenticated;
grant select, insert, delete on public.entradas_perfil to authenticated;
