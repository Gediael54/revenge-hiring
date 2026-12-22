-- Step 2 of docs/plan.md, "funções correlatas": DEFAULT PENDING OWNER CONFIRMATION.
--
-- Profile C asks for data analysis, data engineering and BI "and related roles"; Claude accepted 101 AI, ML and data
-- science jobs the track rule refused (measured on 2026-12-16). Until the owner confirms which tracks are related,
-- the default is: every data track (data analysis and BI, data engineering, analytics engineering) is 'related' to
-- every AI track (data science and ML, AI and agents), in both directions. A related job still matches, with the
-- related_penalty setting less, and the site shows the chip "função próxima".
--
-- Most pairs were seeded by 20261216120000_match_rules.sql; this lists the whole default so it reads in one place
-- and only adds the missing ones. A pair already stored (as 'serves', or edited by an admin) is left as it is.
-- To change the default after the owner's review: edit the rows of track_neighbors, no deploy needed.

insert into public.track_neighbors (track_id, neighbor_id, closeness) values
  -- job in a data track -> profile wanting an AI track
  ('data_analysis_bi', 'data_science_ml', 'related'),
  ('data_analysis_bi', 'ai_agents', 'related'),
  ('data_engineering', 'data_science_ml', 'related'),
  ('data_engineering', 'ai_agents', 'related'),
  ('analytics_engineering', 'data_science_ml', 'related'),
  ('analytics_engineering', 'ai_agents', 'related'),
  -- job in an AI track -> profile wanting a data track
  ('data_science_ml', 'data_analysis_bi', 'related'),
  ('data_science_ml', 'data_engineering', 'related'),
  ('data_science_ml', 'analytics_engineering', 'related'),
  ('ai_agents', 'data_analysis_bi', 'related'),
  ('ai_agents', 'data_engineering', 'related'),
  ('ai_agents', 'analytics_engineering', 'related')
on conflict (track_id, neighbor_id) do nothing;
