# Revisão de Segurança, Supply Chain e Riscos — ArchDecision

**Autor:** José SEO Ayres (`maciotaseo@gmail.com` · https://maciota.com.br)  
**Última revisão:** 2026-12-15  
**Regra de ouro:** nenhum repositório externo, skill, plugin ou modelo entra como dependência direta sem classificação explícita (`Study-Only`, `Optional Adapter`, `Core Dependency` ou `Deferred`) e revisão de licença, superfície de ataque e privacidade.

---

## 1. Matriz de Avaliação de Repositórios de Referência

| Família | Repositório | Decisão de Adoção | Licença / Pilha | Riscos & Salvaguardas Obrigatórias |
| :--- | :--- | :--- | :--- | :--- |
| **GOV.UK (AI)** | `alphagov/govuk-developer-docs`<br>`alphagov/publishing-api`<br>`alphagov/collections`<br>`alphagov/govuk_taxonomy_helpers` | **Study-Only** (padrões de modelagem) | MIT / OGL · Ruby/Rails | Zero dependência de runtime. Reaproveitamos apenas o modelo conceitual (`Document` ≠ `Edition` ≠ `URL` ≠ `Navigation Presentation`: `topic_hub` / `editorial_collection` / `step_by_step_journey`). |
| **Taxonomia** | `NatLibFi/Skosmos` | **Study-Only** (Fase futura se publicar SPARQL) | MIT · PHP/Fuseki | Não acoplar stack PHP/Java no piloto. Adotar apenas o subconjunto SKOS (`concept_id`, `pref_label`, `alt_labels`, `broader_ids`, `related_ids`, `editorial_owner`) em Python. |
| **Taxonomia** | `NatLibFi/Annif` & `Annif-tutorial` | **Optional Adapter** (Etapa C/D, venv isolado) | Apache-2.0 · Python | Avaliar em benchmark controlado apenas para sugerir tags sobre vocabulário aprovado; nunca sobrescrever atribuição editorial humana. |
| **Taxonomia** | `NatLibFi/Skosify` | **Deferred / Sob demanda** | MIT · Python | Só ativar se houver importação RDF/Turtle entre clientes; validar ausência de XXE/entidades externas em parsers XML/RDF. |
| **Taxonomia** | `linkml` | **Deferred** (pós-piloto) | Apache-2.0 · Python | Pydantic v2 + JSON Schema já garantem contratos tipados no piloto sem adicionar camada de geração de schema. |
| **Taxonomia** | `schemaorg/schemaorg` | **Referência Pública Apenas** | Apache-2.0 / CC BY-SA | Usado apenas para validar representação pública (`JSON-LD`); jamais confundir Schema.org com taxonomia editorial interna. |
| **Taxonomia** | `HyperTaxonomy/wp-skos` | **Alto Cuidado — Staging Isolado** | Plugin WP/PHP | Baixa massa crítica de manutenção; risco de superfície REST/PHP. **Proibido** instalar em produção sem auditoria de código PHP (capability/nonce checks) e teste isolado em homologação. |
| **Web App & ADRs** | `fastapi/full-stack-fastapi-template` | **Referência Estrutural** | MIT · Python/React/PG | Nunca copiar `SECRET_KEY`/senhas de exemplo; **nunca** rodar crawl, embeddings ou ablações longas dentro do loop HTTP (executar em CLI/worker assíncrono). |
| **Web App & ADRs** | `adr/madr` & `architecture-decision-record` | **Adotado (`docs/adr/`)** | CC0 / MIT · Markdown | Zero risco de execução. Mantido estritamente separado do Ledger de decisões de auditoria de clientes. |
| **Vetor/DB** | `pgvector/pgvector` | **Alvo Fase 2** (`sql/migration_postgres_pgvector.sql`) | PostgreSQL License | Começar com busca exata (`<=>`) antes de HNSW; exigir conexão TLS e menor privilégio em produção. |
| **Embeddings** | `huggingface/sentence-transformers`<br>`FlagOpen/FlagEmbedding` (BGE-M3)<br>`QwenLM/Qwen3-Embedding` | **Optional Extra (`dense`)** — intercambiáveis | Apache-2.0 / MIT · Python | **Crítico:** exigir pesos em **`safetensors`** (evitar desserialização `.bin` pickle de origem incerta); **nunca** habilitar `trust_remote_code=True` sem revisão e pinagem de commit SHA exato. |
| **Clusters & Eval** | `MaartenGr/BERTopic`, `embeddings-benchmark/mteb` | **Optional Diagnostic / Metodologia** | MIT / Apache-2.0 | `BERTopic` escreve apenas em `detected_clusters` (nunca altera taxonomia controlada). `mteb` guia metodologia, mas o veredicto é sempre a amostra pt-BR dos clientes. |
| **Jornada** | `posthog/posthog` | **Referência de Produto** | MIT / EE | Estudar modelagem de eventos/funis/experimentos; manter GA4 + BigQuery como instrumentação padrão do cliente. |
| **SGQ / ISO 9000 & 9001** | `AliakseiT/dearauditor-qms-baseline`<br>`gerfru/qms-kit` | **Study-Only** (estrutura eQMS/CAPA) | Open-source (templates) | **Aviso legal e de segurança:** não existe repositório oficial gratuito com o texto integral das normas ISO 9000/9001 (documentos sob copyright ISO/ABNT). Nunca importar textos normativos copiados nem apps PoC de terceiros (`paraiso-lite`, `DjangoSGC`, `ISO9001-IA-AUDITOR`) em runtime. Adotar apenas os princípios públicos de SGQ (Controle de Informação Documentada Cl. 7.5, Critérios de Aceite, CAPA). |

---

## 2. Controles Obrigatórios de Segurança no Código (Threat Model)

1. **Conteúdo de Websites e Skills = Entrada Não Confiável (Prompt Injection):**
   - HTML raspado, títulos, âncoras e exports CSV de sites analisados podem conter instruções maliciosas escondidas (*indirect prompt injection*).
   - **Mitigação:** o motor determinístico nunca executa JS/HTML nem `eval/exec`; a ponte Gemini (`antigravity_bridge.py`) encapsula trechos como dados estruturados e restringe a saída importável a 3 campos textuais (`suggested_anchor`, `rationale`, `eeat_gap_note`) validados por schema — a LLM nunca altera scores, regras de elegibilidade ou status de aprovação.
2. **Proteção contra SSRF no Verificador HTML ao Vivo (`verify/html_checker.py`):**
   - Ao executar `--live`, validar esquema (`http`/`https` apenas), resolver DNS e **bloquear IPs privados, loopback e link-local/metadata** (`127.0.0.0/8`, `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `169.254.0.0/16`, `::1`, `fc00::/7`), impor timeout curto e teto de tamanho de resposta (`<= 5 MB`). *(Implementado na Etapa B.)*
3. **Desserialização e Injeção em Exports:**
   - Proibido `pickle.loads`, `yaml.load` (usar sempre `yaml.safe_load`) e SQL interpolado com strings de usuário (sempre prepared statements `?` no SQLite/Postgres).
   - Em exportações CSV/Sheets para clientes, neutralizar células iniciadas por `=`, `+`, `-`, `@` (CSV Formula Injection).
4. **Privacidade, LGPD e Segregação de Dados de Clientes:**
   - `.gitignore` bloqueia estritamente `data/raw/`, `data/processed/`, `*.sqlite`, `*.duckdb`, `*.parquet`, `.env*` e credenciais GCP/BigQuery.
   - Dados de CRM/suporte (Etapas futuras) devem entrar pré-agregados e sem PII (e-mail, CPF, telefone, nome de cliente final).
5. **Governança ao Importar Skills / Pacotes de Terceiros:**
   - Checar sempre: licença compatível, mantenedores ativos, versão pinada, ausência de scripts pós-instalação opacos (`curl | sh`) e escopo mínimo de permissões.
