-- The owner's decisions on the track rules (2026-12-21), from the questions in
-- docs/research/match-disagreements-2026-12-17.md. "Only the job's main track makes it related" is code
-- (api/app/modules/matching/decision.py, _near_main). "Backend related to the data tracks" was measured and
-- dropped: it let through ~330 backend jobs Claude refused to catch ~80 it accepted (Profile B 91% -> 80%,
-- Profile C 90% -> 72%).

-- "Arquitetura" in a data profile means data architecture only: a data architect title is Engenharia de Dados,
--  checked before the generic architecture rule (110). A profile that asks for "Arquiteto de Dados" then wants
--  Engenharia de Dados, not every architect (software, security, cloud, solutions).
insert into public.track_rules (track_id, position, kind, exclusive, pattern) values
  ('data_engineering', 105, 'title', false,
   'arquitet\w*( de)?( solucoes| solucao)?( de)? (dados|big data)|data( (and|&|e) (ai|analytics))?( solutions?)? architect|lakehouse architect');

-- ...and an architect of anything else no longer serves a data engineering profile
delete from public.track_neighbors where track_id = 'architecture' and neighbor_id = 'data_engineering';
