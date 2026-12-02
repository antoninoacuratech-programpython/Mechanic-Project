# ADR-0003 — Estratégia de multi-tenancy

- **Estado**: Aceite (2026-11-18) · **Data**: 2026-11-18 · **Fase**: 0

## Contexto
A especificação exige uma base de dados PostgreSQL partilhada, com isolamento lógico e validação do tenant em todas as operações.

## Alternativas
| | Descrição | Vantagens | Desvantagens |
|---|---|---|---|
| A | Coluna `tenant_id` + filtragem na aplicação (camada base obrigatória) | Simples, compatível com todo o ecossistema Django, migrations únicas | Depende de disciplina; um filtro esquecido expõe dados |
| B | Um esquema PostgreSQL por tenant (django-tenants) | Isolamento forte | Migrations repetidas N vezes, relatórios de plataforma difíceis, contraria a especificação |
| C | A + Row Level Security do PostgreSQL (`SET app.tenant_id` por pedido) | Segunda barreira na própria BD | Complexidade com pooling, Celery e admin; mais testes |

## Decisão
**A** agora, com os controlos T1–T10 de `06_SECURITY.md` e a suite automática de isolamento. Todas as tabelas (incluindo as tabelas-filho) recebem `tenant_id`, para permitir **C** no futuro sem migração de dados. Reavaliar C antes da Fase 7.

O tenant activo é determinado pela `Membership` indicada no token e validada na BD em cada pedido; nunca por cabeçalho, parâmetro ou corpo enviado pelo cliente.

## Consequências
Classe base `TenantScopedViewSet` e selectors com `tenant` obrigatório. As revisões de código verificam este ponto em cada alteração.
