# ADR-0006 — Localização de tarefas e produtividade dos mecânicos

- **Estado**: Aceite (2026-11-18) · **Data**: 2026-11-18 · **Fase**: 0

## Contexto
A especificação atribui "tarefas e produtividade" ao app `mechanics`. As tarefas pertencem à execução da OS; colocá-las em `mechanics` cria uma dependência circular `mechanics ↔ service_orders`.

## Decisão
- `ServiceOrderTask` fica em `service_orders`.
- A produtividade é calculada em `reports`.
- `mechanics` mantém perfil, especialidades, horários e ausências.
- A API mantém as rotas `/mechanics/{id}/tasks/` e `/mechanics/{id}/productivity/`, que delegam nos selectors correctos.

## Consequências
Grafo de dependências acíclico. Desvio documentado da secção 7 da especificação.
