# ArchDecision — Web Architecture Decision & Editorial Governance Engine

> *[Leia em Português](docs/README.pt-BR.md)*

**Author:** José SEO Ayres (`maciotaseo@gmail.com` · [https://maciota.com.br](https://maciota.com.br))

**ArchDecision** is a decision and governance engine for website information architecture, SEO, and conversion journeys. Its core unit of value is a **verifiable architectural intervention**:

> *"In this exact paragraph, add (or fix) a contextual link to this target page because it answers the reader's next question; today that path does not exist (or points to a broken/wrong target); verify the change in rendered HTML after deployment and measure whether it improves navigation and qualified leads."*

---

## Core Architectural Principles

1. **Four Strictly Decoupled Analytical Layers** (never collapsed into an opaque "SEO score"):
   - **Semantic:** hybrid retrieval (BM25+ + dense embeddings + Reciprocal Rank Fusion + next-step reranker + explicit relation taxonomy + calibrated `nenhum_link` abstention).
   - **Structural:** full directed link graph (`Navigation`, `Header`, `Footer`, `Aside` preserved in the graph while embeddings are computed strictly over clean editorial sections).
   - **Behavioral:** disciplined GSC + GA4 join strictly at `(landing_url, period)` grain, plus GA4 navigation flow reconstruction (`Page referrer → Page path` without requiring BigQuery, or BigQuery SQL when available).
   - **Commercial & Editorial:** separates **Editorial Quality** from **Business Priority** with a hard gate — a high-value commercial page never promotes an editorially weak or ineligible link.
2. **Purpose-Aware Eligibility (`seo` vs `ux`):**
   - `seo` mode blocks `4xx/5xx`, `3xx` redirects, conflicting canonicals, and `noindex`.
   - `ux` mode still blocks errors/redirects but allows legitimate journey `noindex` targets (e.g., diagnostic forms, checkout).
3. **GOV.UK Identity & SKOS Taxonomy Separation (`ADR-0002`, `ADR-0003`):**
   - Decouples `Document` (`document_id` surviving 301 migrations) from `Edition`, `Route`, and `PresentationRole` (`topic_hub`, `editorial_collection`, `step_by_step_journey`, `facet`).
   - Separates controlled SKOS vocabulary (`TaxonomyConcept`), model suggestions (`ConceptAssignment`), and unsupervised vector clusters (`DetectedCluster`).
4. **Indexability = Machine Understanding (`ADR-0005`):**
   - Audits `H1 → H2 → H3` semantic hierarchy, image context (`ALT` text + descriptive `filename`), URL hygiene & faceted crawl waste, `JSON-LD` Schema.org consistency, JS render diff, Fitts/ARIA target ergonomics, CrUX field CWV, and enforces **Money Pages >= Home** architectural weight.
5. **Audit-First Deliverables & Governance:**
   - Every audit generates `architecture_map.md/.json`, `interventions_queue.md/.csv`, and an executive bundle (`google_docs_report.md`, `executive_report.docx`, `implementation_guide.md`, `jira_tickets.csv/.json/.md`, and a 12-slide `executive_presentation.pptx`).
   - Full lifecycle tracking (`proposed` → `approved`/`rejected` with structured reason/`inconclusive` → `published` → `verified` in HTML) stored in SQLite with Postgres + `pgvector` and BigQuery NDJSON adapters ready for scale.

---

## Quick Start

### 1. Run the automated test suite (`39 tests`)
```powershell
$env:PYTHONPATH = "src"
python -m pytest -q
```

### 2. Run the pt-BR pilot & open the accessible Review Web UI
```powershell
$env:PYTHONPATH = "src"
python -m archdecision.cli --root . seed-pilot --snapshot pilot_v2
python -m archdecision.cli --root . serve --host 127.0.0.1 --port 8088
```
Open `http://127.0.0.1:8088`.

### 3. Run an isolated client audit (`<Client>\Arquitetura\<YYYY-MM>\`)
```powershell
$env:PYTHONPATH = "src"

# 1. Scaffold client/month folder
python -m archdecision.cli --client "Acme" --period "2026-12" init-audit --domain "acme.com.br"

# 2. (Recommended) Generate html_manifest.json from Screaming Frog Store HTML exports
python -m archdecision.cli --client "Acme" --period "2026-12" build-html-manifest
# Or fetch priority URLs directly with SSRF protection if Store HTML was skipped:
# python -m archdecision.cli --client "Acme" --period "2026-12" fetch-htmls --max-urls 150

# 3. Ingest Screaming Frog + GSC + GA4 exports and generate all artifacts & deliverables
python -m archdecision.cli --client "Acme" --period "2026-12" ingest-sf `
  --domain acme.com.br `
  --money-pages "https://acme.com.br/service-a,https://acme.com.br/pricing"

# 3. Review in Web UI & verify published HTML links
python -m archdecision.cli --client "Acme" --period "2026-12" serve --host 127.0.0.1 --port 8088
python -m archdecision.cli --client "Acme" --period "2026-12" verify-html --intervention-id <ID> --live
```

### 4. Compare local neural embeddings (`BGE-M3` / `Qwen3-Embedding-0.6B`)
```powershell
$env:PYTHONPATH = "src"
python -m archdecision.cli --root . benchmark-models --snapshot pilot_v2 --backends tfidf_svd,minilm_multilingual,bge_m3_dense,qwen3_06b
```

---

## Repository Structure

- `ARCHITECTURE.md`, `docs/STAGES.md`, `docs/SECURITY_REVIEW.md`, `docs/adr/` (`0001`–`0005` in MADR format)
- `configs/rules.yaml`, `configs/models.yaml`
- `sql/pilot_sqlite.sql`, `sql/migration_postgres_pgvector.sql`
- `src/archdecision/domain/` — Pure domain models, GOV.UK identity reconciliation, SKOS taxonomy audit, URL/facet audit, Money Pages priority (`>= Home`), SSRF & CSV guards.
- `src/archdecision/adapters/` — Screaming Frog, HTML/JSON-LD semantics, JS render diff & Fitts/ARIA audit, CrUX CWV, Postgres/`pgvector`, BigQuery NDJSON, Antigravity/Gemini JSONL bridge.
- `src/archdecision/retrieval/` — Portuguese BM25+, pluggable embeddings (`safetensors` + `trust_remote_code=False`), next-step reranker, `seo`/`ux` eligibility.
- `src/archdecision/pipeline/` — Audit artifacts (`architecture_map`, `interventions_queue`) and deliverables bundle (`GDocs MD`, `DOCX`, `Implementation Guide`, `Jira CSV/JSON/MD`, `PPTX`).
- `src/archdecision/evaluation/` & `src/archdecision/review/` — Offline ablation (`Precision@K`, `nDCG@10`), live HTML verification, experiment anti-leak guard, and FastAPI review UI.

---

## Open-Source References & Acknowledgments

- [`huggingface/sentence-transformers`](https://github.com/huggingface/sentence-transformers) (Apache-2.0)
- [`FlagOpen/FlagEmbedding`](https://github.com/FlagOpen/FlagEmbedding) — BGE-M3 (MIT)
- [`QwenLM/Qwen3-Embedding`](https://github.com/QwenLM/Qwen3-Embedding) (Apache-2.0)
- [`pgvector/pgvector`](https://github.com/pgvector/pgvector) (PostgreSQL License)
- [`MaartenGr/BERTopic`](https://github.com/MaartenGr/BERTopic) (MIT)
- [`embeddings-benchmark/mteb`](https://github.com/embeddings-benchmark/mteb) (Apache-2.0)
- Architectural inspiration (study-only): `alphagov/publishing-api`, `alphagov/collections`, `NatLibFi/Skosmos`, `NatLibFi/Annif`, `adr/madr`, `posthog/posthog`
- Stack: `FastAPI`, `DuckDB`, `NetworkX`, `scikit-learn`, `BeautifulSoup4`, `python-docx`, `python-pptx`
