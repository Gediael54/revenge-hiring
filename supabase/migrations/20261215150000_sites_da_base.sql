-- Sites de carreira: a base do robô (fontes automáticas e páginas da configuração) aparece na mesma lista,
-- sincronizada pelo robô a cada execução. Linhas da base não têm autor (criado_por nulo) e ninguém as apaga
-- pela página; as que as pessoas cadastram continuam com autor.

alter table public.sites_carreira alter column criado_por drop not null;
alter table public.sites_carreira alter column criado_por drop default;
alter table public.sites_carreira alter column criado_por set default auth.uid();

-- 'Página (Claude)': o Claude abre a página e lista as vagas. Outros valores (Greenhouse, Gupy, Workday…)
-- são fontes com API, coletadas direto pelo robô; aparecem aqui só para mostrar a base completa.
alter table public.sites_carreira add column sistema text not null default 'Página (Claude)';
alter table public.sites_carreira add column da_base boolean not null default false;

create index sites_carreira_sistema_idx on public.sites_carreira (sistema);

-- o usuário continua cadastrando só empresa e url; sistema e da_base ficam com o padrão
revoke update (empresa, url, ativo) on public.sites_carreira from authenticated;
grant update (empresa, url, ativo) on public.sites_carreira to authenticated;
