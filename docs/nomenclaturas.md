# Nomenclaturas de cargo e palavras-chave de ATS

Resumo para revisão do catálogo, que é dado no banco: tabelas `catalog_*` e `technology_*` (migração `supabase/migrations/20261218100000_catalog_tables.sql`). Este arquivo retrata a semente de 18/12/2026 e é só leitura humana; a fonte é o banco. Até a tela de administração existir, mude por migração e atualize `api/tests/fixtures/catalog_rows.json` (o teste de integração `tests/integracao/test_catalog.py` falha se os dois divergirem).

## Como o robô usa

- **termos_busca**: as áreas listadas em `areas_padrao` no `config/fontes.yaml` têm esses termos somados às buscas por palavra-chave (LinkedIn, Gupy, Solides, Workday e portais), depois dos termos fixos do config e antes dos termos de cada perfil. Termo repetido entra uma vez só (sem diferenciar maiúsculas).
- **Áreas ativas hoje**: `analytics_engineering`, `analise_de_dados_bi`. Cada termo novo custa requisições em todas as fontes (no Workday, uma por empresa), então ative só o que algum perfil procura.
- **titulos** (`catalog_area_titles`): variantes reais de título; o maior título contido no título da vaga diz a área dela.
- **palavras_chave** (`catalog_area_keywords`): o que o ATS e o recrutador filtram; viram o vocabulário dos motores e o dicionário do site.
- **termos_busca** (`catalog_area_search_terms`). Em código: `Catalog.search_terms(["engenharia_de_dados"])`.

## Senioridade e gênero

Os títulos não repetem a senioridade, que vale para todas as áreas:

| Nível | Marcadores |
|---|---|
| junior | Júnior, Junior, Jr, Jr., I, Associate, Entry level |
| pleno | Pleno, Pl, Pl., II, Mid-level, Mid level, Intermediate |
| senior | Sênior, Senior, Sr, Sr., III, Especialista, Specialist |
| acima | Staff, Principal, Lead, Tech Lead, Líder Técnico, Expert |

No Brasil, o mesmo cargo aparece como "Engenheiro de Dados", "Engenheira de Dados", "Engenheiro(a) de Dados", "Engenheiro/a de Dados" e "Pessoa Engenheira de Dados". A busca por "engenheiro de dados" já traz as variantes, por isso `termos_busca` não as repete.

## Visão geral

| Área | Títulos | Palavras-chave | Termos de busca | Ativa |
|---|---|---|---|---|
| `backend` | 32 | 55 | 7 | não |
| `engenharia_de_dados` | 23 | 53 | 7 | não |
| `analytics_engineering` | 14 | 35 | 5 | sim |
| `analise_de_dados_bi` | 23 | 36 | 6 | sim |
| `ciencia_de_dados_ml` | 18 | 39 | 5 | não |
| `ia_agentes_llm` | 28 | 49 | 7 | não |
| `plataforma_devops_sre` | 21 | 42 | 6 | não |
| `arquitetura` | 21 | 37 | 6 | não |

## `backend`

Desenvolvimento backend / engenharia de software (Python, Go, Java/Spring), APIs e serviços.

| Campo | Valores |
|---|---|
| Títulos (32) | Desenvolvedor Backend; Desenvolvedor Back-end; Desenvolvedor(a) Back-end; Desenvolvedora Back-end; Pessoa Desenvolvedora Back-end; Desenvolvedor Python; Desenvolvedor(a) Python; Desenvolvedor Backend Python; Desenvolvedor Go; Desenvolvedor Golang; Desenvolvedor Java; Desenvolvedor Java Spring Boot; Desenvolvedor Full Stack; Programador Python; Analista Desenvolvedor; Analista de Sistemas; Engenheiro de Software; Engenheiro(a) de Software; Pessoa Engenheira de Software; Engenheiro de Software Backend; Backend Developer; Back-end Developer; Backend Engineer; Python Developer; Python Engineer; Golang Developer; Go Engineer; Java Developer; Software Engineer; Software Engineer - Backend; Software Developer; SWE |
| Principais palavras-chave | Python, Go, Golang, Java, Spring Boot, FastAPI, Django, Flask, REST, API REST, gRPC, GraphQL, microsserviços, microservices, arquitetura orientada a eventos, Kafka, RabbitMQ, SQS, PostgreSQL, MySQL |
| Demais palavras-chave | Oracle, SQL, PL/SQL, MongoDB, Redis, ORM, SQLAlchemy, Docker, Kubernetes, CI/CD, GitHub Actions, GitLab CI, Git, testes unitários, testes de integração, pytest, JUnit, TDD, Clean Code, SOLID, Clean Architecture, arquitetura hexagonal, DDD, design patterns, observabilidade, OpenTelemetry, AWS, GCP, Azure, Linux, concorrência, escalabilidade, code review, Scrum, Kanban |
| Termos de busca | `desenvolvedor python`; `python backend`; `engenheiro de software python`; `desenvolvedor backend`; `backend developer`; `desenvolvedor golang`; `desenvolvedor java spring` |

