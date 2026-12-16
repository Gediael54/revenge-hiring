-- Many jobs with long, real-shaped fields (titles, places, salaries, benefits) for the layout sweep: the screens
-- must hold a full day of the robot, not only the one short job of semear.sql. Run after semear.sql.
insert into public.vagas (perfil_id, chave_url, url, titulo, empresa, tipo, localizacao, salario, contrato, senioridade, frente,
                          beneficios, plano_saude, origem, requisitos, idioma, status, aderente, motivo, match_rule, coletada_em)
select
  'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
  'volume.exemplo.com/' || i,
  'https://volume.exemplo.com/vaga/' || i,
  (array['Desenvolvedor(a) Java/.NET (foco em SRE)',
         'Remote - Senior Data Engineer (Python/SQL) - Sales Intelligence (Latam)',
         '[Job - 32830] Tech Lead .NET Senior, Brazil',
         'Pessoa Engenheira de Dados Sênior - Plataforma de Dados e Governança (100% remoto, CLT ou PJ)',
         'Dev Go'])[1 + i % 5],
  (array['Empresa Volume Longa Tecnologia e Serviços Financeiros S.A.', 'Beta', 'Gama Consultoria', 'Delta Digital', 'Ômega'])[1 + i % 5],
  (array['100% Remoto (CLT)', 'Híbrido', 'Presencial', 'Remoto', 'Remote - LatAm'])[1 + i % 5],
  (array['Brasil (remoto); equipe multicultural (Brasil, Colômbia, Reino Unido, EUA), comunicação toda em inglês',
         'LatAm Remote (100% remoto, América Latina)', 'São Paulo, SP', 'Recife, PE', ''])[1 + i % 5],
  (array['Não informado (pagamento em USD, valor não divulgado)', 'R$ 9.000 a R$ 12.000 por mês', 'Não informado',
         'R$ 15.000 a R$ 22.000 por mês + PLR', ''])[1 + i % 5],
  (array['CLT', 'PJ', 'Não informado', 'CLT ou PJ', ''])[1 + i % 5],
  (array['Pleno', 'Sênior', 'Sênior (Tech Lead)', 'Especialista', 'Júnior'])[1 + i % 5],
  (array['Backend', 'Engenharia de Dados', 'Agentes de IA', 'Misto', 'Engenharia de Dados'])[1 + i % 5],
  (array['Plano de saúde e odontológico; vale-refeição/alimentação; auxílio-creche; licença-paternidade estendida; Wellhub (Gympass) e TotalPass; PLR; seguro de vida; clube de descontos; plataforma de idiomas',
         'Vale-alimentação ou vale-refeição; assistência médica; assistência odontológica; desconto em cursos; mentoring; convênio para pets',
         'Trabalho 100% remoto; remuneração em USD; folga remunerada (PTO)', '', 'Day off no aniversário; auxílio home office; previdência privada'])[1 + i % 5],
  (array['Sim', 'Sim', 'Não informado', 'Não informado', 'Não'])[1 + i % 5],
  (array['Gupy (Empresa Volume Longa Tecnologia)', 'Ashby (beta)', 'Lever (gama)', 'LinkedIn Vagas', 'InHire (ômega)'])[1 + i % 5],
  'Python, SQL, Airflow, Spark, Kafka, Docker, Kubernetes, AWS, Terraform, dbt, CI/CD, testes automatizados',
  'pt',
  (array['Nova', 'Nova', 'Candidatei', 'Não aderente', 'Entrevista'])[1 + i % 5],
  i % 5 <> 3,
  case when i % 5 = 3 then 'Apesar de o anúncio indicar "Remoto", a descrição exige modelo híbrido com três dias presenciais por semana na sede em São Paulo (Vila Olímpia), e o perfil só aceita remoto.' else 'Aderente: backend remoto com Python.' end,
  -- the engine's rule: discarded by work mode, by track or by Claude (no rule); some matches only by a near track
  case when i % 5 = 3 then (array['work_mode', 'track', ''])[1 + i % 3] when i % 5 = 2 then 'related_track' else 'match' end,
  now() - (i || ' hours')::interval
from generate_series(1, 120) as i
on conflict do nothing;
