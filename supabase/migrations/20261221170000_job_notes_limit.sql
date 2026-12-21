-- The longest note a job keeps (PATCH /jobs/{id} cuts it here; the site cut it at 5,000 characters).
alter table public.job_list_settings drop constraint job_list_settings_key_check;
alter table public.job_list_settings add constraint job_list_settings_key_check check (key in (
  'not_informed_label', 'contract_other_label', 'unknown_company_label', 'unknown_platform_label',
  'contract_not_informed_pattern', 'benefits_not_informed_pattern', 'health_benefit_key',
  'yearly_salary_pattern', 'min_salary_value', 'max_notes_chars'));
insert into public.job_list_settings (key, value) values ('max_notes_chars', '5000');
