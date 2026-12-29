-- Dados de teste para o e2e e para os testes de RLS. Rodar com: psql "$DB_URL" -f web/e2e/semear.sql
delete from auth.users where email in ('e2e@teste.local', 'outro@teste.local');
delete from public.career_sites where url in ('https://exemplo.com/carreiras', 'http://127.0.0.1:3000/login');

insert into auth.users (instance_id, id, aud, role, email, email_confirmed_at, raw_app_meta_data, raw_user_meta_data,
                        created_at, updated_at, confirmation_token, recovery_token, email_change, email_change_token_new)
values
  ('00000000-0000-0000-0000-000000000000', '11111111-1111-1111-1111-111111111111', 'authenticated', 'authenticated',
   'e2e@teste.local', now(), '{"provider":"email","providers":["email"],"role":"admin"}', '{}', now(), now(), '', '', '', ''),
  ('00000000-0000-0000-0000-000000000000', '22222222-2222-2222-2222-222222222222', 'authenticated', 'authenticated',
   'outro@teste.local', now(), '{"provider":"email","providers":["email"]}', '{}', now(), now(), '', '', '', '');

insert into auth.identities (id, user_id, provider_id, identity_data, provider, created_at, updated_at)
select gen_random_uuid(), id, id::text, json_build_object('sub', id::text, 'email', email)::jsonb, 'email', now(), now()
from auth.users where email in ('e2e@teste.local', 'outro@teste.local');

-- each account gets its profile from the account_profile trigger; give them fixed ids and test data
update public.profiles as p
   set id = s.id, name = s.name, text = s.text, roles = s.roles, work_modes = '{Remoto}', active = true
  from (values ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa'::uuid, '11111111-1111-1111-1111-111111111111'::uuid, 'E2E',
                'Nome | Pessoa Teste', 'Engenheiro de Dados'),
               ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb'::uuid, '22222222-2222-2222-2222-222222222222'::uuid, 'Outro',
                'Nome | Outra Pessoa', 'Backend')) as s (id, owner_id, name, text, roles)
 where p.owner_id = s.owner_id;

insert into public.vagas (perfil_id, chave_url, url, titulo, empresa, tipo, frente, requisitos, sobre_mim, idioma, curriculo, status, aderente, motivo, match_rule)
values
  ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', 'exemplo.com/1', 'https://exemplo.com/1', 'Engenheiro de Dados Pleno',
   'Empresa Teste', 'Remoto', 'Engenharia de Dados', 'Python, SQL, Airflow', 'Sou engenheiro de dados com Airflow.', 'pt',
   '{"nome":"Pessoa Teste","subtitulo":"Engenheiro de Dados","contatos":[{"texto":"pessoa@teste.local","url":"mailto:pessoa@teste.local"}],
     "resumo":"Engenheiro de dados.","competencias":[{"categoria":"Linguagens","itens":"Python, SQL"}],
     "experiencias":[{"cargo":"Engenheiro de Dados","empresa":"Empresa A","periodo":"2024 - atual","topicos":["Reduzi o SLA de 12h para 11 min"]}],
     "formacao":[{"curso":"Ciência da Computação","instituicao":"Universidade"}],"idiomas":["Inglês intermediário"]}',
   'Nova', true, '', 'match'),
  ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', 'exemplo.com/2', 'https://exemplo.com/2', 'Vaga Não Aderente',
   'Outra', 'Presencial', 'Backend', 'Cobol', '', 'pt', null, 'Não aderente', false, 'presencial em outra cidade', 'work_mode'),
  ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb', 'exemplo.com/3', 'https://exemplo.com/3', 'Vaga do Outro',
   'Segredo', 'Remoto', 'Backend', '', '', 'pt', null, 'Nova', true, '', '');

insert into public.career_sites (company, url, created_by) values ('Empresa Teste', 'https://exemplo.com/carreiras', '11111111-1111-1111-1111-111111111111');

-- LinkedIn posts (step 6): a draft and a rejected one for E2E, one for Outro
insert into public.posts (perfil_id, created_on, topic_key, topic_label, reasons, stats, title, subtitle, body, rule_results, status)
values
  ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', current_date, 'airflow', 'Airflow',
   '["Pedida em 6 de 20 vagas (30%)", "Vagas dos últimos 14 dias", "Está no seu perfil", "Sem repetir há 30 dias"]',
   '[{"label": "Python", "share": 0.6}, {"label": "Airflow", "share": 0.3}]',
   'Carga de 12 h para 11 min', 'Pedido em 30% das vagas recentes',
   E'Reduzi uma carga de 12 h para 11 min com Airflow.\nE não foi trocando de ferramenta.\n\nO segredo foi carga incremental.\n\nVocê já mediu quanto tempo suas cargas perdem?\n\n#dados #airflow #python',
   '[{"id": "hook", "label": "Gancho nas 2 primeiras linhas", "passed": true}]', 'draft'),
  ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', current_date - 1, 'python', 'Python', '[]', '[]',
   'Rascunho reprovado', '', 'sem regra', '[]', 'rejected'),
  ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb', current_date, 'go', 'Go', '[]', '[]',
   'Post do Outro', '', 'segredo do outro', '[]', 'draft');
