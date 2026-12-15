# Playbook de Coleta GA4 (Sem BigQuery) & BigQuery SQL — ArchDecision

**Autor:** José SEO Ayres (`maciotaseo@gmail.com` · https://maciota.com.br)

Como nem sempre há acesso ao BigQuery do cliente, o ArchDecision aceita **o mesmo formato de transições (`navigation_transitions.csv`)** vindo de 3 caminhos progressivos.

---

## Opção 1 — GA4 Padrão Sem BigQuery (Recomendada quando só há acesso ao GA4 UI/API)

Em vez de tentar exportar o PDF limitado do *Path Exploration* (Exploração de Caminho), use uma **Exploração em Tabela Livre (Free Form)** ou **GA4 Data API (`runReport`)**:

1. **Recorte de URLs (80/20):**
   - Faça a união: **Top 100 Impressões GSC ∪ Top 100 Sessões GA4 ∪ Money Pages / Hubs estratégicos**.
   - Remova parâmetros de tracking (`utm_*`, `fbclid`, `gclid`) antes de ranquear.
2. **Arquivo 1 — `gsc_pages.csv`** (grão: `landing_url, período` — 28 ou 90 dias):
   - Colunas: `landing_url`, `impressions`, `clicks`, `avg_position`, `top_queries` (separadas por `|`).
3. **Arquivo 2 — `ga4_landing_pages.csv`** (grão: `landing_url, período`):
   - Dimensão: `Landing page + query string` (normalizada).
   - Métricas: `sessions`, `engaged_sessions`, `key_events`, `internal_link_clicks` (se existir GTM), `bounce_rate`, `views_per_session`.
4. **Arquivo 3 — `navigation_transitions.csv`** (reconstrução do fluxograma sem BigQuery):
   - No GA4 **Explorar → Forma Livre**, use:
     - **Dimensões (arrastar para *Linhas*):** `Referenciador da página` (`Page referrer`, filtrada para conter o domínio do cliente) + `Caminho da página e classe da tela` (`Page path and screen class`).
     - **Métricas (arrastar para *Valores*):** `Visualizações` (`Views`), `Eventos principais` (`Key events`) e `Taxa de rejeição` (`Bounce rate`).
   - Exporte como CSV para `raw\navigation_transitions.csv` (o ArchDecision já remove automaticamente as linhas `#` de cabeçalho do GA4, lê cabeçalhos em pt-BR/en-US e converte `%` e vírgula decimal).
   - O `ArchDecision` normaliza os caminhos internos e cruza automaticamente com os links reais do Screaming Frog.

---

## Opção 2 — BigQuery (`events_*`) quando o cliente possui exportação ativa

Execute a query abaixo no BigQuery (substituindo `SEU_PROJETO.analytics_XXXXX.events_*` e as datas) e salve o resultado como `navigation_transitions.csv`:

```sql
WITH page_sequence AS (
  SELECT
    user_pseudo_id,
    (SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_id') AS ga_session_id,
    event_timestamp,
    REGEXP_REPLACE(
      (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'page_location'),
      r'\?.*$', ''
    ) AS source_url,
    LEAD(
      REGEXP_REPLACE(
        (SELECT value.string_value FROM UNNEST(event_params) WHERE key = 'page_location'),
        r'\?.*$', ''
      )
    ) OVER (
      PARTITION BY user_pseudo_id, (SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_id')
      ORDER BY event_timestamp
    ) AS target_url
  FROM `SEU_PROJETO.analytics_XXXXX.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20261101' AND '20261130'
    AND event_name = 'page_view'
),
session_conversions AS (
  SELECT
    user_pseudo_id,
    (SELECT value.int_value FROM UNNEST(event_params) WHERE key = 'ga_session_id') AS ga_session_id,
    COUNTIF(event_name IN ('generate_lead', 'purchase', 'sign_up', 'contact_submit')) AS session_key_events
  FROM `SEU_PROJETO.analytics_XXXXX.events_*`
  WHERE _TABLE_SUFFIX BETWEEN '20261101' AND '20261130'
  GROUP BY 1, 2
),
source_totals AS (
  SELECT source_url, COUNT(*) AS source_views
  FROM page_sequence
  GROUP BY 1
)
SELECT
  p.source_url,
  p.target_url,
  'bigquery_events' AS source_type,
  COUNT(*) AS transitions_count,
  ROUND(COUNT(*) / ANY_VALUE(st.source_views), 4) AS transition_rate,
  SUM(COALESCE(sc.session_key_events, 0)) AS downstream_key_events
FROM page_sequence p
JOIN source_totals st ON st.source_url = p.source_url
LEFT JOIN session_conversions sc
  ON sc.user_pseudo_id = p.user_pseudo_id AND sc.ga_session_id = p.ga_session_id
WHERE p.target_url IS NOT NULL
  AND p.source_url <> p.target_url
GROUP BY 1, 2
HAVING transitions_count >= 5
ORDER BY transitions_count DESC;
```

> **Regra de ouro de granularidade:** nunca atribua consultas agregadas do GSC a sessões individuais do GA4/BigQuery; o cruzamento GSC × GA4 permanece estritamente em `(landing_url, período)`.
