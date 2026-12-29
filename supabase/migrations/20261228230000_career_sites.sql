-- Step 11 (English everywhere), first table: sites_carreira becomes career_sites, with its columns.
-- Migrations run minutes before the API, the site and the robot are updated: until the next migration drops it, a view
-- with the old names keeps the previous version working.

alter table public.sites_carreira rename to career_sites;
alter table public.career_sites rename column empresa to company;
alter table public.career_sites rename column ativo to active;
alter table public.career_sites rename column criado_por to created_by;
alter table public.career_sites rename column criado_em to created_at;
alter table public.career_sites rename column sistema to system;
alter table public.career_sites rename column da_base to built_in;
alter index public.sites_carreira_sistema_idx rename to career_sites_system_idx;

alter policy "sites: logado lê" on public.career_sites rename to "signed in read";
alter policy "sites: logado cadastra" on public.career_sites rename to "signed in add";
alter policy "sites: autor altera" on public.career_sites rename to "author updates";
alter policy "sites: autor apaga" on public.career_sites rename to "author deletes";

-- security_invoker: the policies of career_sites decide, for the person who asks
create view public.sites_carreira with (security_invoker = true) as
  select id, company as empresa, url, active as ativo, created_by as criado_por, created_at as criado_em,
         system as sistema, built_in as da_base, last_checked_at, last_found_count, last_error
    from public.career_sites;
revoke all on public.sites_carreira from public, anon, authenticated;
grant select, delete on public.sites_carreira to authenticated;
grant insert (empresa, url), update (empresa, url, ativo) on public.sites_carreira to authenticated;
grant all on public.sites_carreira to service_role;
