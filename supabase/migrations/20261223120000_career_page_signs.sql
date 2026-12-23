-- Step 9 of docs/plan.md: adding a career site goes through the API. The words that say "this page lists jobs" were
-- a list in the site's code (web/lib/careerSites.ts); the backend's collection module reads them from here.
-- Each pattern is a whole word or expression, matched on the page's visible text, ignoring case.
create table public.career_page_signs (
  pattern text primary key check (length(trim(pattern)) > 0)
);
alter table public.career_page_signs enable row level security;
revoke all on public.career_page_signs from anon, authenticated;
grant select on public.career_page_signs to authenticated;
create policy "signed in users read" on public.career_page_signs for select to authenticated using (true);

insert into public.career_page_signs (pattern) values
  ('vagas?'), ('jobs?'), ('careers?'), ('carreiras?'), ('oportunidades?'), ('trabalhe conosco'), ('join us'),
  ('open positions?'), ('candidat\w*'), ('apply'), ('recrutamento');
