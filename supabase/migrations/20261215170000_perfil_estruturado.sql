-- "Meu Perfil" em seções, editado pelo site. O robô continua lendo só perfis.perfil (texto), que o site gera
-- a partir destas seções. Nulo = perfil antigo, só com o texto (o site lê o texto ao abrir o formulário).
-- Sem mudança de grant: authenticated já tem select/insert/update em public.perfis inteira (tabela, não colunas),
-- e a RLS por dono vale para a linha toda.
alter table public.perfis add column perfil_estruturado jsonb;
