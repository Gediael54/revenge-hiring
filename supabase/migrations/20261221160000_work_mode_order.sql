-- The work mode filter shows its options in table order: Remoto, Híbrido, Presencial (as the site always did).
-- "Hybrid wins over remote" ("Remoto ou híbrido" asks for the office some days) moves into the remote pattern:
-- remote only when the text does not say hybrid. Same labels for the 3,268 production jobs.
update public.job_label_rules set position = position + 1000 where facet = 'work_mode';
update public.job_label_rules
   set position = 10, pattern = '\A(?![\s\S]*(?:hibrid|hybrid))[\s\S]*?(?:remot|home ?office|anywhere|teletrabalho|wfh)'
 where facet = 'work_mode' and label = 'Remoto';
update public.job_label_rules set position = 20 where facet = 'work_mode' and label = 'Híbrido';
update public.job_label_rules set position = 30 where facet = 'work_mode' and label = 'Presencial';