## `engenharia_de_dados`

Pipelines, ETL/ELT, orquestração, data lake/lakehouse, processamento em lote e streaming.

| Campo | Valores |
|---|---|
| Títulos (23) | Engenheiro de Dados; Engenheira de Dados; Engenheiro(a) de Dados; Engenheiro/a de Dados; Pessoa Engenheira de Dados; Engenheiro de Dados Python; Engenheiro de Dados AWS; Engenheiro de Dados GCP; Engenheiro de Dados Azure; Engenheiro de Dados Databricks; Engenheiro de Big Data; Desenvolvedor ETL; Desenvolvedor de Dados; Analista de Engenharia de Dados; Especialista em Engenharia de Dados; Data Engineer; Data Engineer Python; Big Data Engineer; Data Platform Engineer; Data Developer; ETL Developer; Data Integration Engineer; DataOps Engineer |
| Principais palavras-chave | ETL, ELT, pipelines de dados, data pipelines, Python, SQL, PySpark, Spark, Apache Airflow, orquestração, Databricks, Delta Lake, Apache Iceberg, lakehouse, arquitetura Medallion, bronze/silver/gold, data lake, data warehouse, Snowflake, BigQuery |
| Demais palavras-chave | Redshift, Synapse, Azure Data Factory, AWS Glue, EMR, S3, Lambda, Kafka, streaming, CDC, Debezium, batch, Parquet, Polars, DuckDB, Pandas, dbt, modelagem dimensional, Oracle, PostgreSQL, qualidade de dados, data quality, Great Expectations, governança de dados, catálogo de dados, linhagem de dados, LGPD, Terraform, Docker, CI/CD, Git, otimização de consultas, particionamento |
| Termos de busca | `engenheiro de dados`; `data engineer`; `engenheiro de dados python`; `data engineer python`; `ETL python`; `airflow`; `databricks` |

## `analytics_engineering`

Camada de transformação e modelagem (dbt, SQL), entre engenharia de dados e BI.

| Campo | Valores |
|---|---|
| Títulos (14) | Analytics Engineer; Engenheiro de Analytics; Engenheiro(a) de Analytics; Pessoa Engenheira de Analytics; Engenheiro de Dados Analytics; Analista de Engenharia de Analytics; Analytics Engineer / dbt Developer; dbt Developer; dbt Modelling Engineer; Data Modeler; Modelador de Dados; Data Developer (Analytics Engineer); BI Engineer; Engenheiro de BI |
| Principais palavras-chave | dbt, dbt Core, dbt Cloud, SQL avançado, modelagem de dados, modelagem dimensional, Kimball, star schema, data vault, camada semântica, semantic layer, métricas, data marts, testes de dados, documentação de dados, Jinja, Snowflake, BigQuery, Databricks, Redshift |
| Demais palavras-chave | DuckDB, Airflow, Dagster, Fivetran, Airbyte, lakehouse, arquitetura Medallion, Git, CI/CD, Python, Looker, LookML, Power BI, qualidade de dados, data contracts |
| Termos de busca | `analytics engineer`; `engenheiro de analytics`; `dbt`; `data warehouse`; `modelagem de dados` |

## `analise_de_dados_bi`

Análise de dados, BI, dashboards e indicadores de negócio.

