# ArchDecision — Motor de Decisões e Governança sobre Arquitetura Web

**Autor:** José SEO Ayres (`maciotaseo@gmail.com` · [https://maciota.com.br](https://maciota.com.br))

O **ArchDecision** é um motor de decisões sobre arquitetura de websites cuja unidade de valor é uma **intervenção verificável**:

> *"Neste parágrafo, adicione (ou corrija) um link para esta página, porque ela responde à próxima dúvida do leitor; hoje esse caminho não existe (ou está quebrado/errado); verifique no HTML após a publicação e meça se a mudança melhora a navegação e gera mais leads qualificados."*

---

## Princípios Arquiteturais

1. **Quatro camadas estritamente separadas** (sem colapsar tudo em um "score SEO" opaco):
   - **Semântica:** recuperação híbrida (BM25+ pt-BR + embeddings densos + RRF + reranker de próximo passo + relação editorial + limiar explícito de abstenção `nenhum_link`).
   - **Estrutural:** grafo dirigido completo (mantém `Navigation`, `Header`, `Footer`, `Aside` no grafo, mas gera embeddings **somente** das seções editoriais limpas).
   - **Comportamental:** junção disciplinada de GSC + GA4 estritamente no grão `(landing_url, período)` — nunca atribuindo consultas agregadas do GSC a sessões individuais.
   - **Comercial e Editorial:** separa **Qualidade Editorial** de **Prioridade de Negócio** com trava rígida (*Hard Gate*): um destino comercial valioso nunca aprova um link editorialmente fraco.
2. **Regras explícitas por finalidade (`seo` vs `ux`):**
   - `seo` bloqueia `4xx/5xx`, `3xx`, canonical conflitante e `noindex`.
   - `ux` mantém bloqueio a erros/redirects, mas permite `noindex` legítimo de jornada (ex.: formulário de orçamento/diagnóstico, checkout).
3. **Screaming Frog como fonte de dados e baseline:** o motor ingere exports reais (`internal_html.csv`, `all_inlinks.csv`, `semantically_similar.csv`) e realiza ablação offline contra o baseline de similaridade de página do Spider.
4. **Governança Editorial como ativo central:** todo ciclo de vida (`proposed` → `approved`/`rejected` com motivo estruturado → `published` → `verified` no HTML renderizado) fica registrado em SQLite (`data/ledger.sqlite`), com DDL pronto para evoluir para **Postgres + pgvector** (`sql/migration_postgres_pgvector.sql`) e **BigQuery**.
5. **Integração enxuta com Gemini no Antigravity:** exporta lotes JSONL contendo **apenas** as evidências coletadas (`export-llm-pack`) para refinar âncoras, explicações ou lacunas E-E-A-T diretamente aqui no Antigravity e importar de volta (`import-llm-pack`) sem inventar métricas.

---

## Como Executar o Piloto

### 1. Gerar e processar o site-piloto realista em pt-BR (Screaming Frog + 172 pares rotulados)
```powershell
$env:PYTHONPATH = "src"
python -m archdecision.cli --root . seed-pilot
```

### 2. Abrir a Web UI ergonômica (Fila de Intervenções + Rotulagem pt-BR + Benchmark + Governança)
```powershell
$env:PYTHONPATH = "src"
python -m archdecision.cli --root . serve --host 127.0.0.1 --port 8088
```
Acesse `http://127.0.0.1:8088`.

### 3. Ingerir exports reais do Screaming Frog de um cliente
Coloque `internal_html.csv`, `all_inlinks.csv`, opcionalmente `semantically_similar.csv`, `gsc_pages.csv`, `ga4_landing_pages.csv`, `business_metadata.csv` e `html_snapshots/` em `data/raw/<nome_snapshot>/` e rode:
```powershell
$env:PYTHONPATH = "src"
python -m archdecision.cli --root . ingest-sf --snapshot cliente_v1 --domain exemplo.com.br --raw-dir data/raw/cliente_v1
```

### 4. Usar modelos neurais locais (BGE-M3 / Qwen3-Embedding-0.6B)
```powershell
$env:PYTHONPATH = "src"
python -m archdecision.cli --root . seed-pilot --embedding bge_m3_dense
# ou --embedding qwen3_06b
```

### 5. Fluxo assistido com Gemini no Antigravity
```powershell
$env:PYTHONPATH = "src"
python -m archdecision.cli --root . export-llm-pack --output data/processed/llm_packs/propostos.jsonl
# Após revisar/enriquecer o JSONL com Gemini no Antigravity:
python -m archdecision.cli --root . import-llm-pack --input data/processed/llm_packs/revisados.jsonl
```

### 6. Rodar testes automatizados
```powershell
$env:PYTHONPATH = "src"
python -m pytest -v
```

---

## Estrutura do Repositório

- `configs/rules.yaml` — Regras de elegibilidade (`seo` vs `ux`), relações editoriais, limiares e motivos de rejeição.
- `configs/models.yaml` — Presets de embeddings/rerankers e suíte de ablação.
- `sql/pilot_sqlite.sql` — Schema operacional do Ledger em SQLite.
- `sql/migration_postgres_pgvector.sql` — DDL pronto para Postgres + `pgvector` e views analíticas.
- `src/archdecision/ingest/` — Extrator de seções com `section_uid` estável (SimHash), ingestor Screaming Frog, junção GSC+GA4 e gerador piloto pt-BR.
- `src/archdecision/retrieval/` — BM25+ pt-BR, camada plugável de embeddings (`sentence-transformers` / `tfidf_svd`), reranker de próximo passo e regras SEO/UX.
- `src/archdecision/decisions/` — Motor de intervenções (novos links + correção de destino errado), auditoria dos 3 mapas e ponte Antigravity/Gemini.
- `src/archdecision/eval/` — `Precision@K`, `nDCG@K`, acurácia de abstenção, taxa de vazamento inelegível e harness de ablação.
- `src/archdecision/verify/` — Verificador pós-publicação no HTML renderizado e guardião anti-contaminação de experimentos.
- `src/archdecision/web/` — API FastAPI + Web UI acessível.

---

## Referências e Créditos da Comunidade

Este framework se apoia e agradece às seguintes referências abertas e documentação técnica:
- [`huggingface/sentence-transformers`](https://github.com/huggingface/sentence-transformers) (Apache-2.0)
- [`FlagOpen/FlagEmbedding`](https://github.com/FlagOpen/FlagEmbedding) — BGE-M3 (MIT)
- [`QwenLM/Qwen3-Embedding`](https://github.com/QwenLM/Qwen3-Embedding) (Apache-2.0)
- [`pgvector/pgvector`](https://github.com/pgvector/pgvector) (PostgreSQL License)
- [`MaartenGr/BERTopic`](https://github.com/MaartenGr/BERTopic) (MIT)
- [`embeddings-benchmark/mteb`](https://github.com/embeddings-benchmark/mteb) (Apache-2.0)
- `DuckDB`, `FastAPI`, `NetworkX`, `scikit-learn`, `BeautifulSoup4`
- Documentação oficial: Google Search Central (Crawlable Links & Helpful Content / E-E-A-T) e Screaming Frog SEO Spider (Semantically Similar Pages & Outliers).
