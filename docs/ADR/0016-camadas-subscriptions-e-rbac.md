# ADR-0016 — Ordem das camadas: subscriptions, RBAC e endpoints da empresa

- **Estado**: Aceite (2026-11-18) · **Data**: 2026-11-18 · **Fase**: 2 (Tarefa 2.4)

## Contexto
Os limites do plano têm de ser verificados onde os recursos são criados: utilizadores em `accounts` e oficinas em `workshops`. A consulta e alteração da assinatura precisa de RBAC (`accounts`) e de dados de `subscriptions`. Sem uma ordem explícita, surgiam dependências circulares (`accounts ↔ subscriptions`).

## Alternativas
- **A. `subscriptions` acima de `accounts`** (importa Membership para contar utilizadores) — `accounts` não poderia verificar limites ao criar vínculos: ciclo.
- **B. `subscriptions` abaixo de `accounts`, com inversão de dependência para as contagens** — cada app regista no arranque a função que conta os seus recursos (`subscriptions.usage.register_usage_provider`).
- **C. Criar uma app "platform" acima de todas** — app nova fora da lista da especificação (§7); exigiria aprovação e duplicaria responsabilidades de `subscriptions`.

## Decisão
**B.** Ordem das camadas de plataforma: `core ← tenants ← subscriptions ← accounts ← workshops`.
- `subscriptions` depende apenas de `core` e `tenants`. Conhece os limites e os estados comerciais, mas não sabe contar utilizadores nem oficinas: recebe os contadores registados por `accounts` (USERS) e `workshops` (WORKSHOPS) no `AppConfig.ready()`.
- A consola da plataforma (`/api/v1/platform/`) fica em `subscriptions` e usa `core.permissions.IsPlatformAdmin`, que não depende de `accounts`.
- Os endpoints da própria empresa (`/api/v1/tenant/` e `/api/v1/tenant/subscription/`) ficam em `workshops` ("oficinas, filiais e configurações", especificação §7), a primeira app acima de `accounts` e de `subscriptions`.
- `TenantScopedViewSet` e `RolePermission` vivem em `accounts` (decisão da Tarefa 2.3).

## Consequências
- Sem dependências circulares. Recursos futuros com limite (OS por mês, armazenamento) registam o seu contador da mesma forma.
- Recurso sem contador registado conta como zero: um limite novo só tem efeito depois de a app correspondente registar o contador (teste obrigatório quando for implementado).
- A factory de testes `TenantFactory` cria empresas pelo fluxo real de adesão (importa `subscriptions`) — excepção aceite apenas em código de teste.
