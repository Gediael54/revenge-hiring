-- Step 4 of docs/plan.md: the person corrects the translated lines of the profile ("Meu perfil" > traduções).
-- The robot only adds the lines that are missing, so what the person wrote is never replaced by it.
alter table public.profile_translations add column edited boolean not null default false;

-- a line is found by its text: only what it says can change
grant insert (perfil_id, language, source, text, edited), update (text, edited) on public.profile_translations to authenticated;

create policy "profile_translations: owner adds" on public.profile_translations for insert to authenticated
  with check (exists (select 1 from public.perfis p where p.id = perfil_id and p.dono = (select auth.uid())));
create policy "profile_translations: owner corrects" on public.profile_translations for update to authenticated
  using (exists (select 1 from public.perfis p where p.id = perfil_id and p.dono = (select auth.uid())))
  with check (exists (select 1 from public.perfis p where p.id = perfil_id and p.dono = (select auth.uid())));
