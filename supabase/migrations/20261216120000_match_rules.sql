-- Step 2 of docs/plan.md: the match decision without AI.
--
-- 1. "Funções correlatas": a neighbor pair is either 'serves' (the job counts as the wanted track: Full Stack
--    serves Backend) or 'related' (the job is only near it: an AI job for a data engineering profile). A related
--    job still matches, with related_penalty points less, and the site shows the chip "função próxima".
-- 2. Rule gaps measured against Claude's decisions on 2026-12-16.
-- 3. Each job stores the engine rule that decided it and its score (src/vagas/engines/scoring.py RULE_LABELS).

alter table public.track_neighbors
  add column closeness text not null default 'serves' check (closeness in ('serves', 'related'));

alter table public.track_settings drop constraint track_settings_key_check;
alter table public.track_settings
  add constraint track_settings_key_check check (key in ('tech_role_pattern', 'related_penalty'));

insert into public.track_settings (key, value) values ('related_penalty', '15');

-- job track -> the wanted track it is near
insert into public.track_neighbors (track_id, neighbor_id, closeness) values
  ('ai_agents', 'data_science_ml', 'related'),
  ('ai_agents', 'data_engineering', 'related'),
  ('ai_agents', 'data_analysis_bi', 'related'),
  ('ai_agents', 'backend', 'related'),
  ('data_science_ml', 'ai_agents', 'related'),
  ('data_science_ml', 'data_engineering', 'related'),
  ('data_science_ml', 'data_analysis_bi', 'related'),
  ('data_science_ml', 'analytics_engineering', 'related'),
  ('data_engineering', 'data_science_ml', 'related'),
  ('data_engineering', 'ai_agents', 'related'),
  ('data_engineering', 'data_analysis_bi', 'related'),
  ('data_analysis_bi', 'data_engineering', 'related'),
  ('data_analysis_bi', 'data_science_ml', 'related'),
  ('data_analysis_bi', 'analytics_engineering', 'related'),
  ('backend', 'full_stack', 'related'),
  ('front_end', 'full_stack', 'related'),
  ('full_stack', 'front_end', 'related'),
  ('mobile', 'front_end', 'related'),
  ('architecture', 'devops_sre_cloud', 'related');

-- "Desenvolvedor ServiceNow" is platform work: when the title's track is ERP, "desenvolvedor" no longer adds Backend
insert into public.track_promotions (from_track_id, to_track_id, pattern) values
  ('backend', 'erp_platforms', '\bsap\b|servicenow|salesforce|totvs|protheus|\berp\b|dynamics|outsystems|low[\s-]?code');

-- pre-sales is a sales role, not a tech one
update public.track_rules set pattern = pattern || '|pre[\s-]?vendas|pre[\s-]?sales'
  where track_id = 'other' and position = 10;
-- "Data Center Engineer" is infrastructure, not BI through the generic "data" rule
update public.track_rules set pattern = 'data ?cent(er|re)|' || pattern
  where track_id = 'devops_sre_cloud' and position = 170;
-- "Power BI" alone no longer makes a title a tech role: "Analista Financeiro - Power BI" is finance
update public.track_settings set value = replace(value, '|power ?bi', '') where key = 'tech_role_pattern';

alter table public.vagas
  add column match_rule  text not null default '',
  add column match_score smallint check (match_score between 0 and 100);
