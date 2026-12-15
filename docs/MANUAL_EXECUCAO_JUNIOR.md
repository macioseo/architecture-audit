# Manual de Execução da Auditoria — Nível Júnior (Passo a Passo)

**Autor:** José SEO Ayres (`maciotaseo@gmail.com` · [https://maciota.com.br](https://maciota.com.br))  
**Sistema:** ArchDecision (`v0.8.0`)  
**Objetivo:** Permitir que qualquer analista júnior execute uma auditoria completa de Arquitetura da Informação, Linkagem Interna, Indexabilidade (= Entendimento pela Máquina) e Jornada de Conversão do início ao fim — sem pular etapas, sem errar nomes de arquivos/colunas e entregando todos os artefatos prontos para o cliente.

---

## Visão Geral do Cronograma e Tempos

| Etapa | Momento | Tempo Estimado | Quem Faz | Saída Principal |
| :--- | :--- | :---: | :--- | :--- |
| **Fase 0 — Alinhamento & Money Pages** | Dia 1 (antes do crawl) | 20 min | Júnior + Dono/Account | Lista de **URLs de Valor** (`money_pages`) + acessos |
| **Fase 1 — Coleta de Dados** | Dia 1 | 60–90 min | Júnior | CSVs brutos (Screaming Frog, GSC, GA4, Negócio) |
| **Fase 2 — Organização das Pastas** | Dia 1 | 15 min | Júnior | Pasta `data/raw/<cliente_v1>/` validada |
| **Fase 3 — Execução do Motor** | Dia 1 | 5–15 min | Júnior (CLI) | Banco atualizado + `architecture_map` + Fila |
| **Fase 4 — Revisão Humana na Web UI** | Dia 2 | 45–60 min | Júnior + Revisor Sênior | Fila aprovada/rejeitada/inconclusiva + SKOS revisado |
| **Fase 5 — Geração dos Entregáveis** | Dia 2 | 5 min | Júnior (CLI) | GDocs MD, `.docx`, Guia, Tickets Jira e Slides `.pptx` |
| **Fase 6 — Pós-Publicação & Medição** | 7–28 dias após deploy | 20 min | Júnior | Verificação `verify-html` + leitura de impacto |

---

## Fase 0 — Pré-Requisitos e Definição de URLs de Valor (20 min)

**Antes de abrir qualquer ferramenta**, preencha estas 4 informações com o cliente ou gestor da conta:

1. **Domínio oficial** (com `https://` e com/sem `www`, ex.: `exemplo.com.br`).
2. **Lista explícita das URLs de Valor (*Money Pages*):** as páginas que geram dinheiro direto para o proprietário do site (serviços principais, planos/preços, categorias campeãs de receita, hubs de conversão).
   - **Regra obrigatória:** na auditoria, essas URLs devem ser tratadas com **peso arquitetural igual ou superior ao da própria Home** (profundidade <= 2 e alta concentração de links editoriais).
3. **Janela de dados:** padrão de **28 dias** ou **90 dias** fechados (use exatamente a mesma janela no GSC e no GA4!).
4. **Acessos necessários:** Screaming Frog SEO Spider, Google Search Console (GSC), Google Analytics 4 (GA4) e Python instalado na máquina (`e:\Clientes\LinkBuilding`).

---

## Fase 1 — Coleta dos Dados e Montagem das Planilhas (60–90 min)

### Regra de Recorte (80/20 para GSC e GA4)
Para não travar em sites gigantes, trabalhe no recorte:
> **Top 100 URLs por Impressões no GSC** $\cup$ **Top 100 URLs por Sessões no GA4** $\cup$ **Todas as Money Pages / Hubs estratégicos**

*(Atenção: remova parâmetros de tracking como `?utm_...`, `?fbclid=...`, `?gclid=...` antes de montar o Top 100.)*

---

### 1.1 Exports do Screaming Frog (Obrigatórios)

1. Abra o Screaming Frog, configure **Spider → Crawl** e rode o crawl completo do domínio (se o site depender de JS para renderizar conteúdo, ative *JavaScript Rendering*).
2. Exporte os arquivos abaixo para a pasta do cliente:

#### Arquivo 1: `internal_html.csv` (**OBRIGATÓRIO**)
No Screaming Frog: aba **Internal** → filtro **HTML** → **Export**.

| Coluna (Inglês / PT-BR) | Obrigatória? | Para que serve | Exemplo |
| :--- | :---: | :--- | :--- |
| `Address` (ou `URL` / `Endereço`) | **Sim** | Identifica cada página | `https://exemplo.com.br/servicos/consultoria` |
| `Status Code` (ou `Código de status`) | **Sim** | Detecta `200`, `301`, `404`, `500` | `200` |
| `Indexability` (ou `Indexabilidade`) | **Sim** | `Indexable` vs `Non-Indexable` | `Indexable` |
| `Meta Robots 1` | Sim | Detecta `noindex`, `nofollow` | `index,follow` |
| `Canonical Link Element 1` | Sim | Detecta canonical conflitante | `https://exemplo.com.br/servicos/consultoria` |
| `Title 1` | Sim | Título da página | `Consultoria SEO Técnica \| Exemplo` |
| `H1-1` | Sim | Tema central da página | `Consultoria de SEO Técnico` |
| `Crawl Depth` | Sim | Distância em cliques da Home | `2` |
| `Unique Inlinks` | Sim | Quantos links internos apontam para ela | `14` |
| `Unique Outlinks` | Opcional | Quantos links saem dela | `22` |
| `Word Count` | Opcional | Volume de palavras | `1450` |
| `Cluster` / `Template` / `Page Role` | Opcional | Se não vier, o motor infere pela URL/título | `service` |

#### Arquivo 2: `all_inlinks.csv` (**OBRIGATÓRIO para mapa completo**)
No Screaming Frog: **Bulk Export → Links → All Inlinks**.

| Coluna | Obrigatória? | Para que serve | Exemplo |
| :--- | :---: | :--- | :--- |
| `Source` (ou `Origem`) | **Sim** | Página onde o link está | `https://exemplo.com.br/guia-seo` |
| `Destination` (ou `Destino`) | **Sim** | Para onde o link aponta | `https://exemplo.com.br/servicos/consultoria` |
| `Anchor` (ou `Texto âncora`) | Sim | Texto clicável do link | `consultoria de SEO técnico` |
| `Link Position` (ou `Posição do link`) | **Sim** | Separa `Content` de `Navigation`/`Header`/`Footer` | `Content` |
| `Status Code` | Sim | Status HTTP do destino | `200` |
| `Follow` | Opcional | `true` ou `false` (`nofollow`) | `true` |

#### Arquivo 3: `semantically_similar.csv` (**Opcional — Baseline de comparação**)
Se você configurou embeddings no Screaming Frog: aba **Content → Semantically Similar** → **Export**.
- Colunas esperadas: `Address`, `Closest Semantically Similar Address`, `Semantic Similarity Score`.

---

### 1.2 Exports do Google Search Console e GA4 (Sem precisar de BigQuery)

#### Arquivo 4: `gsc_pages.csv` (**Recomendado**)
No GSC: **Desempenho → Resultados da pesquisa → Páginas** (mesma janela de 28 ou 90 dias). Exporte e deixe exatamente com estas colunas:

| Coluna | Tipo | Exemplo |
| :--- | :--- | :--- |
| `landing_url` | URL completa | `https://exemplo.com.br/guia-seo` |
| `impressions` | Inteiro | `42000` |
| `clicks` | Inteiro | `2850` |
| `avg_position` | Decimal | `4.1` |
| `top_queries` | Texto separado por `\|` (opcional) | `auditoria seo\|como fazer auditoria seo` |

#### Arquivo 5: `ga4_landing_pages.csv` (**Recomendado**)
No GA4: **Relatórios → Engajamento → Páginas de destino** (mesmo período do GSC). Normalize removendo `?utm_...` e salve com estas colunas:

| Coluna | Tipo | Exemplo |
| :--- | :--- | :--- |
| `landing_url` | URL completa ou `/caminho` | `https://exemplo.com.br/guia-seo` |
| `sessions` | Inteiro | `3100` |
| `engaged_sessions` | Inteiro | `2150` |
| `key_events` | Inteiro (conversões/leads) | `18` |
| `internal_link_clicks` | Inteiro (`0` se não houver GTM) | `190` |
| `bounce_rate` | Decimal (`0.0` a `1.0`) | `0.34` |

#### Arquivo 6: `navigation_transitions.csv` (**Recomendado — Substitui o PDF limitado do GA4**)
No GA4: vá em **Explorar → Em branco (Forma Livre)**:
- **Dimensões:** `Page referrer` (Origem da página — filtre *Contém* `exemplo.com.br`) e `Page path and screen class` (Caminho da página).
- **Métricas:** `Views`, `Key events`, `Bounce rate`.
- Exporte como CSV e salve como `navigation_transitions.csv`. *(Se o cliente tiver BigQuery, rode a query de `docs/GA4_AND_BIGQUERY_PLAYBOOK.md` e salve no mesmo arquivo.)*

---

### 1.3 Planilhas de Negócio, Performance e HTML (Opcionais que elevam a precisão)

#### Arquivo 7: `business_metadata.csv` (**Opcional — Camada Comercial & E-E-A-T**)
Preencha para as principais URLs (especialmente *Money Pages*, cases e guias):

| Coluna | O que colocar | Exemplo |
| :--- | :--- | :--- |
| `url` | URL completa | `https://exemplo.com.br/servicos/consultoria` |
| `offer_name` | Nome do serviço/produto | `Consultoria SEO Técnica` |
| `segment` | `b2b` ou `b2c` | `b2b` |
| `lead_value_brl` | Valor médio estimado do lead/venda (R$) | `5800` |
| `proof_inventory_count` | Qtd de provas reais na página (cases, dados, amostras) | `4` |
| `author_name` | Nome do autor/revisor | `José SEO Ayres` |
| `author_credential` | Cargo/credencial visível | `Especialista em SEO Técnico` |
| `last_reviewed_at` | Data da última revisão (`AAAA-MM-DD`) | `2026-11-20` |

#### Arquivo 8: `crux_metrics.csv` (**Opcional — Core Web Vitals reais 28d**)
Colunas: `url`, `form_factor` (`PHONE` ou `DESKTOP`), `lcp_p75_ms`, `inp_p75_ms`, `cls_p75`.

#### Pasta 9: `html_snapshots/` + `html_manifest.json` (**Opcional — Habilita auditoria `H1→H2→H3`, `ALT`/filename e `JSON-LD`**)
- Salve os arquivos `.html` das páginas principais em `html_snapshots/` e crie `html_manifest.json` mapeando `{"https://exemplo.com.br/pagina": "html_snapshots/pagina.html"}`.
- Se o Screaming Frog exportou HTMLs ou você rodou `template_ux_samples.json` (Playwright), coloque também na pasta.

---

## Fase 2 — Estrutura Exata de Pastas (15 min)

Dentro de `e:\Clientes\LinkBuilding\`, crie uma pasta com o nome do cliente e versão do snapshot (ex.: `cliente_acme_v1`):

```text
e:\Clientes\LinkBuilding\data\raw\cliente_acme_v1\
├── internal_html.csv            (Obrigatório)
├── all_inlinks.csv              (Obrigatório)
├── semantically_similar.csv     (Opcional - baseline Screaming Frog)
├── gsc_pages.csv                (Recomendado)
├── ga4_landing_pages.csv        (Recomendado)
├── navigation_transitions.csv   (Recomendado - GA4 Forma Livre ou BigQuery)
├── business_metadata.csv        (Opcional - oferta, valor lead, provas, autor)
├── crux_metrics.csv             (Opcional - LCP, INP, CLS reais)
├── html_manifest.json           (Opcional - ativa auditoria HTML/H1-H3/ALT/JSON-LD)
└── html_snapshots\              (Opcional - arquivos .html)
```

> **Checklist rápido antes de rodar:**
> - Todos os CSVs estão salvos em **UTF-8**?
> - Os domínios batem (`https://` consistente, sem misturar `http://` com `https://`)?
> - Você já tem a lista das **Money Pages** separada?

---

## Fase 3 — Execução do Motor no Terminal (5–15 min)

Abra o PowerShell na pasta `e:\Clientes\LinkBuilding` e execute os 3 comandos na sequência:

### Passo 3.1 — Ingerir o site e gerar o diagnóstico inicial
*(Substitua `cliente_acme_v1`, `acme.com.br` e as URLs de `--money-pages` pelos dados reais do cliente.)*
```powershell
$env:PYTHONPATH = "src"
python -m archdecision.cli --root . ingest-sf `
  --snapshot cliente_acme_v1 `
  --domain acme.com.br `
  --raw-dir data/raw/cliente_acme_v1 `
  --period-start 2026-11-01 `
  --period-end 2026-11-30 `
  --money-pages "https://acme.com.br/servico-principal,https://acme.com.br/planos-precos"
```

### Passo 3.2 — (Opcional) Comparar modelos de embedding se já tiver amostra rotulada
```powershell
python -m archdecision.cli --root . benchmark-models --snapshot cliente_acme_v1 --backends tfidf_svd,minilm_multilingual
```

### Passo 3.3 — Abrir a Web UI para revisão humana
```powershell
python -m archdecision.cli --root . serve --host 127.0.0.1 --port 8088
```
Acesse no navegador: `http://127.0.0.1:8088`.

---

## Fase 4 — Revisão Humana na Web UI (45–60 min)

**Regra de ouro:** nunca entregue recomendações automáticas ao cliente sem revisão humana.

1. **Aba `Fila de intervenções`:**
   - Navegue com o mouse ou teclado (`J` / `K`).
   - Para cada card, confira: **Trecho de origem**, **Destino proposto**, **Relação** (`explica`, `compara`, `comprova`, `resolve_objecao`, `leva_a_oferta`, `leva_ao_suporte`), **Escopo** (`pontual` / `template` / `estrutural`) e **Alternativa descartada**.
   - Ajuste a **Âncora sugerida** se necessário para soar 100% natural no parágrafo.
   - Tome a decisão:
     - **Aprovar (`A`):** faz sentido editorial e de negócio.
     - **Rejeitar com motivo (`R`):** escolha o motivo estruturado (ex.: *Vizinho temático sem utilidade*, *Pitch comercial precoce*, *Trecho autossuficiente*). **Não pule o motivo** — é ele que calibra o motor!
     - **Marcar inconclusivo:** quando depender de dado faltante ou validação do cliente.
2. **Aba `Mapa & Taxonomia SKOS`:**
   - Verifique na tabela da **Pergunta 1** quais páginas estratégicas estão com `0` links editoriais.
   - Aprove ou rejeite as sugestões de conceitos SKOS para eliminar desacordos.
3. **Aba `Rotulagem pt-BR`:**
   - Registre de 10 a 20 novos pares reais do cliente por auditoria (incluindo casos onde a resposta certa é `__NONE__` = nenhum link) para construir a base histórica da agência.

*(Dica: se quiser ajuda do Gemini no Antigravity para polir âncoras e lacunas de E-E-A-T das propostas, rode `export-llm-pack`, peça a revisão com base apenas nas evidências exportadas e importe com `import-llm-pack`.)*

---

## Fase 5 — Geração e Entrega do Pacote Final (5 min)

Com a fila revisada, gere os **5 artefatos finais de entrega** no PowerShell:

```powershell
$env:PYTHONPATH = "src"
python -m archdecision.cli --root . export-deliverables --snapshot cliente_acme_v1
```

Os arquivos estarão prontos em `e:\Clientes\LinkBuilding\data\processed\cliente_acme_v1\deliverables\`:

| Arquivo Gerado | Onde Usar / Para Quem Entregar |
| :--- | :--- |
| `executive_presentation.pptx` | **Reunião de apresentação** com diretoria/cliente (12 slides já formatados no template visual). |
| `executive_report.docx` | **Relatório formal Word** enviado por e-mail/proposta (mesmas cores e fontes dos slides). |
| `google_docs_report.md` | **Google Docs colaborativo** (importar/colar Markdown no Drive para comentários do cliente). |
| `implementation_guide.md` | **Time técnico e redatores** (checklists Dev + Editorial + exemplos exatos por seção). |
| `jira_tickets.csv` (e `.json`/`.md`) | **Importar direto no Jira** (*Project → Import Issues from CSV*) com todas as lacunas e critérios de aceite. |

*(Além disso, os artefatos base `architecture_map.md/.json` e `interventions_queue.csv/.md` ficam em `data/processed/<snapshot>/artifacts/`.)*

---

## Fase 6 — Publicação, Verificação e Medição (7 a 28 dias depois)

Depois que o time do cliente publicar as mudanças no site:

1. **Marque as intervenções como `Publicado`** na Web UI (ou confira no site).
2. **Verifique no HTML ao vivo** se o link foi inserido na seção certa e com a âncora correta:
   ```powershell
   $env:PYTHONPATH = "src"
   python -m archdecision.cli --root . verify-html --intervention-id <ID_DA_INTERVENCAO> --live
   ```
3. **Meça na sequência correta (sem pular etapas):**
   - **Dias 1–7:** link presente no HTML + primeiros cliques na transição (`navigation_transitions.csv` / GTM).
   - **Dias 14–28:** variação de impressões/cliques orgânicos (`gsc_pages.csv`) e eventos-chave/leads no destino (`ga4_landing_pages.csv`).

---

## Resolução Rápida de Problemas Comuns (Troubleshooting)

| Erro / Sintoma | Causa Provável | Como Resolver |
| :--- | :--- | :--- |
| `Arquivo obrigatório não encontrado: internal_html.csv` | Nome do arquivo exportado está diferente (ex.: `internal_all.csv`) | Renomeie exatamente para `internal_html.csv`. |
| `Coluna de URL ausente em internal_html.csv` | Separador ou encoding estranho ao salvar no Excel | Salve no Excel como **CSV UTF-8 (delimitado por vírgula)** ou exporte direto do Screaming Frog. |
| `html_semantics_and_schema` aparece `available: false` | Faltou `html_manifest.json` na pasta `raw` | Opcional: exporte os HTMLs ou ignore se o foco daquela rodada for apenas grafo/GSC/GA4. |
| `uvicorn` / `serve` falha por porta em uso | Já existe outro servidor rodando na porta `8088` | Troque para `--port 8090` e acesse `http://127.0.0.1:8090`. |
| `verify-html --live` bloqueia a URL | Você testou uma URL `localhost` / IP interno | Por segurança anti-SSRF, `--live` só aceita domínios públicos; para local, use `--html-file caminho.html`. |
