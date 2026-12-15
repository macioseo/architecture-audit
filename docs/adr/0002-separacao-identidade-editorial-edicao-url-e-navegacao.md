# ADR-0002: Separação entre Identidade Editorial (`Document`), Edição (`Edition`), URL (`Route`) e Apresentação de Navegação

- **Status:** Aceito (implementação agendada na Etapa B)
- **Data:** 2026-12-15
- **Referências:** `alphagov/publishing-api`, `alphagov/collections`, `alphagov/govuk-developer-docs`

## Contexto e Problema

Crawlers tratam a URL como chave primária absoluta. Em migrações, trocas de slug, relançamentos ou testes de arquitetura, usar a URL como única identidade faz o sistema perder o histórico de decisões e tratar um conteúdo movido como página nova. Além disso, confundir taxonomia com menu ou listagem impede diagnosticar se o problema está no conteúdo, na classificação ou na navegação renderizada.

## Alternativas Consideradas

1. **Manter `url` como única chave de identidade** em páginas, seções e decisões.
2. **Modelar separadamente `Document` (`document_id`), `Edition` (`snapshot_id` + `content_hash`), `Route` (`url`, `canonical`, `status`) e `PresentationRole` (`topic_hub`, `editorial_collection`, `step_by_step_journey`, `facet`, etc.).**

## Decisão

Adotar a **Alternativa 2**, inspirada na arquitetura do GOV.UK (somente o padrão de domínio — sem importar dependência Ruby).

- `document_id` permanece estável quando a URL muda via `301` ou mapeamento editorial de migração.
- `PresentationRole` diferencia explicitamente:
  - **Hub temático (`topic_hub`)**: orienta escolhas e encaminha a páginas especializadas.
  - **Coleção editorial (`editorial_collection`)**: curadoria temática sem exigir hierarquia rígida.
  - **Jornada passo a passo (`step_by_step_journey`)**: sequência ordenada de tarefas.
  - **Faceta (`facet`)**: filtro útil para navegação que não necessariamente justifica landing page indexável.

## Consequências

- **Positivas:** permite auditar migrações sem perder histórico do Ledger; diagnostica separadamente falha de modelo de conteúdo, falha de taxonomia e falha de apresentação de hub/navegação.
- **Negativas:** exige um reconciliador simples de `document_id` entre snapshots (por URL exata, destino de 301 ou alta similaridade de `content_hash`).
