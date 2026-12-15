-- Full-text search over jobs (Postgres websearch syntax: "phrase", OR, -word), Portuguese, accent-insensitive.
create extension if not exists unaccent with schema extensions;

-- unaccent is not immutable, so a generated column needs this immutable wrapper
create or replace function public.immutable_unaccent(text) returns text
language sql immutable parallel safe strict
as $$ select extensions.unaccent('extensions.unaccent'::regdictionary, $1) $$;

alter table public.vagas add column search tsvector generated always as (
  setweight(to_tsvector('portuguese', public.immutable_unaccent(coalesce(titulo, ''))), 'A') ||
  setweight(to_tsvector('portuguese', public.immutable_unaccent(coalesce(empresa, ''))), 'A') ||
  setweight(to_tsvector('portuguese', public.immutable_unaccent(coalesce(requisitos, '') || ' ' || coalesce(atividades, ''))), 'B') ||
  setweight(to_tsvector('portuguese', public.immutable_unaccent(
    coalesce(localizacao, '') || ' ' || coalesce(tipo, '') || ' ' || coalesce(frente, '') || ' ' ||
    coalesce(senioridade, '') || ' ' || coalesce(beneficios, '') || ' ' || coalesce(origem, ''))), 'C')
) stored;

create index vagas_search_idx on public.vagas using gin (search);
