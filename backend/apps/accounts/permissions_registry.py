"""Registo único de permissões (RBAC) — fonte de verdade da autorização.

Cada permissão é um código `<domínio>.<acção>` associado aos perfis que a
detêm, conforme a matriz de 02_FUNCTIONAL_ARCHITECTURE.md §3. Os endpoints
declaram o código exigido por acção; nunca verificam perfis directamente.

Novas permissões entram aqui com a fase que as usa.
"""

from .models import STAFF_ROLES, Role

_COMPANY_ADMINS = frozenset({Role.OWNER, Role.ADMIN})
# Gestão da empresa/oficinas (inclui Gerente).
_MANAGEMENT = _COMPANY_ADMINS | {Role.MANAGER}
# Atendimento: quem regista clientes e veículos ao balcão.
_FRONT_DESK = _MANAGEMENT | {Role.RECEPTIONIST}

PERMISSIONS: dict[str, frozenset[str]] = {
    # Empresa (dados da própria empresa)
    "tenant.view": STAFF_ROLES,
    "tenant.change": _COMPANY_ADMINS,
    # Assinatura própria (consulta; alterações são feitas pela plataforma)
    "subscription.view": _COMPANY_ADMINS,
    # Equipa e convites. Nota: a matriz (02 §3) prevê leitura por Gerente/Chefe limitada às
    # suas oficinas; fica para quando existir a ligação mecânico-oficina (Fase 3).
    "users.view": _COMPANY_ADMINS,
    "users.manage": _COMPANY_ADMINS,
    # Oficinas / filiais
    "workshops.view": STAFF_ROLES,
    "workshops.manage": _COMPANY_ADMINS,
    # Clientes (Fase 3)
    "customers.view": STAFF_ROLES,
    "customers.manage": _FRONT_DESK,
    "customers.deactivate": _MANAGEMENT,
    # Veículos (Fase 3)
    "vehicles.view": STAFF_ROLES,
    "vehicles.manage": _FRONT_DESK | {Role.WORKSHOP_CHIEF},
    "vehicles.transfer": _FRONT_DESK,
    "vehicles.mileage": STAFF_ROLES,
    "vehicles.deactivate": _MANAGEMENT,
    # Mecânicos (Fase 3). Dados limitados às oficinas acessíveis da membership.
    "mechanics.view": STAFF_ROLES,
    "mechanics.manage": _MANAGEMENT | {Role.WORKSHOP_CHIEF},
    "mechanics.absences": _MANAGEMENT | {Role.WORKSHOP_CHIEF},
    "mechanics.deactivate": _MANAGEMENT,
    # Custo/hora do mecânico: dado interno (margens), só gestão e financeiro.
    "mechanics.cost": _MANAGEMENT | {Role.FINANCE},
    "specialties.manage": _MANAGEMENT,
    # Agendamentos (Fase 3). Oficinas acessíveis; o Mecânico só vê os seus (selector).
    "appointments.view": STAFF_ROLES - {Role.FINANCE},
    "appointments.manage": _FRONT_DESK | {Role.WORKSHOP_CHIEF},
    "appointments.cancel": _FRONT_DESK,
    # Diagnósticos (Fase 3). Oficinas acessíveis; o Mecânico só os que realiza (selector).
    "diagnostics.view": STAFF_ROLES - {Role.FINANCE},
    "diagnostics.manage": _FRONT_DESK | {Role.WORKSHOP_CHIEF, Role.MECHANIC},
    "diagnostics.reopen": _MANAGEMENT | {Role.WORKSHOP_CHIEF},
    "inspection_templates.manage": _MANAGEMENT | {Role.WORKSHOP_CHIEF},
    # Catálogo de serviços (Fase 3)
    "catalog.view": STAFF_ROLES,
    "catalog.manage": _MANAGEMENT,
    # Orçamentos (Fase 3). Oficinas acessíveis; o Mecânico só os das suas OS (selector).
    "quotes.view": STAFF_ROLES,
    "quotes.manage": _FRONT_DESK | {Role.WORKSHOP_CHIEF},
    "quotes.decide": _FRONT_DESK,
    # Ordens de serviço (02 §5.1 — permissões por estado de destino)
    "service_orders.view": STAFF_ROLES,
    "service_orders.manage": _FRONT_DESK | {Role.WORKSHOP_CHIEF},
    "service_orders.execute": _MANAGEMENT | {Role.WORKSHOP_CHIEF},
    "service_orders.deliver": _FRONT_DESK,
    "service_orders.cancel": _MANAGEMENT | {Role.WORKSHOP_CHIEF},
    "service_orders.reopen": _MANAGEMENT,
    # Tarefas da OS: atribuição pela chefia; o Mecânico regista trabalho nas suas.
    "tasks.manage": _MANAGEMENT | {Role.WORKSHOP_CHIEF},
    "tasks.work": _MANAGEMENT | {Role.WORKSHOP_CHIEF, Role.MECHANIC},
    # Inventário (Fase 4). Stock só das oficinas acessíveis.
    "inventory.view": STAFF_ROLES,
    "inventory.manage": _MANAGEMENT,
    "inventory.adjust": _MANAGEMENT,
    # Requisitar peças para OS (Chefe e Mecânico — matriz 02 §3).
    "inventory.issue": _MANAGEMENT | {Role.WORKSHOP_CHIEF, Role.MECHANIC},
}


def has_permission(role: str, code: str) -> bool:
    """Verdadeiro se o perfil detém a permissão.

    Um código inexistente é um erro de programação: falha de forma ruidosa em
    vez de negar silenciosamente (seria fácil de não detectar).
    """
    if code not in PERMISSIONS:
        raise KeyError(f"Permissão não registada: {code}")
    return role in PERMISSIONS[code]


def permissions_for_role(role: str) -> list[str]:
    return sorted(code for code, roles in PERMISSIONS.items() if role in roles)
