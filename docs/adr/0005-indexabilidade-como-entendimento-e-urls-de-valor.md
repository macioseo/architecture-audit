# ADR-0005: Consenso de Indexabilidade (= Entendimento pela Máquina) e Prioridade de URLs de Valor (Money Pages)

- **Status:** Aceito
- **Data:** 2026-12-15
- **Decisores:** José SEO Ayres (também registrado como diretriz global em `ai-memory: profile/standards/seo-indexability-consensus.md`)

## Contexto e Problema

Reduzir "indexabilidade" apenas a `HTTP 200` + ausência de `noindex` cria uma falsa sensação de segurança: um site pode estar tecnicamente apto a ser indexado e ainda assim ser mal compreendido por buscadores e LLMs, ou enterrar suas páginas de receita com menos sinal de linkagem interna do que artigos secundários.

## Decisão

Adotar em todas as auditorias do ArchDecision a definição operacional **Indexabilidade = Entendimento pela Máquina** (somada à elegibilidade técnica):

1. **Árvore Semântica Intra-Página (`H1 → H2 → H3`):** o `H1` define o tema geral; cada `H2` detalha o `H1`; cada `H3` especifica o seu respectivo `H2`. Headings genéricos/decorativos ou desconectados são sinalizados.
2. **Contexto Semântico de Imagens (`ALT text` + Nome do Arquivo):** toda imagem editorial deve trazer `alt` descritivo e `filename` legível alinhados ao contexto da página/seção (detectando `IMG_XXXX`, hashes opacos, `whatsapp-image`, `alt` ausente ou genérico).
3. **Sinalização de Relevância no Grafo de Links:** distância em cliques da Home (`click_depth`) e concentração de links internos (`editorial_inlinks` + `total_inlinks`) definem quais páginas merecem maior atenção da máquina.
4. **Declaração Obrigatória de URLs de Valor (`money_pages`) na Entrada da Auditoria:** toda auditoria aceita a lista explícita de páginas de dinheiro/valor do proprietário do website e audita se elas recebem **tanto ou mais peso arquitetural quanto a própria Home** (baixa profundidade, maior concentração de links editoriais de apoio do que páginas secundárias e zero bloqueios técnicos).

## Consequências

- **Positivas:** o `architecture_map.md/.json` passa a medir objetivamente clareza semântica intra-página, contexto de imagens e prestígio arquitetural das URLs de receita em relação à Home.
- **Negativas / Limites:** a checagem automatizada de `ALT` e coerência `H1 → H2 → H3` detecta falhas óbvias (nomes opacos, alts vazios/genéricos, headings vagos), mas revisão editorial humana continua necessária para julgar precisão fina de descrições visuais.
