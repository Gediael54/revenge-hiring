-- Step 4 of docs/plan.md: the profile's lines in the other language, so a job in another language than the profile is
-- written by the engines too. One row per line, found by the text it was translated from: a line that changes in the
-- profile has no translation until the robot writes a new one, and the lines that did not change keep theirs.
create table public.profile_translations (
  perfil_id   uuid not null references public.perfis (id) on delete cascade,
  language    text not null check (language in ('pt', 'en')),  -- the language of "text"
  source_hash text generated always as (md5(source)) stored,   -- a long line does not fit in an index
  source      text not null check (source <> ''),
  text        text not null check (text <> ''),
  created_at  timestamptz not null default now(),
  primary key (perfil_id, language, source_hash)
);

alter table public.profile_translations enable row level security;
-- Supabase grants everything on new tables by default: take it all back, then give only what the policy covers.
-- Only the robot (service_role) writes.
revoke all on public.profile_translations from anon, authenticated;
grant select on public.profile_translations to authenticated;

create policy "profile_translations: owner reads" on public.profile_translations for select to authenticated
  using (exists (select 1 from public.perfis p where p.id = perfil_id and p.dono = (select auth.uid())));
