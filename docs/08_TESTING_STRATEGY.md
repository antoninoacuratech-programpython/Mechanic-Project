# 08 — Estratégia de Testes

## 1. Objectivos
- Provar correcção das regras de negócio, **isolamento entre tenants** e **permissões**.
- Detectar regressões antes de cada integração.
- Nunca declarar sucesso sem execução real dos testes (resultados reportados literalmente).

## 2. Pirâmide

| Nível | Ferramenta | Alvo | Volume |
|---|---|---|---|
| Unitário backend | pytest + pytest-django + factory-boy | services, selectors, permissões, utilitários, modelos | Alto |
| API / integração backend | DRF `APIClient` | Endpoints: sucesso, validação, 401/403/404, isolamento, N+1 | Alto |
| Concorrência | pytest com threads + `TransactionTestCase` | Stock, numeração, pagamentos | Pontual |
| Contrato | drf-spectacular `--validate` + tipos TS gerados | Schema sem erros/avisos; frontend compila contra tipos | CI |
| Unitário frontend | Jest + Testing Library | Componentes, hooks, formatadores, schemas Zod | Médio |
| E2E | (Fase 7 — ferramenta a decidir por ADR, ex.: Playwright para Web, Maestro para mobile) | Fluxos críticos UC-02, 04, 07, 08, 11, 13 | Baixo |
| Desempenho | (Fase 7 — ex.: Locust, sob aprovação) | RNF-06/07 | Pontual |
| Segurança | pip-audit, npm audit, checklist OWASP ASVS nível 1 | Dependências e configuração | CI + Fase 7 |

## 3. Testes obrigatórios por endpoint
1. Caso de sucesso.
2. Validação (pelo menos um campo inválido).
3. Não autenticado → 401.
4. Perfil sem permissão → 403.
5. **Isolamento**: objecto de outro tenant → 404 em leitura/escrita/eliminação; FK de outro tenant → 400.
6. Âmbito de oficina (quando aplicável).
7. Número de queries constante nas listagens (`django_assert_max_num_queries`).

## 4. Suite transversal de isolamento
`backend/tests/test_tenant_isolation.py` percorre o router e, para cada `TenantScopedViewSet`, usa uma factory registada para criar o objecto em dois tenants e verificar as regras do §3.5. Um ViewSet sem factory registada **faz falhar o teste** — impede que um novo endpoint escape à verificação.

## 5. Dados de teste
- Factories por app (`tests/factories.py`); nunca dados fixos partilhados entre testes.
- Seeds de demonstração (comando `seed_demo`) apenas em dev, claramente marcados, nunca usados como substituto da API.
- Base de dados de teste PostgreSQL (não SQLite) para respeitar constraints, `select_for_update` e `pg_trgm`.
- Servidor dos testes: `TEST_DATABASE_URL` (PostgreSQL local, ADR-0017) quando definido; caso contrário o de `DATABASE_URL`. Verificação prévia: `backend/scripts/check_test_db.py`.

## 6. Cobertura
- Backend: ≥ 85 % em `services.py`, `selectors.py`, `permissions.py`; ≥ 75 % global.
- Frontend: ≥ 70 % em `src/services`, `src/utils`, schemas e hooks.

## 7. Integração contínua (proposta — plataforma a decidir)
Pipeline: lint (ruff, eslint) → tipos (mypy, tsc) → testes backend com Postgres/Redis em serviço → schema OpenAPI validado → testes frontend → auditoria de dependências → build de imagens Docker.

## 8. Registo de resultados
Cada relatório de tarefa inclui os comandos executados e o resultado literal (nº de testes, falhas, cobertura). Testes não executados são declarados como tal, com o motivo.
