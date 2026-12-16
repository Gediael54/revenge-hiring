-- Dados de teste para o e2e e para os testes de RLS. Rodar com: psql "$DB_URL" -f web/e2e/semear.sql
delete from auth.users where email in ('e2e@teste.local', 'outro@teste.local');
delete from public.sites_carreira where url in ('https://exemplo.com/carreiras', 'http://127.0.0.1:3000/login');

insert into auth.users (instance_id, id, aud, role, email, email_confirmed_at, raw_app_meta_data, raw_user_meta_data,
                        created_at, updated_at, confirmation_token, recovery_token, email_change, email_change_token_new)
values
  ('00000000-0000-0000-0000-000000000000', '11111111-1111-1111-1111-111111111111', 'authenticated', 'authenticated',
   'e2e@teste.local', now(), '{"provider":"email","providers":["email"]}', '{}', now(), now(), '', '', '', ''),
  ('00000000-0000-0000-0000-000000000000', '22222222-2222-2222-2222-222222222222', 'authenticated', 'authenticated',
   'outro@teste.local', now(), '{"provider":"email","providers":["email"]}', '{}', now(), now(), '', '', '', '');

insert into auth.identities (id, user_id, provider_id, identity_data, provider, created_at, updated_at)
select gen_random_uuid(), id, id::text, json_build_object('sub', id::text, 'email', email)::jsonb, 'email', now(), now()
from auth.users where email in ('e2e@teste.local', 'outro@teste.local');

insert into public.perfis (id, dono, nome, perfil, cargos, modalidades)
values ('aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa', '11111111-1111-1111-1111-111111111111', 'E2E',
        'Nome | Pessoa Teste', 'Engenheiro de Dados', '{Remoto}'),
       ('bbbbbbbb-bbbb-bbbb-bbbb-bbbbbbbbbbbb', '22222222-2222-2222-2222-222222222222', 'Outro',
        'Nome | Outra Pessoa', 'Backend', '{Remoto}');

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

insert into public.sites_carreira (empresa, url, criado_por) values ('Empresa Teste', 'https://exemplo.com/carreiras', '11111111-1111-1111-1111-111111111111');
