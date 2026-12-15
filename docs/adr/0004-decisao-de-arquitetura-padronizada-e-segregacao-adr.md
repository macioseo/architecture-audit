# ADR-0004: Registro Padronizado de Decisão de Arquitetura (Cliente) Segregado dos ADRs de Software

- **Status:** Aceito (implementação agendada na Etapa B)
- **Data:** 2026-12-15
- **Referências:** `adr/madr`, `architecture-decision-record`

## Contexto e Problema

O projeto possui dois tipos distintos de decisão que não podem ser misturados:
1. Decisões de engenharia do software ArchDecision (stack, bancos, modelos, fronteiras).
2. Decisões de arquitetura editorial/SEO recomendadas para websites de clientes (que exigem evidência nas 4 camadas, alternativa descartada, aprovação humana, verificação pós-publicação e medição de negócio).

Além disso, inverter a ordem — usando auditorias reais para alimentar e calibrar o motor — exige que todas as decisões de clientes sigam um contrato padronizado comparável entre sites diferentes sem forçar a mesma taxonomia ou o mesmo funil.

## Decisão

1. **ADRs de software** residem em `docs/adr/` no formato MADR e são versionados no Git.
2. **Decisões de arquitetura de clientes** residem no Ledger operacional (`data/ledger.sqlite` → Postgres) com os **7 campos canônicos**:
   - `analyzed_unit` (`site | section | template | cluster | page | passage`)
   - `observed_problem`
   - `evidence` (4 camadas separadas: semântica, estrutural, comportamental, comercial/editorial)
   - `proposed_decision` (`manter | investigar | interligar | diferenciar | consolidar | criar_hub | mudar_navegacao`)
   - `discarded_alternative` (outra opção plausível e por que foi descartada)
   - `implementation` (origem, destino, região da página, mudança exata, `change_scope`: `pontual | template | estrutural`, responsável)
   - `validation` (verificação no HTML renderizado + métrica de navegação e negócio)
3. Cada auditoria gera obrigatoriamente **2 artefatos entregáveis**: o **Mapa da Arquitetura Atual** e a **Fila Padronizada de Intervenções**.

## Consequências

- **Positivas:** cada auditoria já entrega plano acionável ao cliente enquanto acumula histórico estruturado (aceitos, rejeitados e inconclusivos) para calibrar o motor.
- **Negativas:** exige disciplina de preenchimento da alternativa descartada e do escopo de mudança (`pontual` vs `template` vs `estrutural`), compensada por templates determinísticos no motor.
