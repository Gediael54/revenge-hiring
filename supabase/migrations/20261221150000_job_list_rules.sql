-- Step 9 of docs/plan.md: the job list's labels as data. Until now the site computed them with lists written in
-- its code (web/lib/jobFields.ts, beneficios.ts, vagas.ts); the backend's jobs module reads these tables
-- (ListingRules.from_rows) and the site only shows what the API answers.
-- Every pattern runs on the plain text of its field (lowercase, accent-free) with ASCII word boundaries. Seeded
-- with the site's lists as they were; checked on the 3,268 production jobs (same labels for every job).

create table public.job_label_rules (
  facet    text not null check (facet in ('level', 'work_mode', 'contract', 'benefit', 'platform')),
  position integer not null,
  label    text not null check (length(trim(label)) > 0),  -- what the list and its filter show
  key      text check (key ~ '^[a-z][a-z0-9_]*$'),         -- benefits: the id the filter keeps in the browser
  pattern  text not null check (length(pattern) > 0),
  primary key (facet, position),
  check ((facet = 'benefit') = (key is not null))
);
comment on table public.job_label_rules is
  'level, contract, benefit: every matching label; work_mode, platform: the first one; none: job_list_settings';

-- the monthly salary up to max_monthly (inclusive) falls in the band; the last band has no ceiling
create table public.salary_bands (
  position    integer primary key,
  label       text not null check (length(trim(label)) > 0),
  max_monthly numeric check (max_monthly > 0)
);

create table public.job_list_settings (
  key   text primary key check (key in (
          'not_informed_label', 'contract_other_label', 'unknown_company_label', 'unknown_platform_label',
          'contract_not_informed_pattern', 'benefits_not_informed_pattern', 'health_benefit_key',
          'yearly_salary_pattern', 'min_salary_value')),
  value text not null check (length(value) > 0)
);

do $$
declare t text;
begin
  foreach t in array array['job_label_rules', 'salary_bands', 'job_list_settings'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('grant select on public.%I to authenticated', t);
    execute format('create policy "signed in users read" on public.%I for select to authenticated using (true)', t);
  end loop;
end $$;

insert into public.job_label_rules (facet, position, label, key, pattern) values
  ('level', 10, 'Estágio', null, 'estagi|intern'),
  ('level', 20, 'Júnior', null, 'junior|\bjr\b|entry|associate'),
  ('level', 30, 'Pleno', null, 'pleno|\bpl\b|mid|intermedi'),
  ('level', 40, 'Sênior', null, 'senior|\bsr\b'),
  ('level', 50, 'Especialista', null, 'especialista|specialist|staff|principal|expert'),
  ('level', 60, 'Liderança', null, 'lead|lider|head|coordena|gerente|manager'),
  -- hybrid wins over remote: "Remoto ou híbrido" asks for the office some days
  ('work_mode', 10, 'Híbrido', null, 'hibrid|hybrid'),
  ('work_mode', 20, 'Remoto', null, 'remot|home ?office|anywhere|teletrabalho|wfh'),
  ('work_mode', 30, 'Presencial', null, 'presencial|on-?site|escritorio|in office'),
  ('contract', 10, 'CLT', null, '\bclt\b'),
  ('contract', 20, 'PJ', null, '\bpj\b|pessoa juridica|contractor|freelanc'),
  ('contract', 30, 'Estágio', null, 'estagi|intern'),
  ('benefit', 10, 'Plano de saúde', 'saude', '(plano de saude|assistencia medica|seguro saude|convenio medico|health insurance|medical)'),
  ('benefit', 20, 'VR / VA', 'alimentacao', '(\bvr\b|\bva\b|vale[ -]refeicao|vale[ -]alimentacao|alimentacao|refeicao|caju|flash|swile|alelo|ticket|sodexo|pluxee|meal|food)'),
  ('benefit', 30, 'Odontológico', 'odonto', 'odonto|dental'),
  ('benefit', 40, 'Seguro de vida', 'vida', 'seguro de vida|life insurance'),
  ('benefit', 50, 'PLR / bônus', 'plr', '\bplr\b|\bppr\b|participacao nos lucros|bonus|profit sharing'),
  ('benefit', 60, 'Gympass / Wellhub', 'academia', 'gympass|wellhub|totalpass|academia|\bgym\b'),
  ('benefit', 70, 'Auxílio home office', 'homeoffice', 'home office|auxilio remoto|teletrabalho|ajuda de custo'),
  ('benefit', 80, 'Previdência', 'previdencia', 'previdencia|pension'),
  ('benefit', 90, 'Day off', 'dayoff', 'day off|folga (?:no )?aniversario'),
  ('benefit', 100, 'Licença estendida', 'licenca', 'licenca (?:maternidade|paternidade|parental) estendida|extended (?:parental|maternity|paternity)'),
  ('benefit', 110, 'Auxílio-creche', 'creche', 'auxilio[ -]creche|childcare'),
  ('benefit', 120, 'Educação / cursos', 'educacao', 'educacao|cursos|certificac|idiomas|universidade corporativa|learning|stipend'),
  ('benefit', 130, 'Ações / equity', 'acoes', 'stock|equity|\bacoes\b|\brsu\b'),
  ('benefit', 140, 'Saúde mental', 'mental', 'zenklub|terapia|saude mental|mental health'),
  -- on the origin without its note in parentheses ("Gupy (Itaú Unibanco)" is "Gupy"); no match: the origin itself
  ('platform', 10, 'Portal da empresa', null, '^portal\b'),
  ('platform', 20, 'Página de carreiras', null, '^pagina de carreiras'),
  ('platform', 30, 'LinkedIn', null, '^linkedin');

insert into public.salary_bands (position, label, max_monthly) values
  (10, 'Até R$ 5 mil', 5000),
  (20, 'R$ 5 a 10 mil', 10000),
  (30, 'R$ 10 a 15 mil', 15000),
  (40, 'R$ 15 a 20 mil', 20000),
  (50, 'Acima de R$ 20 mil', null);

insert into public.job_list_settings (key, value) values
  ('not_informed_label', 'Não informado'),
  ('contract_other_label', 'Outro'),
  ('unknown_company_label', 'Não informada'),
  ('unknown_platform_label', 'Não informada'),
  ('contract_not_informed_pattern', '^nao informad'),
  ('benefits_not_informed_pattern', '^nao informado\.?$'),
  -- the job's plano_saude = 'Sim' gives this benefit even when the benefits text does not name it
  ('health_benefit_key', 'saude'),
  -- a salary written per year is divided by 12
  ('yearly_salary_pattern', '\bano\b|anual|per year|/ ?ano|yearly'),
  -- smaller numbers in a salary text are not amounts ("3 dias", "40 horas")
  ('min_salary_value', '500');
