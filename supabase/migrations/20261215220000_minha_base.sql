-- "Minha base": every raw text the person sends to organize into the structured profile, with the report of what
-- it became. The profile itself (perfis.perfil_estruturado) is updated by the same server action; this table keeps
-- the original words, so nothing written is ever lost, even what the rules did not understand.
create table public.entradas_perfil (
  id bigint generated always as identity primary key,
  perfil_id uuid not null references public.perfis (id) on delete cascade,
  texto text not null check (length(texto) between 1 and 20000),
  relatorio jsonb not null default '{}'::jsonb,
  criado_em timestamptz not null default now()
);
create index entradas_perfil_perfil on public.entradas_perfil (perfil_id, criado_em desc);

alter table public.entradas_perfil enable row level security;
-- Supabase grants everything on new tables by default: take it all back, then give only what the policies cover
revoke all on public.entradas_perfil from anon, authenticated;
grant select, insert, delete on public.entradas_perfil to authenticated;

create policy "entradas: dono do perfil lê" on public.entradas_perfil for select to authenticated
  using (exists (select 1 from public.perfis p where p.id = perfil_id and p.dono = (select auth.uid())));
create policy "entradas: dono do perfil cria" on public.entradas_perfil for insert to authenticated
  with check (exists (select 1 from public.perfis p where p.id = perfil_id and p.dono = (select auth.uid())));
create policy "entradas: dono do perfil apaga" on public.entradas_perfil for delete to authenticated
  using (exists (select 1 from public.perfis p where p.id = perfil_id and p.dono = (select auth.uid())));
