# ADR-0005 — Utilizadores, Membership e RBAC

- **Estado**: Aceite (2026-11-18) · **Data**: 2026-11-18 · **Fase**: 0

## Contexto
A especificação diz que "cada utilizador estará associado a uma empresa", mas um cliente pode ser servido por oficinas de empresas diferentes e usar o portal de cada uma.

## Alternativas
- **A. `User.tenant` (FK única)**: simples; um cliente de duas empresas precisaria de duas contas e dois e-mails.
- **B. `Membership(user, tenant, role)`**: um único login para várias empresas; mais uma tabela e um passo de selecção de empresa.

## Decisão
**B**, com as regras da v1:
- no máximo **uma** membership de staff activa por utilizador (cumpre a especificação para a equipa);
- várias memberships `CUSTOMER` permitidas (uma por empresa);
- Super Admin = `User.is_platform_admin`, sem membership;
- âmbito de oficina por `Membership.all_workshops` ou pela relação M2M `workshops`.

RBAC: perfis fixos (enumeração) e permissões como códigos (`app.accao`) mapeados num registo único no backend. As permissões por modelo do Django não são usadas para regras de tenant. Perfis personalizáveis por empresa ficam fora da v1.

## Consequências
O login inclui o passo `select-tenant` quando há várias memberships.
