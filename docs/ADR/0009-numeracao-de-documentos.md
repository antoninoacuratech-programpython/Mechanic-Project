# ADR-0009 — Numeração de documentos

- **Estado**: Aceite (2026-11-18) · **Data**: 2026-11-18 · **Fase**: 0

## Contexto
OS e orçamentos precisam de números únicos e legíveis, sem falhas sob concorrência.

## Alternativas
- **A. Sequências PostgreSQL por oficina/ano**: rápidas, mas exigem criação dinâmica de sequências e deixam saltos em rollback.
- **B. Tabela `DocumentSequence` com `SELECT … FOR UPDATE`**: sem saltos e portável; ligeira contenção por oficina.

## Decisão
**B**. Formato `<CÓDIGO_OFICINA>-<ANO>-<NNNNNN>` (ex.: `LDA-2026-000123`). A unicidade é também garantida pela constraint `UNIQUE(tenant, number)`.
