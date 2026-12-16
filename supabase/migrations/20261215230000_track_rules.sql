-- Job tracks ("frentes") as data: the rules that classify a job title, editable without a deploy.
-- Read by the robot (src/vagas/engines/tracks.py) and by the site (web/lib/tracks.ts). Everyone signed in reads;
-- only admins write (admin screen, phase 1c).

create table public.tracks (
  id           text primary key check (id ~ '^[a-z][a-z0-9_]*$'),
  label        text not null unique check (length(trim(label)) > 0),   -- shown to users
  catalog_area text,                 -- catalog area whose stack votes for this track when the title is vague
  is_fallback  boolean not null default false   -- the track of a job no rule matches
);
create unique index tracks_one_fallback on public.tracks (is_fallback) where is_fallback;

-- ordered rules over the normalized title (lowercase, no accents, "(a)" removed); the first match wins.
-- kind 'generic' rules only apply after the stack vote. An exclusive track, when it is the title's track,
-- is the job's only track ("AI Marketing" is marketing, not AI) unless the title names a tech role.
create table public.track_rules (
  id        bigint generated always as identity primary key,
  track_id  text not null references public.tracks (id) on delete cascade,
  position  integer not null unique,
  kind      text not null default 'title' check (kind in ('title', 'generic')),
  exclusive boolean not null default false,
  pattern   text not null check (length(pattern) > 0)
);

-- a job in track_id also serves profiles looking for neighbor_id (Full Stack serves Backend)
create table public.track_neighbors (
  track_id    text not null references public.tracks (id) on delete cascade,
  neighbor_id text not null references public.tracks (id) on delete cascade,
  primary key (track_id, neighbor_id),
  check (track_id <> neighbor_id)
);

-- a title in from_track that also matches pattern is in to_track instead ("Java / Angular" is Full Stack)
create table public.track_promotions (
  from_track_id text not null references public.tracks (id) on delete cascade,
  to_track_id   text not null references public.tracks (id) on delete cascade,
  pattern       text not null check (length(pattern) > 0),
  primary key (from_track_id, to_track_id)
);

create table public.track_settings (
  key   text primary key check (key in ('tech_role_pattern')),
  value text not null
);

