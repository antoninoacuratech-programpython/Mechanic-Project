"""Registo único de permissões (RBAC) — fonte de verdade da autorização.

Cada permissão é um código `<domínio>.<acção>` associado aos perfis que a
detêm. Os endpoints declaram o código exigido por acção; nunca verificam
perfis directamente. Três perfis (ADR-0019): Administrador, Recepcionista e
Mecânico.
"""

from .models import Role

ALL = frozenset(Role.values)
ADMIN = frozenset({Role.ADMIN})
# Atendimento: quem regista clientes, veículos, orçamentos e entregas ao balcão.
FRONT_DESK = frozenset({Role.ADMIN, Role.RECEPTIONIST})
# Oficina: quem executa e acompanha o trabalho técnico.
WORKSHOP = frozenset({Role.ADMIN, Role.MECHANIC})

PERMISSIONS: dict[str, frozenset[str]] = {
    # Dados da oficina
    "oficina.view": ALL,
    "oficina.change": ADMIN,
    # Painéis de indicadores (o Administrador vê também os de Recepção e Mecânico)
    "dashboard.admin": ADMIN,
    "dashboard.reception": FRONT_DESK,
    "dashboard.mechanic": WORKSHOP,
    # Equipa (mecânicos e recepcionistas com acesso ao sistema)
    "users.view": ADMIN,
    "users.manage": ADMIN,
    # Clientes
    "customers.view": ALL,
    "customers.manage": FRONT_DESK,
    "customers.deactivate": ADMIN,
    # Veículos
    "vehicles.view": ALL,
    "vehicles.manage": FRONT_DESK,
    "vehicles.transfer": FRONT_DESK,
    "vehicles.mileage": ALL,
    "vehicles.deactivate": ADMIN,
    # Mecânicos
    "mechanics.view": ALL,
    "mechanics.manage": ADMIN,
    "mechanics.absences": ADMIN,
    "mechanics.deactivate": ADMIN,
    # Custo/hora do mecânico: dado interno (margens).
    "mechanics.cost": ADMIN,
    "specialties.manage": ADMIN,
    # Agendamentos. O Mecânico só vê os seus (selector).
    "appointments.view": ALL,
    "appointments.manage": FRONT_DESK,
    "appointments.cancel": FRONT_DESK,
    # Diagnósticos. O Mecânico só os que realiza (selector).
    "diagnostics.view": ALL,
    "diagnostics.manage": ALL,
    "diagnostics.reopen": ADMIN,
    "inspection_templates.manage": ADMIN,
    # Tipos de serviço (catálogo)
    "catalog.view": ALL,
    "catalog.manage": ADMIN,
    # Orçamentos. O Mecânico só os seus (selector) e pode abri-los.
    "quotes.view": ALL,
    "quotes.manage": ALL,
    "quotes.decide": FRONT_DESK,
    # Serviços / ordens de serviço
    "service_orders.view": ALL,
    "service_orders.manage": FRONT_DESK,
    "service_orders.execute": ALL,
    "service_orders.deliver": FRONT_DESK,
    "service_orders.cancel": FRONT_DESK,
    "service_orders.reopen": ADMIN,
    # Tarefas do serviço: atribuição pela recepção/administração; o Mecânico
    # regista trabalho nas suas.
    "tasks.manage": FRONT_DESK,
    "tasks.work": ALL,
    # Produtos e estoque
    "inventory.view": ALL,
    "inventory.manage": ADMIN,
    "inventory.adjust": ADMIN,
    # Custo das peças (custo médio e custo de entrada): dado interno (margens).
    "inventory.cost": ADMIN,
    # Requisitar peças para um serviço.
    "inventory.issue": ALL,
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
