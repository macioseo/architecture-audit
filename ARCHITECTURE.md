# ARCHITECTURE.md — ArchDecision

**Autor:** José SEO Ayres (`maciotaseo@gmail.com` · https://maciota.com.br)  
**Propósito deste documento:** mapa canônico enxuto para economizar tokens e contexto em novas sessões. Leia este arquivo + [docs/STAGES.md](docs/STAGES.md) + os ADRs em [docs/adr/](docs/adr/) antes de modificar o domínio.

---

## 1. Tese do Sistema

O **ArchDecision** é um **Motor de Decisões e Governança sobre Arquitetura Web**, construído a partir de auditorias reais e padronizado em torno de uma unidade auditável: a **Decisão de Arquitetura / Intervenção Verificável**.

**Teste de integridade arquitetural:**
> Trocar uma exportação de crawler (Screaming Frog → outro) ou um modelo de embedding (`tfidf_svd` → `BGE-M3` → `Qwen3-Embedding-0.6B`) **não pode** alterar a identidade editorial dos documentos, apagar decisões anteriores no Ledger nem exigir reescrever a interface de revisão.

---

## 2. Fronteiras de Módulos (Alvo v0.2 — Etapa B)

```text
src/archdecision/
├── domain/        # Entidades puras e regras (Document, Edition, Route, Section,
│                  # TaxonomyConcept SKOS, ConceptAssignment, DetectedCluster,
│                  # ArchitectureDecision padronizada em 7 campos, Eligibility SEO/UX)
├── adapters/      # I/O plugável (Screaming Frog CSV, HTML sections, GSC+GA4,
│                  # SQLite Ledger, DuckDB/Parquet, EmbeddingProvider, Reranker, Antigravity JSONL)
├── pipeline/      # Orquestração offline (ingestão, 3 perguntas de auditoria,
│                  # geração do Mapa da Arquitetura Atual + Fila Padronizada de Intervenções)
├── evaluation/    # Benchmark offline (Precision@K, nDCG@K, abstenção, ablação vs baseline SF)
│                  # + verificação pós-publicação no HTML + guardião anti-vazamento de experimento
└── review/        # FastAPI REST + Web UI ergonômica (nunca roda crawl/embeddings no request HTTP)
```

*(Fronteiras ativas desde `v0.2.0`: `domain/` é 100% puro sem dependências de camadas externas; `adapters/`, `pipeline/`, `evaluation/` e `review/` expõem os contratos canônicos preservando compatibilidade com os submódulos internos.)*

---

## 3. Separações Fundamentais de Modelagem

### A. Identidade Editorial × Versão × URL × Apresentação (Padrão GOV.UK — ADR-0002)
- **`Document` (`document_id`)**: identidade editorial estável que sobrevive a trocas de URL e migrações.
- **`Edition` (`edition_id` / `snapshot_id`)**: estado versionado do conteúdo, `content_hash` e seções (`section_uid`).
- **`Route` (`url`, `canonical_url`, `http_status`, `indexable`)**: endereço publicado daquela edição.
- **`PresentationRole`**: separa explicitamente `topic_hub` (hub temático), `editorial_collection` (coleção curada), `step_by_step_journey` (sequência de tarefas), `facet` (filtro útil que não exige landing própria) e páginas especializadas (`guide`, `checklist`, `case_study`, `comparison`, `pricing`, `service`, `support`, `conversion_form`).

### B. Vocabulário Controlado × Classificação Sugerida × Cluster Detectado (Padrão Skosmos/Annif — ADR-0003)
- **`TaxonomyConcept` (SKOS mínimo)**: `concept_id`, `pref_label`, `alt_labels[]`, `broader_ids[]`, `related_ids[]`, `editorial_owner`, `status`.
- **`ConceptAssignment`**: distingue `source="editorial_approved"` de `source="model_suggested"`. O algoritmo sugere; a curadoria decide.
- **`DetectedCluster`**: descoberta não supervisionada por embeddings/BERTopic. Aponta oportunidades de hub ou desacordos, **sem** reescrever a taxonomia controlada.

### C. Quatro Camadas Analíticas Desacopladas (Nunca um único "Score SEO")
1. **Semântica**: BM25+ lexical + embeddings densos + RRF + reranker de próximo passo + relação editorial + abstenção (`nenhum_link`).
2. **Estrutural**: grafo dirigido completo (`Content` separado de `Navigation`/`Header`/`Footer`/`Aside`).
3. **Comportamental**: GSC + GA4 unidos estritamente no grão `(landing_url, período)`.
4. **Comercial e Editorial**: oferta, valor do lead, inventário de provas E-E-A-T (`afirmação → evidência → responsável → validade`), esforço, risco, responsável e separação rígida `editorial_quality` × `business_priority` (*Hard Gate*).

### D. Dois Registros de Decisão Distintos (ADR-0004)
- **ADRs do Software** (`docs/adr/`): decisões técnicas sobre o ArchDecision (formato MADR).
- **Ledger de Decisões de Arquitetura de Clientes** (`data/ledger.sqlite` → Postgres): decisões auditáveis por cliente nos 7 campos padronizados (*Unidade analisada, Problema observado, Evidência, Decisão proposta, Alternativa descartada, Implementação com escopo `pontual|template|estrutural`, Validação*).

---

## 4. Os 2 Artefatos Canônicos de Cada Auditoria

1. **Mapa da Arquitetura Atual** (responde primeiro pelo grafo real: *páginas estratégicas são encontráveis pelos caminhos certos? qual a dependência da navegação global? onde taxonomia, navegação e demanda discordam?*).
2. **Fila Padronizada de Intervenções** (responde *próximo passo útil* e *organização temática ajuda a decidir*, separando ações `pontual`, `template` e `estrutural`, com alternativa descartada, evidências das 4 camadas e plano de verificação).
