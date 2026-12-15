# ArchDecision — Motor de Decisões e Governança sobre Arquitetura Web

> *[Read in English](../README.md)*

**Autor:** José SEO Ayres (`maciotaseo@gmail.com` · [https://maciota.com.br](https://maciota.com.br))

O **ArchDecision** é um motor de decisões sobre arquitetura de websites cuja unidade de valor é uma **intervenção verificável**:

> *"Neste parágrafo, adicione (ou corrija) um link para esta página, porque ela responde à próxima dúvida do leitor; hoje esse caminho não existe (ou está quebrado/errado); verifique no HTML após a publicação e meça se a mudança melhora a navegação e gera mais leads qualificados."*

---

## Principais Capacidades (`v0.8.1`)

- **Quatro Camadas Desacopladas:** Semântica (híbrido BM25+ + embeddings + RRF + reranker + abstenção `nenhum_link`), Estrutural (grafo completo por zona DOM), Comportamental (GSC + GA4 no grão `landing_url_period` + fluxo GA4 `Page referrer → Page path` sem precisar de BigQuery) e Comercial/Editorial (com *Hard Gate* de qualidade editorial).
- **Identidade GOV.UK & Taxonomia SKOS (`ADR-0002`, `ADR-0003`):** separa `Document` / `Edition` / `Route` / `PresentationRole` (`topic_hub`, `editorial_collection`, `step_by_step_journey`, `facet`) e mantém vocabulário controlado SKOS distinto de sugestões automáticas e clusters.
- **Indexabilidade = Entendimento pela Máquina (`ADR-0005`):** audita coerência `H1 → H2 → H3`, contexto de imagens (`ALT` + `filename`), URLs/facetas/cadeias `3xx`, `JSON-LD` Schema.org e garante que **Money Pages** recebam peso arquitetural `>= Home`.
- **Entregáveis Completos (`export-deliverables`):** `google_docs_report.md`, `executive_report.docx`, `implementation_guide.md`, `jira_tickets.csv/.json/.md` e `executive_presentation.pptx` (12 slides).
- **Isolamento por Cliente/Mês:** `E:\Clientes\Neil Patel\Clientes\<Cliente>\Arquitetura\<AAAA-MM>\` com `init-audit`, `ingest-sf`, `serve` e `verify-html`.

Veja o manual passo a passo em [MANUAL_EXECUCAO_JUNIOR.md](MANUAL_EXECUCAO_JUNIOR.md) ([HTML](MANUAL_EXECUCAO_JUNIOR.html)).
