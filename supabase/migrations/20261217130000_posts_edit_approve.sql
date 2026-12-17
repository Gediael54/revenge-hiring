-- LinkedIn posts (plan step 6): the owner edits a draft's text, approves it, marks it as published and types in the
-- numbers LinkedIn shows (likes, comments, views). See docs/posts.md, section "Edit, approve and measure".
--   post_transitions   which status changes a person may make, and the button that makes each (rules as data)
--   posts              statuses 'approved' and 'published', published_on, edited_at, status_changed_at
--   post_metrics       the numbers typed in after publishing, one row per post and day measured (history)
-- Every write stays limited to the owner of the post's profile; the robot (service role) is not affected.

-- ---------------------------------------------------------------- statuses and the changes a person may make
alter table public.posts drop constraint posts_status_check;
alter table public.posts
  add constraint posts_status_check check (status in ('draft', 'approved', 'published', 'rejected')),
  add column published_on      date,          -- the day the person published it on LinkedIn
  add column edited_at         timestamptz,   -- last time the person changed the text (set by the trigger below)
  add column status_changed_at timestamptz,   -- last status change by the person (set by the trigger below)
  add constraint posts_published_on check ((status = 'published') = (published_on is not null));

create table public.post_transitions (
  from_status text not null check (from_status in ('draft', 'approved', 'published', 'rejected')),
  to_status   text not null check (to_status in ('draft', 'approved', 'published', 'rejected')),
  position    integer not null,
  label       text not null check (length(trim(label)) > 0),   -- the button on /publicacoes/[id]
  primary key (from_status, to_status),
  check (from_status <> to_status)
);

-- 'rejected' is also what the robot stores for a draft that failed the rules: nothing leaves it (a discarded draft
-- is not offered again). Marking as published asks for the date; there is no way back from it, but the date can be
-- corrected while the post is published.
insert into public.post_transitions (from_status, to_status, position, label) values
  ('draft', 'approved', 10, 'Aprovar'),
  ('draft', 'rejected', 20, 'Descartar'),
  ('approved', 'published', 30, 'Marcar como publicada'),
  ('approved', 'draft', 40, 'Voltar a editar');

alter table public.post_transitions enable row level security;
revoke all on public.post_transitions from anon, authenticated;
grant select on public.post_transitions to authenticated;
create policy "signed in users read" on public.post_transitions for select to authenticated using (true);

-- ---------------------------------------------------------------- what the owner may change on a post
-- Column privileges say which columns; the RLS policy says whose rows (the owner's); the trigger says when (the text
-- only while a draft, the status only along post_transitions, the date only on a published post and never in the
-- future or before the draft existed). rule_results is written by the site after it checks the edited text against
-- post_rules (web/lib/posts/rules.ts); it only changes what the owner sees on their own post.
grant update (title, subtitle, body, rule_results, status, published_on) on public.posts to authenticated;

drop policy "posts: owner of the profile fills the image" on public.posts;
create policy "posts: owner of the profile updates" on public.posts for update to authenticated
  using (exists (select 1 from public.perfis p where p.id = perfil_id and p.dono = (select auth.uid())))
  with check (exists (select 1 from public.perfis p where p.id = perfil_id and p.dono = (select auth.uid())));

create function public.posts_person_update() returns trigger
  language plpgsql
  set search_path = ''
as $$
begin
  -- the robot (service_role) and migrations are not people: no checks
  if current_user not in ('authenticated', 'anon') then
    return new;
  end if;
  if (new.title, new.subtitle, new.body, new.rule_results)
       is distinct from (old.title, old.subtitle, old.body, old.rule_results) then
    if old.status <> 'draft' then
      raise exception 'only a draft can be edited (status %)', old.status using errcode = '42501';
    end if;
    new.edited_at := now();
  end if;
  if new.status is distinct from old.status then
    if not exists (select 1 from public.post_transitions t
                    where t.from_status = old.status and t.to_status = new.status) then
      raise exception 'status change % -> % is not allowed', old.status, new.status using errcode = '42501';
    end if;
    new.status_changed_at := now();
  end if;
  if new.published_on is distinct from old.published_on and new.published_on is not null
     and (new.published_on > current_date or new.published_on < old.created_on) then
    raise exception 'published_on must be between the draft''s day and today' using errcode = '22023';
  end if;
  return new;
end;
$$;

create trigger posts_person_update before update on public.posts
  for each row execute function public.posts_person_update();

-- ---------------------------------------------------------------- numbers typed in after publishing
-- A table (not columns on posts) so the history stays: likes on day 1 and day 7 tell how a post grew. One row per
-- post and day; typing again on the same day corrects that day's row.
create table public.post_metrics (
  id          bigint generated always as identity primary key,
  post_id     bigint not null references public.posts (id) on delete cascade,
  measured_on date not null,
  likes       integer not null check (likes between 0 and 10000000),
  comments    integer not null check (comments between 0 and 10000000),
  views       integer not null check (views between 0 and 1000000000),
  created_at  timestamptz not null default now(),
  unique (post_id, measured_on)
);
create index post_metrics_post on public.post_metrics (post_id, measured_on desc);

alter table public.post_metrics enable row level security;
revoke all on public.post_metrics from anon, authenticated;
grant select, delete on public.post_metrics to authenticated;
grant insert (post_id, measured_on, likes, comments, views) on public.post_metrics to authenticated;
grant update (likes, comments, views) on public.post_metrics to authenticated;

-- the post's owner reads and removes the numbers of their posts
create policy "post_metrics: owner reads" on public.post_metrics for select to authenticated
  using (exists (select 1 from public.posts x join public.perfis p on p.id = x.perfil_id
                  where x.id = post_id and p.dono = (select auth.uid())));
create policy "post_metrics: owner deletes" on public.post_metrics for delete to authenticated
  using (exists (select 1 from public.posts x join public.perfis p on p.id = x.perfil_id
                  where x.id = post_id and p.dono = (select auth.uid())));
-- and writes them only for a published post, measured between the day it was published and today
create policy "post_metrics: owner writes on a published post" on public.post_metrics for insert to authenticated
  with check (exists (select 1 from public.posts x join public.perfis p on p.id = x.perfil_id
                       where x.id = post_id and p.dono = (select auth.uid()) and x.status = 'published'
                         and measured_on between x.published_on and current_date));
create policy "post_metrics: owner corrects on a published post" on public.post_metrics for update to authenticated
  using (exists (select 1 from public.posts x join public.perfis p on p.id = x.perfil_id
                  where x.id = post_id and p.dono = (select auth.uid()) and x.status = 'published'))
  with check (exists (select 1 from public.posts x join public.perfis p on p.id = x.perfil_id
                       where x.id = post_id and p.dono = (select auth.uid()) and x.status = 'published'));
