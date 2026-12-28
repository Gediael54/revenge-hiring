-- Editing the technologies and areas on the site (step 1 of docs/plan.md): the same administrators as the track rules
-- (public.is_admin, 20261228190000_track_rules_admin.sql). Everyone signed in still reads them. The groups
-- (catalog_track_groups) are not edited there: their names are values stored in vagas.frente.

do $$
declare t text;
begin
  foreach t in array array['catalog_areas', 'catalog_area_titles', 'catalog_area_keywords', 'catalog_area_search_terms',
                           'technology_synonyms', 'technology_implications', 'technology_case_sensitive'] loop
    execute format('grant insert, update, delete on public.%I to authenticated', t);
    execute format('create policy "admins insert" on public.%I for insert to authenticated with check ((select public.is_admin()))', t);
    execute format('create policy "admins update" on public.%I for update to authenticated using ((select public.is_admin())) with check ((select public.is_admin()))', t);
    execute format('create policy "admins delete" on public.%I for delete to authenticated using ((select public.is_admin()))', t);
  end loop;
end $$;

-- Replaces the whole set in one transaction ({table: rows}). Runs as the caller, so the policies above apply; the API
-- checks the draft before calling it.
create function public.save_catalog(draft jsonb) returns void
language plpgsql set search_path = '' as $$
begin
  if not public.is_admin() then
    raise exception 'only administrators edit the catalog' using errcode = '42501';
  end if;
  if coalesce(jsonb_array_length(draft -> 'catalog_areas'), 0) = 0 then
    raise exception 'the catalog needs at least one area' using errcode = '23514';
  end if;
  delete from public.catalog_areas where true;  -- titles, keywords and search terms go with it (on delete cascade)
  insert into public.catalog_areas (id, position, label, description, track_group, resume_label_pt, resume_label_en)
    select a.id, a.position, a.label, a.description, a.track_group, a.resume_label_pt, a.resume_label_en
      from jsonb_to_recordset(draft -> 'catalog_areas')
        as a (id text, position integer, label text, description text, track_group text, resume_label_pt text,
              resume_label_en text);
  insert into public.catalog_area_titles (area_id, position, title)
    select t.area_id, t.position, t.title
      from jsonb_to_recordset(draft -> 'catalog_area_titles') as t (area_id text, position integer, title text);
  insert into public.catalog_area_keywords (area_id, position, keyword)
    select k.area_id, k.position, k.keyword
      from jsonb_to_recordset(draft -> 'catalog_area_keywords') as k (area_id text, position integer, keyword text);
  insert into public.catalog_area_search_terms (area_id, position, term)
    select s.area_id, s.position, s.term
      from jsonb_to_recordset(draft -> 'catalog_area_search_terms') as s (area_id text, position integer, term text);
  delete from public.technology_synonyms where true;
  insert into public.technology_synonyms (canonical, position, form)
    select s.canonical, s.position, s.form
      from jsonb_to_recordset(draft -> 'technology_synonyms') as s (canonical text, position integer, form text);
  delete from public.technology_implications where true;
  insert into public.technology_implications (skill, implied)
    select i.skill, i.implied
      from jsonb_to_recordset(draft -> 'technology_implications') as i (skill text, implied text);
  delete from public.technology_case_sensitive where true;
  insert into public.technology_case_sensitive (term)
    select c.term from jsonb_to_recordset(draft -> 'technology_case_sensitive') as c (term text);
end $$;
revoke execute on function public.save_catalog(jsonb) from public, anon;
grant execute on function public.save_catalog(jsonb) to authenticated;
