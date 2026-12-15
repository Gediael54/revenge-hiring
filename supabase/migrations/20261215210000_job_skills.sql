-- Skills the job asks for, each marked as present in the profile or not: [{"nome": "...", "tem": true}].
alter table public.vagas add column competencias_vaga jsonb;
