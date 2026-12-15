# Changelog

Todas as mudanças relevantes deste projeto são documentadas aqui seguindo [Keep a Changelog](https://keepachangelog.com/pt-BR/1.1.0/) e [Semantic Versioning](https://semver.org/lang/pt-BR/).

## [0.9.0] — 2026-12-15 (Etapa I — Snapshots HTML Locais & Substituição de Embeddings via API do Screaming Frog)

### Adicionado
- **Automação de Snapshots HTML (`ingest/html_snapshots.py` + CLI `build-html-manifest` e `fetch-htmls`):**
  - `build-html-manifest`: lê os arquivos `.html` salvos em `raw\html_snapshots\` (por exemplo via *Store HTML* + *Bulk Export → Web → All Page Source* do Screaming Frog) e gera automaticamente `raw\html_manifest.json` mapeando URLs via `<link rel="canonical">`, `og:url` ou fallback por slug contra `internal_html.csv`.
  - `fetch-htmls`: fallback seguro para baixar apenas URLs prioritárias (`Home`, top GSC, top GA4 e *Money Pages*) quando *Store HTML* não foi ativado, com proteção anti-SSRF (`validate_safe_public_url`) e teto de 5 MB por arquivo.
- **Documentação & Manuais (`v1.4.0`):** contextualização da desativação da API gratuita do Gemini no Screaming Frog (evitando erros `429` e ruído de menu/rodapé) e uso de embeddings híbridos locais + snapshots HTML no `MANUAL_EXECUCAO_JUNIOR.md`/`.html`, `README.md` e `STAGES.md`.
- **Testes:** `tests/test_v09_html_snapshots.py`.

## [0.8.1] — 2026-12-15 (Etapa H.1 — Isolamento por Pasta de Cliente)

### Adicionado
- **Workspace isolado por Cliente & Ano-Mês (`cli.py`, `web/api.py`):**
  - Suporte nativo a `--client "<Nome>"` e `--period "YYYY-MM"` (padrão `E:\Clientes\Neil Patel\Clientes\<cliente>\<ano-mes>`) ou `--audit-dir` em todos os comandos da CLI (`init-audit`, `ingest-sf`, `serve`, `export-deliverables`, `verify-html`, `benchmark-models`, `export-bigquery`).
  - Novo comando `init-audit` cria `raw\`, `raw\html_snapshots\`, `processed\` e templates iniciais.
  - `ingest-sf` agora executa o fluxo completo (documentos, mapa da arquitetura, fila de intervenções e os 5 entregáveis finais).
  - `docs/MANUAL_EXECUCAO_JUNIOR.md` atualizado com a nova estrutura de pastas.
- **Testes:** `tests/test_v081_client_workspace.py` (**38 passed** no total).

## [0.8.0] — 2026-12-15 (Etapa H — Pacote Completo de Entregáveis)

### Adicionado
- **Gerador de Entregáveis (`pipeline/deliverables.py` + `cli.py export-deliverables`):**
  - `google_docs_report.md`: relatório Markdown pronto para importação no Google Docs.
  - `executive_report.docx`: documento Word formatado com a paleta (`#EA5A28` laranja, `#202935` azul-ardósia, `#1F2937`/`#4B5563`) e tipografia (`Arial`) do template PDF de referência.
  - `implementation_guide.md`: guia operacional por perfil (Engenharia/Dev, Editorial/Conteúdo) + comandos `verify-html`.
  - `jira_tickets.csv` / `.json` / `.md`: backlog completo cobrindo todas as lacunas arquiteturais (*Money Pages*, links `3xx`/`4xx`, facetas, headings `H1→H2→H3`, imagens `ALT`/filename, `JSON-LD`, JS/Fitts/ARIA, CrUX, taxonomia SKOS, fluxo GA4 e intervenções P1/P2), sanitizado contra CSV Formula Injection.
  - `executive_presentation.pptx`: apresentação widescreen 16:9 com 12 slides seguindo layout, sequência narrativa e cores do template PDF.
- **Testes:** `tests/test_v08_deliverables_bundle.py` (**36 passed** no total).

## [0.7.0] — 2026-12-15 (Etapa G — Consenso de Indexabilidade = Entendimento)

### Adicionado
- **ADR-0005 (`docs/adr/0005-indexabilidade-como-entendimento-e-urls-de-valor.md`):** formaliza no repositório o consenso global (`profile/standards/seo-indexability-consensus.md`) de **Indexabilidade = Entendimento pela Máquina** e prioridade arquitetural de **URLs de Valor / Money Pages >= Home**.
- **Árvore Semântica `H1 → H2 → H3` & Contexto de Imagens (`adapters/html_semantics_schema.py`):** detecta headings genéricos desconectados do pai (`Introdução`, `Saiba mais`, etc.), `ALT` ausente/genérico e filenames opacos (`IMG_XXXX`, `whatsapp-image-*`, `screenshot*`, hashes).
- **Auditoria de URLs de Valor / Money Pages (`domain/indexability_understanding.py`):** compara cada Money Page declarada contra a referência da Home e contra páginas secundárias (`click_depth`, `editorial_inlinks`, `total_inlinks`, impedimentos técnicos), além de boost controlado de prioridade comercial no `DecisionEngine` (sem jamais furar o *Hard Gate* editorial) e opção `--money-pages` em `cli.py ingest-sf`.
- **Testes:** `tests/test_v07_indexability_understanding.py` (**35 passed** no total).

## [0.6.0] — 2026-12-15 (Etapa F)

### Adicionado
- **Render Diff JS vs HTML, ARIA & Ergonomia (`adapters/browser_ux_audit.py`):**
  - `compute_render_diff` calcula delta de palavras, links e headings renderizados apenas via JS (`low`/`medium`/`high`).
  - `evaluate_fitts_and_aria_elements` identifica alvos abaixo de `24px` (WCAG 2.5.8) / `44px` (Lei de Fitts), elementos clicáveis inacessíveis por teclado e violações `axe-core`.
  - `sample_url_with_playwright` + CLI `audit-template-live` protegidos por guarda anti-SSRF.
- **Core Web Vitals de Campo (`adapters/crux_client.py`):** classifica LCP, INP e CLS pelos limiares oficiais do Google via `crux_metrics.csv` ou CrUX API oficial (com anti-SSRF).
- **Integração no Mapa da Arquitetura (`pipeline/audit_artifacts.py` + `cli.py`):** `architecture_map.json/.md` reporta dependência de JS, alvos/ARIA por template e status CrUX.
- **Testes:** `tests/test_v06_render_ux_crux.py` (**32 passed** no total).

## [0.5.1] — 2026-12-15 (Etapa E.1)

### Adicionado
- **Fluxo de Navegação sem depender de BigQuery (`ingest/navigation_flows.py` + `docs/GA4_AND_BIGQUERY_PLAYBOOK.md`):**
  - Aceita export padrão do GA4 (`Page referrer` → `Page path`), GTM (`internal_link_click`) ou SQL do BigQuery no mesmo contrato `NavigationTransitionRecord`.
  - Cruza automaticamente o grafo oferecido (Screaming Frog) × fluxo observado (`offered_but_unclicked`, `clicked_but_dead_end`, `nav_only_high_demand`, `healthy_transition`) dentro de `architecture_map.json/.md`.
- **Testes:** `tests/test_v051_navigation_flows.py` (**28 passed** no total).

## [0.5.0] — 2026-12-15 (Etapa E)

### Adicionado
- **Auditoria de Arquitetura de URLs, Facetas e Redirects (`domain/url_architecture.py`):** detecta letras maiúsculas, inconsistências de trailing slash, parâmetros de tracking, facetas indexáveis com 0 impressões/cliques (*crawl waste*), links internos para 3xx/4xx e cadeias de redirecionamento.
- **Auditoria de HTML Semântico e Schema.org (`adapters/html_semantics_schema.py`):** valida `<html lang>`, landmarks (`main`, `nav`, `header`, `footer`), unicidade de `<h1>`, saltos na hierarquia de headings, links não rastreáveis (`#`, `javascript:`, `onclick`), sintaxe JSON-LD, `@type`s declarados e consistência entre `author` no Schema e texto visível.
- **Integração no Mapa da Arquitetura (`pipeline/audit_artifacts.py` + `cli.py`):** `architecture_map.json/.md` agora reporta saúde de URLs/Facetas e HTML/Schema.org.
- **Testes:** `tests/test_v05_url_html_schema_audit.py` (**25 passed** no total).

## [0.4.0] — 2026-12-15 (Etapa D)

### Adicionado
- **Segurança em Modelos Neurais (`retrieval/embeddings.py`, `retrieval/reranker.py`):** enforcement explícito de `trust_remote_code=False`, `use_safetensors=True` e suporte a `revision` pinado (commit SHA).
- **Benchmark Comparativo de Modelos (`eval/model_benchmark.py` + `cli.py benchmark-models`):** compara múltiplos backends lado a lado na mesma amostra pt-BR e recomenda promoção apenas quando o ganho em `nDCG@10`/`Precision@5` justifica custo e latência.
- **Adaptadores de Escala (`adapters/postgres_pgvector.py`, `adapters/bigquery_export.py`):**
  - `PostgresPgvectorRepository` com busca exata `<=>` e SQL 100% parametrizado.
  - `export_bigquery_ndjson` (`cli.py export-bigquery`) exportando `bq_pages`, `bq_edges`, `bq_behavior_url_period` e `bq_interventions` preservando grão `(landing_url, período)`.
- **Testes:** `tests/test_v04_neural_guard_and_adapters.py` (**22 passed** no total).

## [0.3.0] — 2026-12-15 (Etapa C)

### Adicionado
- **Web UI v0.2 (`web/static/`):**
  - Exibição completa dos 7 campos padronizados nos cards (escopo `pontual`/`template`/`estrutural`, `document_id`, alternativa descartada), filtro por escopo e botão **Marcar inconclusivo** (`inconclusive`).
  - Nova aba **Mapa & Taxonomia SKOS** exibindo Pergunta 1 (encontrável por caminhos editoriais × dependência global), papéis GOV.UK, vocabulário controlado, sugestões automáticas e desacordos, com botões para aprovar/rejeitar conceitos.
- **API (`web/api.py` + `storage/ledger.py`):** filtro `change_scope` em `GET /api/interventions` e novo endpoint `POST /api/taxonomy/assignments/{assignment_id}/review`.
- **Cenário Portal de Vagas (`ingest/jobs_portal_pilot.py` + `cli.py`):** comando `seed-jobs-pilot` validando a separação GOV.UK/SKOS entre conceito (`SEO Técnico`), hub (`/vagas/seo-tecnico`), facetas (`remoto`, `sênior`), coleção editorial e jornada internacional.
- **Testes:** `tests/test_v03_ui_and_jobs_portal.py` (**18 passed** no total).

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
