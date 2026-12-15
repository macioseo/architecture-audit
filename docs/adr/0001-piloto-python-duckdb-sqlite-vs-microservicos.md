# ADR-0001: Piloto em Pipeline Python + SQLite/DuckDB antes de Microserviços e Postgres/pgvector

- **Status:** Aceito
- **Data:** 2026-12-15
- **Decisores:** José SEO Ayres

## Contexto e Problema

Queremos validar rapidamente se um motor de decisões sobre arquitetura web produz intervenções melhores do que o fluxo atual (Screaming Frog + revisão manual) antes de investir em infraestrutura distribuída, banco de grafos dedicado ou fila de microserviços.

## Alternativas Consideradas

1. **Pipeline Python local + SQLite (Ledger) + DuckDB/Parquet (analítico) + FastAPI leve**, com DDL pronto para migração para Postgres + `pgvector` e BigQuery.
2. **Stack distribuída desde o dia 1** (Docker Compose completo com Postgres/pgvector, Redis/Celery, Neo4j e frontend separado).
3. **Apenas scripts soltos e planilhas CSV**, sem banco operacional de governança.

## Decisão

Adotar a **Alternativa 1**. O Screaming Frog atua como fonte de crawl/inlinks e baseline; Python executa extração, ranking híbrido e ablação offline; SQLite mantém o Ledger auditável de decisões/rejeições; DuckDB + Parquet armazena snapshots analíticos e embeddings versionados. O DDL de produção (`sql/migration_postgres_pgvector.sql`) já acompanha o schema para migração sem reescrever o domínio quando houver operação multi-cliente.

## Consequências

- **Positivas:** zero fricção operacional no piloto; execução completa e testes em ~2,5s em CPU; fácil acoplamento com BigQuery e Gemini no Antigravity.
- **Negativas / Limites:** concorrência de escrita limitada no SQLite (adequada para piloto de 1–3 revisores, não para SaaS multi-tenant); busca vetorial em escala (>50k seções) exigirá ativar Postgres + `pgvector`.
- **Regra de guarda:** crawl, embeddings e benchmarks **nunca** rodam de forma síncrona dentro de requisições HTTP da API FastAPI.
