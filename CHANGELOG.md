# Changelog

Todas as mudanças relevantes deste projeto são documentadas aqui seguindo [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e [Semantic Versioning](https://semver.org/lang/pt-BR/).

## [Unreleased] — Etapa A (Fundação Senior, Segurança & ADRs)

### Adicionado
- `docs/SECURITY_REVIEW.md`: matriz de risco e licenças para 16 repositórios de referência (GOV.UK, Skosmos/Annif, FastAPI/ADR, Embeddings/PostHog) e controles obrigatórios (Prompt Injection, SSRF, `safetensors`, LGPD/PII, CSV Formula Injection).
- `ARCHITECTURE.md`: mapa canônico de fronteiras (`domain`, `adapters`, `pipeline`, `evaluation`, `review`) e separações de modelagem.
- `docs/STAGES.md`: registro enxuto de continuidade entre etapas para economia de memória, tokens e contexto.
- `docs/adr/0001` a `0004`: ADRs em formato MADR formalizando piloto Python/SQLite/DuckDB, separação GOV.UK (`Document`/`Edition`/`Route`/`PresentationRole`), separação Skosmos/Annif (`TaxonomyConcept`/`ConceptAssignment`/`DetectedCluster`) e contrato padronizado de 7 campos para decisões de clientes.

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
