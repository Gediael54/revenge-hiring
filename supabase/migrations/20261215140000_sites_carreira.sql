-- Sites de carreira sem API (ex.: página de vagas de uma empresa), lidos pelo Claude todo dia.
-- Lista compartilhada: todo usuário logado vê e pode acrescentar; só quem cadastrou apaga.

create table public.sites_carreira (
  id          bigint generated always as identity primary key,
  empresa     text not null check (length(trim(empresa)) between 1 and 80),
  url         text not null unique check (url ~* '^https?://'),
  ativo       boolean not null default true,
  criado_por  uuid not null default auth.uid() references auth.users (id) on delete cascade,
  criado_em   timestamptz not null default now()
);

alter table public.sites_carreira enable row level security;

create policy "sites: logado lê" on public.sites_carreira for select to authenticated using (true);
create policy "sites: logado cadastra" on public.sites_carreira for insert to authenticated
  with check (criado_por = (select auth.uid()));
create policy "sites: autor altera" on public.sites_carreira for update to authenticated
  using (criado_por = (select auth.uid())) with check (criado_por = (select auth.uid()));
create policy "sites: autor apaga" on public.sites_carreira for delete to authenticated
  using (criado_por = (select auth.uid()));

revoke all on public.sites_carreira from anon, authenticated;
grant select, delete on public.sites_carreira to authenticated;
grant insert (empresa, url) on public.sites_carreira to authenticated;
grant update (empresa, url, ativo) on public.sites_carreira to authenticated;
