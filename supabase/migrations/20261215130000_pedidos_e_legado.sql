-- Vagas adicionadas à mão pela página (link ou texto colado) e link de currículo antigo (planilha importada).

alter table public.vagas add column curriculo_link text;

create table public.pedidos (
  id            bigint generated always as identity primary key,
  perfil_id     uuid not null references public.perfis (id) on delete cascade,
  url           text not null default '',
  titulo        text not null default '',
  empresa       text not null default '',
  descricao     text not null default '',
  observacoes   text not null default '',
  status        text not null default 'Pendente' check (status in ('Pendente', 'Processado', 'Erro')),
  erro          text not null default '',
  vaga_id       bigint references public.vagas (id) on delete set null,
  criado_em     timestamptz not null default now(),
  processado_em timestamptz,
  check (url <> '' or length(descricao) >= 50)
);

create index pedidos_pendentes_idx on public.pedidos (status, criado_em) where status = 'Pendente';

alter table public.pedidos enable row level security;

create policy "pedidos: dono do perfil lê" on public.pedidos for select to authenticated
  using (exists (select 1 from public.perfis p where p.id = perfil_id and p.dono = (select auth.uid())));
create policy "pedidos: dono do perfil cria" on public.pedidos for insert to authenticated
  with check (exists (select 1 from public.perfis p where p.id = perfil_id and p.dono = (select auth.uid())));
create policy "pedidos: dono do perfil apaga" on public.pedidos for delete to authenticated
  using (exists (select 1 from public.perfis p where p.id = perfil_id and p.dono = (select auth.uid())));

revoke all on public.pedidos from anon, authenticated;
grant select, delete on public.pedidos to authenticated;
grant insert (perfil_id, url, titulo, empresa, descricao, observacoes) on public.pedidos to authenticated;
