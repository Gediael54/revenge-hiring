-- Vagas que ficam velhas sem ação viram "Arquivada" (some da lista padrão, mas continua no banco para o robô
-- não reavaliar a mesma vaga). O robô aplica a regra a cada execução.
alter table public.vagas drop constraint vagas_status_check;
alter table public.vagas add constraint vagas_status_check
  check (status in ('Nova', 'Candidatei', 'Entrevista', 'Proposta', 'Encerrada', 'Descartada', 'Não aderente', 'Arquivada'));
create index vagas_status_coletada_idx on public.vagas (status, coletada_em);
