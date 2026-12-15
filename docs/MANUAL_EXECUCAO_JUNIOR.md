# Manual de Execução da Auditoria — Nível Júnior (Passo a Passo)

## Controle de Informação Documentada (Ref. ISO 9001 Cláusula 7.5)

| Campo | Valor |
| :--- | :--- |
| **Código do Documento** | `DOC-ARCH-MAN-001` |
| **Versão do Manual** | `1.4.1` (compatível com **ArchDecision `v0.9.0`**) |
| **Status** | `Aprovado` |
| **Data da Versão** | `2026-12-15` |
| **Autor** | José SEO Ayres (`maciotaseo@gmail.com` · [https://maciota.com.br](https://maciota.com.br)) |
| **Aprovador / Responsável Técnico** | José SEO Ayres |
| **Aplicabilidade** | Todas as auditorias alocadas em `E:\Clientes\Neil Patel\Clientes\<Cliente>\Arquitetura\<AAAA-MM>\` |
| **Ciclo de Revisão** | A cada nova release `MINOR`/`MAJOR` do ArchDecision ou trimestralmente |

### Histórico de Revisões deste Manual

| Versão | Data | Responsável | Alterações Realizadas |
| :---: | :---: | :--- | :--- |
| `1.0.0` | `2026-12-15` | José SEO Ayres | Versão inicial com cronograma, 9 fontes/CSVs, comandos CLI, Web UI e troubleshooting (`c6bc581`). |
| `1.1.0` | `2026-12-15` | José SEO Ayres | Revisão sequencial: pré-teste de ambiente, formatação decimal/UTF-8, portões entre fases, aviso de terminal ocupado no `serve`, passo a passo GA4 Forma Livre, `html_manifest.json` e importação Google Docs/Jira (`b4bb4bd`). |
| `1.1.1` | `2026-12-15` | José SEO Ayres | Adaptação de todos os caminhos e comandos para pasta isolada `E:\Clientes\Neil Patel\Clientes\<Cliente>\<AAAA-MM>\` (`init-audit`, `--client`, `--period`) (`8f8a29c`). |
| `1.2.0` | `2026-12-15` | José SEO Ayres | Inclusão do Controle de Informação Documentada (Código, Versão, Status, Aprovador e Histórico de Revisões) conforme diretriz global ISO 9001 Cl. 7.5 (`2ce14cf`). |
| `1.3.0` | `2026-12-15` | José SEO Ayres | Inclusão da **Lista de Checagem Rápida** no início do manual e versão HTML interativa (`16dc4bc`, `87fad2a`). |
| `1.3.1` | `2026-12-15` | José SEO Ayres | Ajuste da pasta padrão da auditoria para subpasta `Arquitetura\` (`021663f`). |
| `1.3.2` | `2026-12-15` | José SEO Ayres | Correção da ordem da hierarquia para `E:\Clientes\Neil Patel\Clientes\<Cliente>\Arquitetura\<AAAA-MM>\`. |
| `1.4.0` | `2026-12-15` | José SEO Ayres | Contextualização da desativação da API gratuita do Gemini no Screaming Frog; fluxo oficial com `Store HTML` (`Bulk Export → Web → All Page Source`), `build-html-manifest` e fallback seguro `fetch-htmls` (`ArchDecision v0.9.0`). |
| `1.4.1` | `2026-12-15` | José SEO Ayres | Atualização dos rótulos reais do GA4 pt-BR (`Referenciador da página`, `Caminho da página e classe da tela`, `Visualizações`, `Eventos principais`, `Taxa de rejeição`), instruções de *Linhas/Valores* e suporte automático a cabeçalho `#` e `%` do export GA4. |

---

**Para quem é este manual:** analista júnior executando uma auditoria completa de **Arquitetura da Informação, Linkagem Interna, Indexabilidade (= Entendimento pela Máquina) e Jornada de Conversão** do zero até a entrega final para o cliente.

> **Regra de ouro antes de começar:** siga as fases **na ordem exata** (Fase 0 → Fase 6). Não pule para a Fase 3 antes de validar o checklist da Fase 2.

---

## Lista de Checagem Rápida (Entrada → Pasta → Limpeza)

Use esta tabela como resumo de bolso antes de rodar a auditoria. Todos os arquivos entram na pasta **`raw\`** do mês da auditoria (`E:\Clientes\Neil Patel\Clientes\<Cliente>\Arquitetura\<AAAA-MM>\raw\`):

| # | Documento de Entrada (Onde Exportar) | Colunas Principais Exigidas | Arquivo & Pasta de Destino | Preparação e Limpeza Obrigatória |
| :-: | :--- | :--- | :--- | :--- |
| **1** | **Screaming Frog:** `Internal → HTML → Export` *(Obrigatório)* | `Address`, `Status Code`, `Indexability`, `Meta Robots 1`, `Canonical Link Element 1`, `Title 1`, `H1-1`, `Crawl Depth`, `Unique Inlinks` | `raw\internal_html.csv` | Salvar em **CSV UTF-8**; manter `https://` consistente (com ou sem `www` igual em todo o pacote). |
| **2** | **Screaming Frog:** `Bulk Export → Links → All Inlinks` *(Obrigatório)* | `Source`, `Destination`, `Anchor`, `Link Position`, `Status Code`, `Follow` | `raw\all_inlinks.csv` | Garantir que `Link Position` veio preenchida (`Content`, `Navigation`, `Header`, `Footer`). |
| **3** | **Screaming Frog:** `Content → Semantically Similar` *(Opcional)* | `Address`, `Closest Semantically Similar Address`, `Semantic Similarity Score` | `raw\semantically_similar.csv` | Exportar apenas se os embeddings do Spider estiverem habilitados; decimal com ponto (`.`). |
| **4** | **Google Search Console:** `Desempenho → Páginas` *(Recomendado)* | `landing_url`, `impressions`, `clicks`, `avg_position`, `top_queries` | `raw\gsc_pages.csv` | Recorte **Top 100 Impressões ∪ Top 100 GA4 ∪ Money Pages**; mesma janela de datas do GA4; renomear cabeçalhos. |
| **5** | **GA4:** `Engajamento → Páginas de destino` *(Recomendado)* | `landing_url`, `sessions`, `engaged_sessions`, `key_events`, `internal_link_clicks`, `bounce_rate` | `raw\ga4_landing_pages.csv` | **Remover `?utm_...`/`fbclid`/`gclid`**; converter `bounce_rate` para decimal (`34%` → `0.34`); usar `0` se não houver GTM. |
| **6** | **GA4:** `Explorar → Forma Livre` *(ou BigQuery SQL)* *(Recomendado)* | `Page referrer`, `Page path and screen class`, `Views`, `Key events`, `Bounce rate` | `raw\navigation_transitions.csv` | Filtrar `Page referrer` **contém** o domínio do cliente (remove tráfego externo); limpar parâmetros de URL. |
| **7** | **Planilha Interna (Negócio / E-E-A-T):** *(Opcional)* | `url`, `offer_name`, `segment`, `lead_value_brl`, `proof_inventory_count`, `author_name`, `author_credential`, `last_reviewed_at` | `raw\business_metadata.csv` | Preencher ao menos para *Money Pages*, cases e guias; remover `R$` de `lead_value_brl`; data `AAAA-MM-DD`. |
| **8** | **CrUX / PageSpeed:** *(Opcional)* | `url`, `form_factor`, `lcp_p75_ms`, `inp_p75_ms`, `cls_p75` | `raw\crux_metrics.csv` | `lcp_p75_ms` e `inp_p75_ms` em milissegundos (ex.: `2400`, não `2.4s`); `cls_p75` com ponto (`0.08`). |
| **9** | **HTMLs das Páginas Principais:** *(Opcional)* | Mapa JSON `{"https://...": "html_snapshots/pagina.html"}` | `raw\html_snapshots\*.html` + `raw\html_manifest.json` | Conferir JSON válido (sem vírgula após o último item e usando `/` no caminho); ativa auditoria `H1→H2→H3`, `ALT` e `JSON-LD`. |

> **Conferência de 10 segundos:** `internal_html.csv` + `all_inlinks.csv` estão em `raw\`? Nomes tudo em minúsculas? Sem `.xlsx`? Sem `%` ou `,` em decimais? Então está pronto para rodar!

---

## Mapa Rápido de Fases, Momentos e Tempos

| Fase | Momento | Tempo | Responsável | O que precisa sair pronto desta fase |
| :--- | :--- | :---: | :--- | :--- |
| **0. Preparação & Money Pages** | Dia 1 (manhã) | 20 min | Júnior + Gestor/Cliente | Ambiente testado + lista de **URLs de Valor** + janela de datas |
| **1. Coleta das Planilhas** | Dia 1 | 60–90 min | Júnior | CSVs limpos (Screaming Frog + GSC + GA4 + Negócio) |
| **2. Montagem da Pasta** | Dia 1 | 15 min | Júnior | Pasta `E:\Clientes\Neil Patel\Clientes\<Cliente>\Arquitetura\<AAAA-MM>\raw\` conferida |
| **3. Execução do Motor** | Dia 1 | 5–15 min | Júnior | Snapshot ingerido no banco + `architecture_map` + Fila gerada |
| **4. Revisão na Web UI** | Dia 2 | 45–60 min | Júnior + Sênior | Fila revisada (`Aprovado` / `Rejeitado` / `Inconclusivo`) + SKOS |
| **5. Pacote de Entregáveis** | Dia 2 | 10 min | Júnior | Slides `.pptx`, `.docx`, GDocs `.md`, Guia `.md` e Tickets Jira |
| **6. Pós-Publicação & Medição** | 7–28 dias após deploy | 20 min | Júnior | Verificação `verify-html` aprovada + leitura de resultados |

---

## Fase 0 — Preparação do Ambiente e Definição do Escopo (20 min)

### Passo 0.1 — Testar se o sistema está funcionando na sua máquina
Abra o **PowerShell** na pasta `e:\Clientes\LinkBuilding` e rode:
```powershell
$env:PYTHONPATH = "src"
python --version
python -m pytest -q
```
- **Resultado esperado:** `Python 3.11+` e `36 passed` no final.
- **Se der erro de módulo não encontrado:** rode `pip install -e .` e repita o teste.

### Passo 0.2 — Preencher a Ficha da Auditoria (antes de abrir ferramentas)
Confirme com o gestor da conta ou cliente:
1. **Domínio principal:** ex.: `acme.com.br` (anote se o site oficial usa `www.` ou não — **use sempre o mesmo padrão** em todas as planilhas).
2. **Lista explícita de URLs de Valor (*Money Pages*):** as páginas que geram dinheiro direto (serviços principais, planos/preços, categorias campeãs de receita).
   - **Por que isso é obrigatório:** em toda auditoria, essas URLs devem ser tratadas com **peso arquitetural igual ou superior ao da própria Home** (poucos cliques da Home e alta concentração de links editoriais).
3. **Janela de datas fechada:** escolha **28 dias** ou **90 dias** (ex.: `2026-12-01` a `2026-12-31`). **GSC e GA4 precisam cobrir exatamente as mesmas datas.**
4. **Pasta da auditoria (padrão obrigatório):** toda auditoria fica isolada em:
   `E:\Clientes\Neil Patel\Clientes\<Nome do Cliente>\Arquitetura\<AAAA-MM>\` (ex.: `E:\Clientes\Neil Patel\Clientes\Acme\Arquitetura\2026-12\`).
5. **Crie a estrutura automática agora no PowerShell:**
```powershell
$env:PYTHONPATH = "src"
python -m archdecision.cli --client "Acme" --period "2026-12" init-audit --domain "acme.com.br"
```
*(Isso já cria automaticamente `raw\`, `raw\html_snapshots\`, `processed\` e os arquivos-modelo `business_metadata_template.csv` e `html_manifest_template.json` dentro de `E:\Clientes\Neil Patel\Clientes\Acme\Arquitetura\2026-12\`.)*

> **Portão da Fase 0 — Só avance para a Fase 1 se:**
> - [ ] `pytest` passou na sua máquina.
> - [ ] Você tem o domínio oficial, as datas exatas e a lista das *Money Pages*.

---

## Fase 1 — Coleta de Dados e Montagem das Planilhas (60–90 min)

### Regra de Ouro de Formatação (Evita 90% dos erros)
Antes de salvar qualquer CSV:
- Salve sempre como **CSV UTF-8 (delimitado por vírgula)** (nunca `.xlsx` direto).
- **Números decimais usam ponto** (`.`), nunca vírgula nem `%` (ex.: taxa de rejeição de 34% deve ser `0.34`, não `34%` nem `0,34`).
- **Remova parâmetros de tracking** das URLs (`?utm_source=...`, `?fbclid=...`, `?gclid=...`) e `#ancoras`.

---

### Bloco A — Exports do Screaming Frog (Obrigatórios)

> [!IMPORTANT]
> **Não ative a API gratuita do Gemini no Screaming Frog para extrair Embeddings Semânticos!**  
> A API gratuita sofre bloqueios frequentes de limite de taxa (`429 Too Many Requests`) e mistura texto de menu/rodapé nos vetores. No **ArchDecision**, os embeddings híbridos rodam **100% localmente** em Python (sem custo e sem limite) sobre o texto editorial limpo extraído dos snapshots HTML, deixando a IA do Antigravity exclusivamente para decisões estratégicas (`export-llm-pack`).

1. Abra o **Screaming Frog SEO Spider**.
2. Se o site carrega conteúdo principal via JavaScript (React/Next/Vue), vá em **Config → Spider → Rendering → JavaScript** antes de iniciar.
3. **Para habilitar a auditoria semântica local (`H1→H2→H3`, Imagens `ALT`/filename, JSON-LD e embeddings locais):** vá em **Config → Spider → Extraction** e marque **Store HTML** (e **Store Rendered HTML** se usou renderização JS).
4. Digite `https://<dominio>` e clique em **Start**. Aguarde chegar a 100%.

#### Arquivo 1: `internal_html.csv` (**OBRIGATÓRIO**)
No Screaming Frog: aba **Internal** → filtro **HTML** → botão **Export**. Salve como `internal_html.csv`.

| Coluna (Inglês / PT-BR) | Obrigatória? | O que contém | Exemplo |
| :--- | :---: | :--- | :--- |
| `Address` (ou `URL` / `Endereço`) | **Sim** | URL completa da página | `https://acme.com.br/servicos/consultoria` |
| `Status Code` (ou `Código de status`) | **Sim** | Código HTTP | `200` |
| `Indexability` (ou `Indexabilidade`) | **Sim** | `Indexable` ou `Non-Indexable` | `Indexable` |
| `Meta Robots 1` | Sim | Diretiva de robôs | `index,follow` |
| `Canonical Link Element 1` | Sim | Canonical declarada | `https://acme.com.br/servicos/consultoria` |
| `Title 1` | Sim | Title tag | `Consultoria SEO \| Acme` |
| `H1-1` | Sim | Primeiro `<h1>` da página | `Consultoria de SEO Técnico` |
| `Crawl Depth` | Sim | Cliques a partir da Home | `2` |
| `Unique Inlinks` | Sim | Total de links internos recebidos | `14` |
| `Unique Outlinks` | Opcional | Total de links internos enviados | `22` |
| `Word Count` | Opcional | Contagem de palavras | `1450` |
| `Cluster` / `Template` / `Page Role` | Opcional | Se não existir, o motor infere automaticamente | `service` |

#### Arquivo 2: `all_inlinks.csv` (**OBRIGATÓRIO**)
No Screaming Frog: menu superior **Bulk Export → Links → All Inlinks**. Salve como `all_inlinks.csv`.

| Coluna | Obrigatória? | O que contém | Exemplo |
| :--- | :---: | :--- | :--- |
| `Source` (ou `Origem`) | **Sim** | URL onde o link está | `https://acme.com.br/guia-seo` |
| `Destination` (ou `Destino`) | **Sim** | URL de destino do link | `https://acme.com.br/servicos/consultoria` |
| `Anchor` (ou `Texto âncora`) | Sim | Texto clicável | `consultoria de SEO` |
| `Link Position` (ou `Posição do link`) | **Sim** | `Content`, `Navigation`, `Header`, `Footer`, `Aside` | `Content` |
| `Status Code` | Sim | Status HTTP do destino | `200` |
| `Follow` | Opcional | `true` ou `false` | `true` |

#### Arquivo 3: `semantically_similar.csv` (**Opcional — Baseline de comparação**)
Se você ativou embeddings no Screaming Frog: aba **Content → Semantically Similar** → **Export**.
- Colunas: `Address`, `Closest Semantically Similar Address`, `Semantic Similarity Score`.

---

### Bloco B — Exports do GSC e GA4 (Sem precisar de BigQuery)

#### Qual recorte de URLs usar? (Regra 80/20)
Exporte o **Top 100 URLs por Impressões no GSC** + **Top 100 URLs por Sessões no GA4** + **todas as Money Pages** (caso alguma página de preço/serviço não esteja no Top 100 de tráfego).

#### Arquivo 4: `gsc_pages.csv` (**Recomendado**)
No Google Search Console: **Desempenho → Resultados da pesquisa → aba Páginas** (mesma janela da Fase 0) → **Exportar**. Ajuste os nomes das colunas para:

| Coluna | Formato | Exemplo |
| :--- | :--- | :--- |
| `landing_url` | URL completa | `https://acme.com.br/guia-seo` |
| `impressions` | Inteiro | `42000` |
| `clicks` | Inteiro | `2850` |
| `avg_position` | Decimal com ponto | `4.1` |
| `top_queries` | Consultas separadas por `\|` (opcional) | `auditoria seo\|como fazer auditoria seo` |

#### Arquivo 5: `ga4_landing_pages.csv` (**Recomendado**)
No GA4: **Relatórios → Engajamento → Páginas de destino** (mesma janela da Fase 0). Exporte e ajuste as colunas:

| Coluna | Formato | Exemplo |
| :--- | :--- | :--- |
| `landing_url` | URL completa ou `/caminho` | `https://acme.com.br/guia-seo` |
| `sessions` | Inteiro | `3100` |
| `engaged_sessions` | Inteiro | `2150` |
| `key_events` | Inteiro (conversões/leads) | `18` |
| `internal_link_clicks` | Inteiro (`0` se não houver evento GTM) | `190` |
| `bounce_rate` | Decimal de `0.0` a `1.0` (ex.: 34% = `0.34`) | `0.34` |

#### Arquivo 6: `navigation_transitions.csv` (**Recomendado — Fluxo de Navegação sem BigQuery**)
> Não tente exportar o PDF do *Path Exploration* do GA4. Faça este relatório de 2 minutos:
1. No GA4, abra **Explorar → Em branco (Forma Livre)**.
2. Em **Dimensões**, adicione: **`Referenciador da página`** (`Page referrer`) e **`Caminho da página e classe da tela`** (`Page path and screen class`).
3. Em **Métricas**, adicione: **`Visualizações`** (`Views`), **`Eventos principais`** (`Key events`) e **`Taxa de rejeição`** (`Bounce rate`).
4. Arraste as 2 dimensões para **Linhas** e as 3 métricas para **Valores** (se **Valores** ficar vazio, o GA4 exibe *"Não há dados disponíveis"*).
5. Em **Filtros**, adicione: `Referenciador da página` **contém** `<dominio>` (assim saem acessos externos e ficam só transições internas; o relatório também revela eventuais saltos mistos entre `http://` e `https://`).
6. Clique no ícone de **Exportar → CSV** e salve como `navigation_transitions.csv` (o ArchDecision já ignora as linhas `#` do topo e aceita `%`/vírgula decimal automaticamente).  
*(Se o cliente tiver BigQuery, rode a query pronta de `docs/GA4_AND_BIGQUERY_PLAYBOOK.md` e salve no mesmo arquivo.)*

---

### Bloco C — Negócio, Performance e HTML (Opcionais de Alto Valor)

#### Arquivo 7: `business_metadata.csv` (**Opcional — Camada Comercial & E-E-A-T**)
Crie no Excel/Sheets para as **Money Pages**, cases e principais guias:

| Coluna | O que preencher | Exemplo |
| :--- | :--- | :--- |
| `url` | URL completa | `https://acme.com.br/servicos/consultoria` |
| `offer_name` | Nome do serviço/produto | `Consultoria SEO Técnica` |
| `segment` | `b2b` ou `b2c` | `b2b` |
| `lead_value_brl` | Valor médio estimado do lead/venda (sem `R$`) | `5800` |
| `proof_inventory_count` | Quantas provas reais existem na página (cases, dados, amostra) | `4` |
| `author_name` | Nome do autor ou revisor | `José SEO Ayres` |
| `author_credential` | Cargo/credencial visível na página | `Especialista em SEO Técnico` |
| `last_reviewed_at` | Data (`AAAA-MM-DD`) | `2026-11-20` |

#### Arquivo 8: `crux_metrics.csv` (**Opcional — Core Web Vitals reais 28 dias**)
Colunas: `url`, `form_factor` (`PHONE` ou `DESKTOP`), `lcp_p75_ms`, `inp_p75_ms`, `cls_p75`.

#### Pasta 9: `html_snapshots/` + `html_manifest.json` (**Recomendado — Ativa auditoria `H1→H2→H3`, Imagens `ALT`/filename, `JSON-LD` e Embeddings Locais**)
- **Por que usar em vez dos embeddings do Screaming Frog:** evita erros `429` da API gratuita do Gemini e permite que o ArchDecision extraia apenas o texto editorial limpo (sem menu/footer).
- **Opção 1 (via Screaming Frog — mais completa):** com **Store HTML** ativado antes do crawl, vá em **Bulk Export → Web → All Page Source** e salve os arquivos `.html` dentro de `raw\html_snapshots\`. Em seguida, gere o manifesto automaticamente:
```powershell
archdecision build-html-manifest --raw "E:\Clientes\Neil Patel\Clientes\<Cliente>\Arquitetura\<AAAA-MM>\raw"
```
- **Opção 2 (via ArchDecision — se você esqueceu de marcar Store HTML):** baixe automaticamente as URLs prioritárias (Home, top GSC, top GA4 e *Money Pages*, com proteção anti-SSRF) direto pelo CLI:
```powershell
archdecision fetch-htmls --raw "E:\Clientes\Neil Patel\Clientes\<Cliente>\Arquitetura\<AAAA-MM>\raw" --max-urls 150
```
- O comando gera `html_manifest.json` automaticamente no formato abaixo (se criar manualmente, atenção para não deixar vírgula sobrando após o último item):
```json
{
  "https://acme.com.br/": "html_snapshots/home.html",
  "https://acme.com.br/servicos/consultoria": "html_snapshots/consultoria.html"
}
```

---

## Fase 2 — Organização Exata das Pastas (15 min)

Coloque todos os arquivos coletados na Fase 1 dentro da pasta `raw\` do cliente/mês criada na Fase 0:

```text
E:\Clientes\Neil Patel\Clientes\Acme\Arquitetura\2026-12\
├── ledger.sqlite                (Gerado automaticamente na Fase 3)
├── processed\                   (Gerado automaticamente na Fase 3 — inclui artifacts\ e deliverables\)
└── raw\
    ├── internal_html.csv            (Obrigatório)
    ├── all_inlinks.csv              (Obrigatório)
    ├── semantically_similar.csv     (Opcional)
    ├── gsc_pages.csv                (Recomendado)
    ├── ga4_landing_pages.csv        (Recomendado)
    ├── navigation_transitions.csv   (Recomendado)
    ├── business_metadata.csv        (Opcional)
    ├── crux_metrics.csv             (Opcional)
    ├── html_manifest.json           (Opcional)
    └── html_snapshots\              (Opcional)
```

> **Portão da Fase 2 — Só avance para a Fase 3 se:**
> - [ ] Os nomes dos arquivos estão idênticos (tudo em minúsculas e `.csv`).
> - [ ] `internal_html.csv` e `all_inlinks.csv` estão presentes e em UTF-8.
> - [ ] `bounce_rate` no `ga4_landing_pages.csv` está em decimal (`0.34`, não `34%`).

---

## Fase 3 — Execução do Motor no Terminal (5–15 min)

### Passo 3.1 — Rodar ingestão e gerar Mapa + Fila + Entregáveis
No PowerShell, dentro de `e:\Clientes\LinkBuilding`, cole e ajuste `--client`, `--period`, `--domain` e `--money-pages`:

```powershell
$env:PYTHONPATH = "src"
python -m archdecision.cli --client "Acme" --period "2026-12" ingest-sf `
  --domain acme.com.br `
  --period-start 2026-11-15 `
  --period-end 2026-12-15 `
  --money-pages "https://acme.com.br/servico-principal,https://acme.com.br/planos-precos"
```
- **Resultado esperado:** JSON no terminal mostrando `"workspace_dir": "E:\\Clientes\\Neil Patel\\Clientes\\Acme\\Arquitetura\\2026-12"`, quantidade de `pages`, `sections`, `interventions` e os caminhos dos artefatos já gerados.

### Passo 3.2 — Abrir a Web UI de revisão (apontando para a pasta do cliente)
```powershell
python -m archdecision.cli --client "Acme" --period "2026-12" serve --host 127.0.0.1 --port 8088
```
- **Importante:** este terminal ficará ocupado servindo a interface web. **Não feche essa janela** enquanto estiver revisando no navegador (`http://127.0.0.1:8088`). Quando terminar a Fase 4, volte aqui e aperte `Ctrl+C` (ou abra um segundo PowerShell para a Fase 5).

---

## Fase 4 — Revisão Humana na Web UI (45–60 min)

Acesse `http://127.0.0.1:8088` e siga esta ordem:

1. **Aba `Fila de intervenções`:**
   - Leia cada cartão começando pelos filtros `P1` e `Escopo: template` / `estrutural`.
   - Confira: **Trecho**, **Destino**, **Relação** (`explica`, `compara`, `comprova`, `resolve_objecao`, `leva_a_oferta`, `leva_ao_suporte`) e **Alternativa descartada**.
   - Ajuste a **Âncora sugerida** se precisar deixá-la mais natural para leitura.
   - Use o mouse ou o teclado (`J`/`K` para navegar, `A` aprovar, `R` rejeitar):
     - **Aprovar intervenção:** quando faz sentido para o leitor e para o negócio.
     - **Rejeitar com motivo:** selecione o motivo exato (ex.: *Vizinho temático sem utilidade*, *Pitch comercial precoce*, *Trecho autossuficiente*). Isso ensina onde o motor errou.
     - **Marcar inconclusivo:** quando faltar prova ou validação do cliente antes de decidir.
2. **Aba `Mapa & Taxonomia SKOS`:**
   - Veja na tabela **Pergunta 1** quais páginas estratégicas estão com `0` links editoriais (dependem só do menu/footer).
   - Aprove ou rejeite as sugestões de conceitos SKOS.
3. **Aba `Rotulagem pt-BR`:**
   - Cadastre de **10 a 20 pares reais** deste cliente (incluindo exemplos onde o ideal é `__NONE__` = nenhum link) para calibrar benchmarks futuros.

> **Portão da Fase 4 — Só avance para a Fase 5 se:**
> - [ ] Pelo menos os itens `P1` e `P2` da fila foram revisados (`Aprovado`, `Rejeitado` ou `Inconclusivo`).
> - [ ] As âncoras aprovadas estão naturais em português.

---

## Fase 5 — Geração e Entrega do Pacote Final (10 min)

### Passo 5.1 — Gerar/Atualizar os 5 entregáveis finais (após revisão na UI)
Em um PowerShell livre (após parar o `serve` com `Ctrl+C` ou em outra aba do terminal):

```powershell
$env:PYTHONPATH = "src"
python -m archdecision.cli --client "Acme" --period "2026-12" export-deliverables --snapshot 2026-12
```

Abra a pasta `E:\Clientes\Neil Patel\Clientes\Acme\Arquitetura\2026-12\processed\2026-12\deliverables\`. Você terá:

1. **`executive_presentation.pptx`** — **Apresentação de Slides (12 slides)** pronta para a reunião com o cliente.
2. **`executive_report.docx`** — **Relatório Word formatado** com a mesma identidade visual dos slides.
3. **`google_docs_report.md`** — **Para importar no Google Docs:**
   - No Google Docs: **Arquivo → Abrir → Upload** (selecione o `.md`) **ou** abra o `.md` no editor, copie tudo e use **Editar → Colar de Markdown**.
4. **`implementation_guide.md`** — **Guia Prático de Implementação** para entregar ao time de Dev e Conteúdo junto com os tickets.
5. **`jira_tickets.csv`** (e `.json`/`.md`) — **Para importar em massa no Jira:**
   - No Jira: **Configurações do Projeto (ou Sistema) → Importação Externa de Sistema → CSV**.
   - Escolha `jira_tickets.csv`, encoding **UTF-8**, e mapeie as 7 colunas (`Issue Key`, `Summary`, `Issue Type`, `Priority`, `Component`, `Labels`, `Description`).

---

## Fase 6 — Pós-Publicação, Verificação e Medição (7 a 28 dias após deploy)

Depois que a equipe do cliente publicar as mudanças no site:

1. **Marque os itens aplicados como `Publicado`** na Web UI.
2. **Confirme no HTML ao vivo** que o link está no parágrafo certo e com a âncora correta:
   ```powershell
   $env:PYTHONPATH = "src"
   python -m archdecision.cli --client "Acme" --period "2026-12" verify-html --intervention-id <ID_DA_INTERVENCAO> --live
   ```
   - Resultado esperado: `"passed": true`, `"link_found_in_section": true`, `"anchor_matched": true`.
3. **Meça na janela correta:**
   - **7 dias após publicar:** confira se subiram os cliques na transição (`navigation_transitions.csv` / GTM).
   - **28 dias após publicar:** rode um novo crawl + novo export GSC/GA4 (`cliente_acme_v2`) e compare impressões, cliques e `key_events` nas páginas de origem e destino.

---

## Troubleshooting Rápido (O que fazer se algo falhar)

| Problema / Mensagem | O que aconteceu | Solução imediata |
| :--- | :--- | :--- |
| `Arquivo obrigatório não encontrado: internal_html.csv` | O arquivo foi exportado com outro nome (ex.: `internal_all.csv`) | Renomeie exatamente para `internal_html.csv`. |
| `Coluna de URL ausente em internal_html.csv` | Excel salvou com separador/encoding errado | Exporte direto do Screaming Frog ou salve como **CSV UTF-8**. |
| `JSONDecodeError` ao ler `html_manifest.json` | Vírgula sobrando após a última linha ou barra `\` invertida | Use `/` no caminho (`html_snapshots/home.html`) e remova a última vírgula. |
| `Error: Address already in use` no `serve` | Porta `8088` já ocupada por outro processo | Rode com `--port 8090` e acesse `http://127.0.0.1:8090`. |
| `verify-html --live` bloqueou a URL | Você passou `localhost` ou IP interno | Por proteção anti-SSRF, `--live` só aceita URL pública; para arquivo local use `--html-file`. |
| `html_semantics_and_schema` mostra `available: false` | Não há `html_manifest.json` em `raw/` | Normal quando não há HTMLs salvos; se precisar dessa auditoria, adicione a Pasta 9 da Fase 1. |
