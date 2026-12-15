-- "Vagas por dia" = 0 passa a significar sem limite, e vira o padrão.
alter table public.perfis alter column max_vagas_dia set default 0;
