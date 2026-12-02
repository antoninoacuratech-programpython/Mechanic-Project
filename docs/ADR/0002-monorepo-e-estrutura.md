# ADR-0002 — Monorepositório e estrutura de pastas

- **Estado**: Aceite (2026-11-18) · **Data**: 2026-11-18 · **Fase**: 0

## Contexto
Backend Django, frontend Expo, documentação e infraestrutura evoluem em conjunto.

## Alternativas
- **A. Monorepo** (`backend/`, `frontend/`, `docs/`, `infrastructure/`): alterações coordenadas num só commit e uma única fonte de documentação.
- **B. Repositórios separados**: ciclos independentes, mas a sincronização de contratos e documentação é mais difícil.

## Decisão
A — estrutura definida na secção 6 da especificação. As aplicações Django são criadas apenas quando a respectiva fase começa. Recomenda-se renomear a pasta raiz para `MECANICAPRO` (sem espaços) e iniciar git no arranque da Fase 1.

## Consequências
A CI deve executar pipelines por pasta alterada para não ficar lenta.