do $$
declare t text;
begin
  foreach t in array array['tracks', 'track_rules', 'track_neighbors', 'track_promotions', 'track_settings'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on public.%I from anon, authenticated', t);
    execute format('grant select on public.%I to authenticated', t);
    execute format('create policy "signed in users read" on public.%I for select to authenticated using (true)', t);
  end loop;
end $$;

-- initial rules (moved from config/frentes.yaml)
insert into public.tracks (id, label, catalog_area, is_fallback) values
  ('other', 'Outras áreas', null, true),
  ('design', 'Design', null, false),
  ('product_agile', 'Produto e Agilidade', null, false),
  ('it_support', 'Suporte de TI', null, false),
  ('full_stack', 'Full Stack', null, false),
  ('mobile', 'Mobile', null, false),
  ('front_end', 'Front-end', null, false),
  ('qa_testing', 'QA e Testes', null, false),
  ('security', 'Segurança', null, false),
  ('erp_platforms', 'ERP e Plataformas (SAP, ServiceNow…)', null, false),
  ('architecture', 'Arquitetura', 'arquitetura', false),
  ('analytics_engineering', 'Analytics Engineering', 'analytics_engineering', false),
  ('data_science_ml', 'Ciência de Dados e ML', 'ciencia_de_dados_ml', false),
  ('data_engineering', 'Engenharia de Dados', 'engenharia_de_dados', false),
  ('ai_agents', 'IA e Agentes', 'ia_agentes_llm', false),
  ('data_analysis_bi', 'Análise de Dados e BI', 'analise_de_dados_bi', false),
  ('devops_sre_cloud', 'DevOps, SRE e Cloud', 'plataforma_devops_sre', false),
  ('backend', 'Backend', 'backend', false);

insert into public.track_rules (track_id, position, kind, exclusive, pattern) values
  ('other', 10, 'title', true, 'marketing|\bseo\b|vendas|comercial|executiv\w* de contas|account (executive|manager)|advogad|juridic|enfermag|naval|tutor|auxiliar|atendimento|servico ao cliente|customer success|recursos humanos|\brh\b|gente &|recrutador|blindados|logistic|financeiro|contab|auditor|compras'),
  ('design', 20, 'title', true, 'designer|\bux\b|\bui/ux\b|design de produto'),
  ('product_agile', 30, 'title', true, 'product (owner|manager)|project manager|gerente de (produto|projetos?)|\bpo\b|\bpm\b|scrum|agile|agilista|produto digital|implementation lead'),
  ('it_support', 40, 'title', true, 'suporte|help ?desk|service desk|sharepoint|\bm365\b|workplace'),
  ('full_stack', 50, 'title', false, 'full[\s-]?stack'),
  ('mobile', 60, 'title', false, '\bmobile\b|android|\bios\b|flutter|react native|swift\b'),
  ('front_end', 70, 'title', false, 'front[\s-]?end|\breact\b|angular|\bvue\b|\bui developer|desenvolvedor(a)? web\b'),
  ('qa_testing', 80, 'title', false, '\bqa\b|quality assurance|\bsdet\b|\btest(e|es|er|ing)?\b|qualidade de software'),
  ('security', 90, 'title', false, 'seguranca|security|cyber|appsec|\bsoc\b|pentest|\biam\b'),
  ('erp_platforms', 100, 'title', false, '\bsap\b|servicenow|salesforce|totvs|protheus|\berp\b|dynamics|oracle (ebs|apex)|outsystems|low[\s-]?code'),
  ('architecture', 110, 'title', false, 'arquitet|architect'),
  ('analytics_engineering', 120, 'title', false, 'analytics engineer'),
  ('data_science_ml', 130, 'title', false, 'cientista de dados|data scien|machine learning|\bml\b|mlops|estatistic|modelagem estatistica'),
  ('data_engineering', 140, 'title', false, 'engenh\w*( de)? dados|data engineer|engenharia de dados|\betl\b|dataops|big data|data platform|plataforma de dados|banco de dados|database|\bdba\b|\bdbre\b|(tech lead|lider|arquitet\w*) de dados|confiabilidade de dados'),
  ('ai_agents', 150, 'title', false, '\bia\b|\bai\b|\bllm|agente|genai|inteligencia artificial|\bprompt'),
  ('data_analysis_bi', 160, 'title', false, 'analista de dados|data analy|\bbi\b|business intelligence|power ?bi|\banalytics\b'),
  ('devops_sre_cloud', 170, 'title', false, 'devops|\bsre\b|site reliability|\bcloud\b|infraestrutura|\binfra\b|platform engineer|engenh\w* de plataforma|kubernetes|devsecops'),
  ('backend', 180, 'title', false, 'analista (de )?(desenvolvimento de )?sistemas|analista desenvolvedor|back[\s-]?end|\bjava\b|\.net|\bc#|python|node|golang|\bgo\b|\bphp\b|ruby|kotlin|rust|scala|elixir|desenvolvedor|developer|programador|engenh\w* de software|software (engineer|development)|engenharia de software|forward deployed|\bfde\b|\bdev\b'),
  ('data_analysis_bi', 910, 'generic', false, 'dados|\bdata\b');

insert into public.track_neighbors (track_id, neighbor_id) values
  ('full_stack', 'backend'),
  ('analytics_engineering', 'data_engineering'),
  ('analytics_engineering', 'data_analysis_bi'),
  ('data_engineering', 'analytics_engineering'),
  ('architecture', 'backend'),
  ('architecture', 'data_engineering');

insert into public.track_settings (key, value) values
  ('tech_role_pattern', 'analista de dados|engenh\w* (de )?(software|dados|inteligencia|ia|machine|plataforma)|desenvolvedor|developer|programador|cientista|power ?bi|foco em dados|\bsql\b|python');

insert into public.track_promotions (from_track_id, to_track_id, pattern) values
  ('front_end', 'full_stack', '\bjava\b|\.net|\bc#|python|node|golang|\bphp\b|ruby');
