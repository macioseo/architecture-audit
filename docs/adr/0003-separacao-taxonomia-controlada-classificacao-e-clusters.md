# ADR-0003: Separação entre Taxonomia Controlada (SKOS), Classificação Sugerida e Clusters Detectados

- **Status:** Aceito (implementação agendada na Etapa B)
- **Data:** 2026-12-15
- **Referências:** W3C SKOS, `NatLibFi/Skosmos`, `NatLibFi/Annif`, `MaartenGr/BERTopic`

## Contexto e Problema

Ferramentas de SEO frequentemente tratam clusters de embeddings (ex.: BERTopic/HDBSCAN) como se fossem a taxonomia oficial do site, ou confundem JSON-LD público (`Schema.org`) com o vocabulário editorial interno. Quando o algoritmo agrupa termos como "canonical", "facetas" e "crawl budget", isso pode indicar uma oportunidade de hub, mas não significa que os três conceitos compartilhem o mesmo pai taxonômico.

## Alternativas Consideradas

1. **Usar clusters automáticos de embeddings como taxonomia do site.**
2. **Separar em 3 estruturas independentes:** (a) Vocabulário Controlado SKOS (`TaxonomyConcept`), (b) Atribuição de Conceitos (`ConceptAssignment` com origem `editorial_approved` vs `model_suggested`), e (c) Clusters Detectados (`DetectedCluster` não supervisionado).

## Decisão

Adotar a **Alternativa 2**.

- **Vocabulário controlado (`TaxonomyConcept`)**: armazena `concept_id`, `pref_label`, `alt_labels[]`, `broader_ids[]`, `related_ids[]`, `editorial_owner` e `status`. Todo conceito publicado exige responsável editorial.
- **Classificação (`ConceptAssignment`)**: registra sugestões automáticas (embeddings, regras ou `Annif` em etapa futura) sem jamais sobrescrever atribuições editoriais aprovadas.
- **Clusters detectados (`DetectedCluster`)**: diagnóstico exploratório mantido em tabela separada para expor desacordos entre o que o site publica, conecta e o que o usuário busca.

## Consequências

- **Positivas:** preserva autoridade editorial; permite medir objetivamente desacordo entre taxonomia humana, classificação automática e clusters vetoriais.
- **Negativas:** requer manutenção de um vocabulário mínimo por cliente (começando pequeno, ex.: 10–30 conceitos centrais na primeira auditoria).