| Campo | Valores |
|---|---|
| Títulos (23) | Analista de Dados; Analista de Dados Pleno; Analista de Dados - BI; Pessoa Analista de Dados; Analista de BI; Analista de Business Intelligence; Pessoa Analista de Business Intelligence; Analista de Inteligência de Negócios; Analista de Inteligência de Dados; Analista de Planejamento e Dados; Analista de Dados Python; Desenvolvedor BI; Desenvolvedor Power BI; Especialista em BI; Data Analyst; BI Analyst; BI Data Analyst; Business Intelligence Analyst; Business Analyst (Data); Power BI Developer; Power BI Data Analyst; Product Analyst; Analytics Analyst |
| Principais palavras-chave | SQL, Power BI, DAX, Power Query, linguagem M, Qlik Sense, QlikView, Tableau, Looker Studio, Metabase, Excel avançado, Python, Pandas, Polars, DuckDB, dashboards, KPIs, indicadores, storytelling com dados, visualização de dados |
| Demais palavras-chave | análise exploratória, estatística descritiva, testes A/B, modelagem dimensional, star schema, ETL, data warehouse, Databricks, BigQuery, dbt, Airflow, relatórios gerenciais, self-service BI, governança de dados, levantamento de requisitos, stakeholders |
| Termos de busca | `analista de dados`; `data analyst`; `analista de bi`; `business intelligence`; `power bi`; `analista de dados python` |

## `ciencia_de_dados_ml`

Ciência de dados, modelagem estatística, machine learning e MLOps.

| Campo | Valores |
|---|---|
| Títulos (18) | Cientista de Dados; Cientista de Dados Pleno; Pessoa Cientista de Dados; Engenheiro de Machine Learning; Engenheiro(a) de Machine Learning; Pessoa Engenheira de Machine Learning; Engenheiro de ML; Engenheiro de MLOps; Especialista em Machine Learning; Analista de Ciência de Dados; Data Scientist; Machine Learning Engineer; ML Engineer; MLOps Engineer; Applied Scientist; Research Scientist; Machine Learning AI Engineer; Decision Scientist |
| Principais palavras-chave | Python, SQL, machine learning, aprendizado de máquina, scikit-learn, XGBoost, LightGBM, PyTorch, TensorFlow, estatística, inferência estatística, regressão, classificação, clusterização, séries temporais, forecasting, feature engineering, feature store, validação de modelos, MLOps |
| Demais palavras-chave | MLflow, deploy de modelos, monitoramento de modelos, data drift, SageMaker, Vertex AI, Azure ML, Databricks, Spark, Pandas, Polars, NLP, visão computacional, deep learning, testes A/B, experimentação, modelos de crédito e risco, Docker, Git |
| Termos de busca | `cientista de dados`; `data scientist`; `machine learning engineer`; `engenheiro de machine learning`; `mlops` |

## `ia_agentes_llm`

IA generativa aplicada, agentes, LLM em produção, RAG, MCP e tool calling.

| Campo | Valores |
|---|---|
| Títulos (28) | Engenheiro de IA; Engenheira de IA; Engenheiro(a) de IA; Pessoa Engenheira de IA; Engenheiro de Inteligência Artificial; Engenheiro(a) de Inteligência Artificial; Pessoa Engenheira de Inteligência Artificial; Engenheiro(a) de IA Generativa; Engenheiro(a) de IA / GenAI; Engenheiro(a) de IA [Agents & LLM]; Engenheiro Full Stack de IA; Desenvolvedor de IA; Desenvolvedor(a) Python - Agentes de IA; Especialista em Engenharia de Inteligência Artificial; Especialista em IA Generativa; AI Engineer; Applied AI Engineer; GenAI Engineer; Generative AI Engineer; LLM Engineer; AI Agent Engineer; Agentic AI Engineer; AI Software Engineer; Software Engineer, AI; AI/ML Engineer; Forward Deployed Engineer; AI Solutions Engineer; Prompt Engineer |
| Principais palavras-chave | LLM, IA generativa, GenAI, agentes de IA, AI agents, multiagentes, sistemas agênticos, agentic, tool calling, function calling, MCP, Model Context Protocol, RAG, embeddings, banco vetorial, vector database, pgvector, Pinecone, Qdrant, LangChain |
| Demais palavras-chave | LangGraph, LlamaIndex, CrewAI, AutoGen, OpenAI API, Anthropic Claude, Gemini, AWS Bedrock, Azure OpenAI, Vertex AI, engenharia de prompt, prompt engineering, avaliação de LLM, evals, LLM-as-a-Judge, guardrails, LLMOps, observabilidade de LLM, Langfuse, LangSmith, fine-tuning, Hugging Face, structured output, streaming, Python, FastAPI, Docker, APIs, custo e latência de inferência |
| Termos de busca | `AI engineer`; `engenheiro de IA`; `engenheiro de inteligencia artificial`; `agentes de IA`; `LLM engineer`; `IA generativa`; `GenAI engineer` |

