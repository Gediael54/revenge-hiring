-- Editing the track rules on the site (step 1 of docs/plan.md). Who administers is marked in the account's
-- app_metadata ({"role": "admin"}), which only the project's owner changes (dashboard or service key) and which
-- comes signed in the person's token. Everyone signed in still reads the rules.
--
-- To make someone an administrator (takes effect when their token is renewed, within the hour, or at the next login):
--   update auth.users set raw_app_meta_data = coalesce(raw_app_meta_data, '{}') || '{"role": "admin"}' where id = '...';

create function public.is_admin() returns boolean
language sql stable set search_path = '' as $$
  select coalesce(auth.jwt() -> 'app_metadata' ->> 'role', '') = 'admin'
$$;
revoke execute on function public.is_admin() from public, anon;
grant execute on function public.is_admin() to authenticated;

do $$
declare t text;
begin
  foreach t in array array['tracks', 'track_rules', 'track_neighbors', 'track_promotions', 'track_settings'] loop
    execute format('grant insert, update, delete on public.%I to authenticated', t);
    execute format('create policy "admins insert" on public.%I for insert to authenticated with check ((select public.is_admin()))', t);
    execute format('create policy "admins update" on public.%I for update to authenticated using ((select public.is_admin())) with check ((select public.is_admin()))', t);
    execute format('create policy "admins delete" on public.%I for delete to authenticated using ((select public.is_admin()))', t);
  end loop;
end $$;

-- Replaces the whole set in one transaction: the robot and the API never read half of a change. Runs as the caller,
-- so the policies above apply; the API checks the rules (patterns, names) before calling it.
create function public.save_track_rules(draft jsonb) returns void
language plpgsql set search_path = '' as $$
begin
  if not public.is_admin() then
    raise exception 'only administrators edit the track rules' using errcode = '42501';
  end if;
  delete from public.tracks where true;  -- rules, neighbors and promotions go with it (on delete cascade)
  insert into public.tracks (id, label, catalog_area, is_fallback)
    select t.id, t.label, t.catalog_area, t.is_fallback
      from jsonb_to_recordset(draft -> 'tracks') as t (id text, label text, catalog_area text, is_fallback boolean);
  if not exists (select 1 from public.tracks where is_fallback) then
    raise exception 'the track of a job no rule matches is missing' using errcode = '23514';
  end if;
  insert into public.track_rules (track_id, position, kind, exclusive, pattern)
    select r.track_id, r.position, r.kind, r.exclusive, r.pattern
      from jsonb_to_recordset(draft -> 'rules')
        as r (track_id text, position integer, kind text, exclusive boolean, pattern text);
  insert into public.track_neighbors (track_id, neighbor_id, closeness)
    select n.track_id, n.neighbor_id, n.closeness
      from jsonb_to_recordset(draft -> 'neighbors') as n (track_id text, neighbor_id text, closeness text);
  insert into public.track_promotions (from_track_id, to_track_id, pattern)
    select p.from_track_id, p.to_track_id, p.pattern
      from jsonb_to_recordset(draft -> 'promotions') as p (from_track_id text, to_track_id text, pattern text);
  insert into public.track_settings (key, value)
    select s.key, s.value from jsonb_to_recordset(draft -> 'settings') as s (key text, value text)
    on conflict (key) do update set value = excluded.value;
end $$;
revoke execute on function public.save_track_rules(jsonb) from public, anon;
grant execute on function public.save_track_rules(jsonb) to authenticated;
