-- Perfis de busca, vagas encontradas e execuções do robô.
-- Cada usuário (auth.users) só vê e edita os próprios perfis e as vagas deles.
-- O robô usa a chave service_role, que ignora RLS.

create extension if not exists pgcrypto;

-- ---------------------------------------------------------------- perfis
create table public.perfis (
  id                   uuid primary key default gen_random_uuid(),
  dono                 uuid not null default auth.uid() references auth.users (id) on delete cascade,
  nome                 text not null check (length(trim(nome)) between 1 and 80),
  ativo                boolean not null default true,
  -- texto livre com o "Meu Perfil": contatos, resumo, skills, experiências, formação, idiomas
  perfil               text not null default '',
  -- o que procura (vai para o Claude)
  cargos               text not null default '',
  nao_quero            text not null default '',
  modalidades          text[] not null default '{Remoto}'
                         check (modalidades <@ array['Remoto', 'Híbrido', 'Presencial']::text[]),
  salario_minimo       integer not null default 0 check (salario_minimo >= 0),
  beneficios_desejados text not null default '',
  -- busca e filtro rápido pelo título (antes do Claude)
  termos_busca         text[] not null default '{}',
  palavras_incluir     text[] not null default '{}',
  palavras_excluir     text[] not null default '{}',
  max_vagas_dia        integer not null default 30 check (max_vagas_dia between 0 and 200),
  criado_em            timestamptz not null default now(),
  atualizado_em        timestamptz not null default now()
);

create index perfis_dono_idx on public.perfis (dono);

-- ---------------------------------------------------------------- vagas
create table public.vagas (
  id                 bigint generated always as identity primary key,
  perfil_id          uuid not null references public.perfis (id) on delete cascade,
  coletada_em        date not null default current_date,
  -- dedupe: link normalizado e empresa|título normalizados
  chave_url          text not null,
  chave_titulo       text not null default '',
  url                text not null,
  titulo             text not null default '',
  empresa            text not null default '',
  tipo               text not null default '',
  localizacao        text not null default '',
  senioridade        text not null default '',
  atividades         text not null default '',
  requisitos         text not null default '',
  beneficios         text not null default '',
  salario            text not null default '',
  plano_saude        text not null default 'Não informado',
  contrato           text not null default '',
  frente             text not null default '',
  origem             text not null default '',
  tipo_fonte         text not null default '',
  idioma             text not null default 'pt' check (idioma in ('pt', 'en')),
  aderente           boolean not null default true,
  motivo             text not null default '',
  sobre_mim          text not null default '',
  -- conteúdo do currículo gerado pelo robô e a versão editada na página (null = sem edição)
  curriculo          jsonb,
  curriculo_editado  jsonb,
  status             text not null default 'Nova'
                       check (status in ('Nova', 'Candidatei', 'Entrevista', 'Proposta', 'Encerrada', 'Descartada', 'Não aderente')),
  notas              text not null default '',
  criada_em          timestamptz not null default now(),
  atualizada_em      timestamptz not null default now(),
  unique (perfil_id, chave_url)
);

create index vagas_perfil_coletada_idx on public.vagas (perfil_id, coletada_em desc);
create index vagas_perfil_chave_titulo_idx on public.vagas (perfil_id, chave_titulo);

-- ---------------------------------------------------------------- execuções
create table public.execucoes (
  id            bigint generated always as identity primary key,
  perfil_id     uuid not null references public.perfis (id) on delete cascade,
  iniciada_em   timestamptz not null default now(),
  terminada_em  timestamptz,
  novas         integer not null default 0,
  descartadas   integer not null default 0,
  falhas        integer not null default 0,
  resumo        text not null default ''
);

create index execucoes_perfil_idx on public.execucoes (perfil_id, iniciada_em desc);

-- ---------------------------------------------------------------- atualizado_em
create function public.tocar_atualizado_em() returns trigger
language plpgsql as $$
begin
  new.atualizado_em := now();
  return new;
end $$;

create trigger perfis_atualizado before update on public.perfis
  for each row execute function public.tocar_atualizado_em();

create function public.tocar_atualizada_em() returns trigger
language plpgsql as $$
begin
  new.atualizada_em := now();
  return new;
end $$;

create trigger vagas_atualizada before update on public.vagas
  for each row execute function public.tocar_atualizada_em();

-- ---------------------------------------------------------------- RLS
alter table public.perfis    enable row level security;
alter table public.vagas     enable row level security;
alter table public.execucoes enable row level security;

create policy "perfis: dono lê"     on public.perfis for select to authenticated using (dono = (select auth.uid()));
create policy "perfis: dono cria"   on public.perfis for insert to authenticated with check (dono = (select auth.uid()));
create policy "perfis: dono altera" on public.perfis for update to authenticated
  using (dono = (select auth.uid())) with check (dono = (select auth.uid()));
create policy "perfis: dono apaga"  on public.perfis for delete to authenticated using (dono = (select auth.uid()));

create policy "vagas: dono do perfil lê" on public.vagas for select to authenticated
  using (exists (select 1 from public.perfis p where p.id = perfil_id and p.dono = (select auth.uid())));
create policy "vagas: dono do perfil altera" on public.vagas for update to authenticated
  using (exists (select 1 from public.perfis p where p.id = perfil_id and p.dono = (select auth.uid())))
  with check (exists (select 1 from public.perfis p where p.id = perfil_id and p.dono = (select auth.uid())));

create policy "execucoes: dono do perfil lê" on public.execucoes for select to authenticated
  using (exists (select 1 from public.perfis p where p.id = perfil_id and p.dono = (select auth.uid())));

-- ---------------------------------------------------------------- privilégios
-- Anônimo não toca em nada. O usuário logado só muda status, notas e currículo editado das vagas;
-- vagas e execuções são escritas pelo robô (service_role).
revoke all on public.perfis, public.vagas, public.execucoes from anon;
revoke all on public.perfis, public.vagas, public.execucoes from authenticated;

grant select, insert, update, delete on public.perfis to authenticated;
grant select on public.vagas, public.execucoes to authenticated;
grant update (status, notas, curriculo_editado) on public.vagas to authenticated;