## `plataforma_devops_sre`

Plataforma, DevOps, SRE e cloud (infraestrutura como código, CI/CD, confiabilidade).

| Campo | Valores |
|---|---|
| Títulos (21) | Engenheiro DevOps; Engenheiro(a) DevOps; Pessoa Engenheira DevOps; Analista DevOps; Engenheiro de Plataforma; Pessoa Engenheira de Plataforma; Engenheiro de Confiabilidade (SRE); Engenheiro de Confiabilidade de Site; Engenheiro de Cloud; Engenheiro(a) de Infraestrutura Cloud; Analista de Cloud; Especialista em Cloud; DevOps Engineer; Platform Engineer; Site Reliability Engineer; SRE; Cloud Engineer; Cloud Platform Engineer; Infrastructure Engineer; DevSecOps Engineer; Production Engineer |
| Principais palavras-chave | DevOps, SRE, CI/CD, GitHub Actions, GitLab CI, Jenkins, ArgoCD, GitOps, Docker, Kubernetes, Helm, Terraform, infraestrutura como código, IaC, Ansible, AWS, GCP, Azure, Linux, shell script |
| Demais palavras-chave | Bash, Python, Go, observabilidade, Prometheus, Grafana, Datadog, OpenTelemetry, SLO, SLI, SLA, incident response, gestão de incidentes, postmortem, alta disponibilidade, escalabilidade, FinOps, redes, segurança em cloud, DevSecOps, plataforma interna de desenvolvimento, Backstage |
| Termos de busca | `engenheiro devops`; `devops engineer`; `site reliability engineer`; `platform engineer`; `engenheiro de plataforma`; `cloud engineer` |

## `arquitetura`

Arquitetura de software, de soluções e de dados.

| Campo | Valores |
|---|---|
| Títulos (21) | Arquiteto de Software; Arquiteto(a) de Software; Pessoa Arquiteta de Software; Arquiteto de Soluções; Arquiteto(a) de Soluções; Arquiteto de Dados; Arquiteto(a) de Dados; Pessoa Arquiteta de Dados; Arquiteto de Aplicações; Arquiteto de Sistemas; Arquiteto Cloud; Arquiteto de Integração; Arquiteto Corporativo; Software Architect; Solutions Architect; Solution Architect; Data Architect; Cloud Architect; Enterprise Architect; Technical Architect; AI Architect |
| Principais palavras-chave | arquitetura de software, arquitetura de soluções, arquitetura de dados, microsserviços, arquitetura orientada a eventos, event-driven, DDD, Clean Architecture, arquitetura hexagonal, padrões de integração, APIs, API Gateway, mensageria, Kafka, cloud, AWS, Azure, GCP, AWS Well-Architected, lakehouse |
| Demais palavras-chave | arquitetura Medallion, data mesh, data warehouse, modelagem de dados, governança de dados, segurança, escalabilidade, alta disponibilidade, resiliência, requisitos não funcionais, ADR, C4 model, documentação de arquitetura, TOGAF, modernização de legado, migração para cloud, custo de cloud |
| Termos de busca | `arquiteto de software`; `software architect`; `arquiteto de dados`; `data architect`; `arquiteto de solucoes`; `solutions architect` |

## Fontes

Variantes conferidas em vagas abertas em 2026 na Gupy, LinkedIn, InHire, Greenhouse (Zup, RD Station, Hotmart, Blip), Lever (CI&T, BV) e agregadores (Indeed, Remotar). Revisado em dez/2026.
