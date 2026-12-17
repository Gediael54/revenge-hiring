-- One profile per account (docs/plan.md, step 3, decided on 2026-12-16).
--
-- Each account (auth.users) has exactly one profile, created together with the account and edited in "Meu perfil".
-- The database holds the rule, not the site:
--   1. perfis.dono is unique (the migration stops, listing the accounts, if any account has two profiles);
--   2. a trigger on auth.users creates the profile when the account is created (invite, script or sign-up);
--   3. accounts that exist today without a profile get one now;
--   4. signed-in people can no longer create or delete profiles, only read and edit their own.
-- A new profile starts paused (ativo = false): the robot only searches for it after the person fills "Meu perfil"
-- and switches it on, so an empty profile never spends a run.

-- ---------------------------------------------------------------- 1. fail loudly on duplicates
do $$
declare
  duplicated text;
begin
  select string_agg(format('%s (%s profiles)', coalesce(u.email, p.dono::text), p.total), ', ' order by u.email)
    into duplicated
    from (select dono, count(*) as total from public.perfis group by dono having count(*) > 1) p
    left join auth.users u on u.id = p.dono;
  if duplicated is not null then
    raise exception 'one profile per account: these accounts have more than one profile: %', duplicated
      using hint = 'Merge or delete the extra profiles by hand (their jobs go with them), then run the migration again.';
  end if;
end
$$;

alter table public.perfis add constraint perfis_dono_key unique (dono);
-- the unique constraint has its own index
drop index public.perfis_dono_idx;

-- ---------------------------------------------------------------- 2. profile created with the account
-- Name: the name the identity provider gave (Google sends full_name/name), else the part of the e-mail before "@".
create function public.profile_name_for(account auth.users) returns text
language sql immutable set search_path = '' as $$
  select left(coalesce(
    nullif(trim(account.raw_user_meta_data ->> 'full_name'), ''),
    nullif(trim(account.raw_user_meta_data ->> 'name'), ''),
    nullif(trim(split_part(coalesce(account.email, ''), '@', 1)), ''),
    'Meu perfil'
  ), 80);
$$;

create function public.create_account_profile() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  insert into public.perfis (dono, nome, ativo)
  values (new.id, public.profile_name_for(new), false)
  on conflict (dono) do nothing;
  return new;
end;
$$;

revoke all on function public.create_account_profile() from public, anon, authenticated;
revoke all on function public.profile_name_for(auth.users) from public, anon, authenticated;

create trigger account_profile after insert on auth.users
  for each row execute function public.create_account_profile();

-- ---------------------------------------------------------------- 3. accounts without a profile today
insert into public.perfis (dono, nome, ativo)
select u.id, public.profile_name_for(u), false
  from auth.users u
 where not exists (select 1 from public.perfis p where p.dono = u.id);

-- ---------------------------------------------------------------- 4. read and edit only
drop policy "perfis: dono cria" on public.perfis;
drop policy "perfis: dono apaga" on public.perfis;
revoke insert, delete on public.perfis from authenticated;
