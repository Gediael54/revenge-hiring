-- Step 11 (English everywhere), third slice: perfis becomes profiles, with its columns. What the columns hold (the
-- keys inside `structured`, the work modes) is data shown on the site and stays.
-- A view with the old names keeps the previous version working, as in 20261228230000_career_sites.sql.

alter table public.perfis rename to profiles;
alter table public.profiles rename column dono to owner_id;
alter table public.profiles rename column nome to name;
alter table public.profiles rename column ativo to active;
alter table public.profiles rename column perfil to text;
alter table public.profiles rename column perfil_estruturado to structured;
alter table public.profiles rename column cargos to roles;
alter table public.profiles rename column nao_quero to unwanted;
alter table public.profiles rename column modalidades to work_modes;
alter table public.profiles rename column salario_minimo to min_salary;
alter table public.profiles rename column beneficios_desejados to desired_benefits;
alter table public.profiles rename column termos_busca to search_terms;
alter table public.profiles rename column palavras_incluir to include_words;
alter table public.profiles rename column palavras_excluir to exclude_words;
alter table public.profiles rename column max_vagas_dia to max_jobs_per_day;
alter table public.profiles rename column cidades_aceitas to accepted_cities;
alter table public.profiles rename column grupos_afirmativos to affirmative_groups;
alter table public.profiles rename column criado_em to created_at;
alter table public.profiles rename column atualizado_em to updated_at;

alter table public.profiles rename constraint perfis_pkey to profiles_pkey;
alter table public.profiles rename constraint perfis_dono_key to profiles_owner_id_key;
alter table public.profiles rename constraint perfis_dono_fkey to profiles_owner_id_fkey;
alter table public.profiles rename constraint perfis_content_focus_id_fkey to profiles_content_focus_id_fkey;
alter table public.profiles rename constraint perfis_carousel_style_check to profiles_carousel_style_check;
alter table public.profiles rename constraint perfis_max_vagas_dia_check to profiles_max_jobs_per_day_check;
alter table public.profiles rename constraint perfis_modalidades_check to profiles_work_modes_check;
alter table public.profiles rename constraint perfis_nome_check to profiles_name_check;
alter table public.profiles rename constraint perfis_salario_minimo_check to profiles_min_salary_check;

alter policy "perfis: dono lê" on public.profiles rename to "owner reads";
alter policy "perfis: dono altera" on public.profiles rename to "owner updates";

-- function bodies are text: they do not follow a rename
create function public.touch_updated_at() returns trigger
  language plpgsql set search_path = '' as $$
begin
  new.updated_at = now();
  return new;
end;
$$;
revoke all on function public.touch_updated_at() from public, anon, authenticated;
drop trigger perfis_atualizado on public.profiles;
create trigger profiles_updated_at before update on public.profiles
  for each row execute function public.touch_updated_at();
drop function public.tocar_atualizado_em();  -- served only this table

create or replace function public.create_account_profile() returns trigger
  language plpgsql security definer set search_path = '' as $$
begin
  insert into public.profiles (owner_id, name, active)
  values (new.id, public.profile_name_for(new), false)
  on conflict (owner_id) do nothing;
  return new;
end;
$$;

create view public.perfis with (security_invoker = true) as
  select id, owner_id as dono, name as nome, active as ativo, text as perfil, roles as cargos, unwanted as nao_quero,
         work_modes as modalidades, min_salary as salario_minimo, desired_benefits as beneficios_desejados,
         search_terms as termos_busca, include_words as palavras_incluir, exclude_words as palavras_excluir,
         max_jobs_per_day as max_vagas_dia, created_at as criado_em, updated_at as atualizado_em,
         structured as perfil_estruturado, carousel_style, content_focus_id, accepted_cities as cidades_aceitas,
         affirmative_groups as grupos_afirmativos
    from public.profiles;
revoke all on public.perfis from public, anon, authenticated;
grant select, update on public.perfis to authenticated;
grant all on public.perfis to service_role;
