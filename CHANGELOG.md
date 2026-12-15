# Changelog

Todas as mudanças relevantes deste projeto são documentadas aqui seguindo [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e [Semantic Versioning](https://semver.org/lang/pt-BR/).

## [0.2.0] — 2026-12-15 (Etapas A + B)

### Adicionado
- **Segurança (`domain/security.py` + `verify/html_checker.py`):** guarda anti-SSRF bloqueando esquemas não-HTTP(S), hostnames internos e IPs privados/loopback/link-local/metadata + teto de 5 MB em verificações ao vivo + sanitização contra CSV Formula Injection.
- **Domínio GOV.UK (ADR-0002):** `DocumentRecord`, `PresentationRole` (`topic_hub`, `editorial_collection`, `step_by_step_journey`, `facet`, etc.) e `reconcile_document_id()` resiliente a migrações 301 e trocas de slug.
- **Taxonomia SKOS × Classificação × Clusters (ADR-0003):** `TaxonomyConcept`, `ConceptAssignment` (`editorial_approved` protegido contra sobrescrita por `model_suggested`), `DetectedCluster` e auditor de desacordos em 3 vias.
- **Decisão Padronizada de 7 Campos (ADR-0004):** `document_id`, `analyzed_unit`, `observed_problem`, `proposed_decision`, `discarded_alternative`, `page_region`, `change_scope` (`pontual`/`template`/`estrutural` com detecção de padrão recorrente por template) e status `inconclusive`.
- **2 Artefatos Canônicos de Auditoria (`pipeline/audit_artifacts.py`):** exportação automática de `architecture_map.json/.md` (Pergunta 1 pelo grafo real + dependência de navegação global + desacordos de taxonomia) e `interventions_queue.json/.md/.csv` sanitizado.
- **Fronteiras hexagonais:** pacotes `domain/`, `adapters/`, `pipeline/`, `evaluation/` e `review/` (com `domain/` 100% puro).
- **API v0.2:** novos endpoints `GET /api/architecture-map` e `GET /api/taxonomy`.
- **Governança & Documentação:** `docs/SECURITY_REVIEW.md`, `ARCHITECTURE.md`, `docs/STAGES.md`, ADRs `0001`–`0004` (MADR) e migração SQLite idempotente v0.1 → v0.2.
- **Testes:** `tests/test_v02_domain_and_security.py` elevando a suíte para **16 testes automatizados**.

## [0.1.0] — 2026-12-15

### Adicionado
- Motor de decisões com 4 camadas separadas (`semântica`, `estrutural`, `comportamental`, `comercial/editorial`) e trava editorial rígida (*Hard Gate*).
- Ingestor de exports Screaming Frog (`internal_html.csv`, `all_inlinks.csv`, `semantically_similar.csv`) + extrator de seções com `section_uid` estável (SimHash) preservando zonas DOM no grafo.
- Junção GSC + GA4 estritamente no grão `(landing_url, período)`.
- Gerador de site-piloto realista em pt-BR (22 URLs, 38 seções, 157 arestas, 172 pares rotulados `train`/`test`).
- Recuperação híbrida (`BM25+ pt-BR` + `EmbeddingProvider` plugável + RRF + `NextStepReranker` + regras `seo` vs `ux` + abstenção `nenhum_link`).
- Benchmark de ablação offline (`Precision@1`, `Precision@5`, `nDCG@10`, acurácia de abstenção e taxa de vazamento inelegível) vs baseline Screaming Frog.
- Verificador pós-publicação em HTML e guardião de experimento contra vazamento `treatment ↔ control`.
- Ponte JSONL de evidências para execução assistida por Gemini no Antigravity.
- API FastAPI + Web UI ergonômica e acessível (Fila de intervenções, Rotulagem pt-BR, Benchmark e Governança).
- Suíte de testes automatizados (`tests/test_end_to_end.py`).
