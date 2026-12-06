"""Registo único de permissões (RBAC) — fonte de verdade da autorização.

Cada permissão é um código `<domínio>.<acção>` associado aos perfis que a
detêm. Os endpoints declaram o código exigido por acção; nunca verificam
perfis directamente. O âmbito dentro de uma permissão (ex.: o Mecânico só vê
as suas tarefas) é aplicado nos selectors.
"""

from .models import Role

A = Role.ADMIN
G = Role.MANAGER
R = Role.RECEPTIONIST
C = Role.WORKSHOP_CHIEF
M = Role.MECHANIC
W = Role.WAREHOUSE
X = Role.CASHIER


def roles(*items: str) -> frozenset[str]:
    return frozenset(items)


ALL = frozenset(Role.values)
# Direcção: Administrador (proprietário) e Gerente.
DIRECTION = roles(A, G)

PERMISSIONS: dict[str, frozenset[str]] = {
    # Dados da oficina (configurações)
    "oficina.view": ALL,
    "oficina.change": roles(A),
    # Painéis de indicadores
    "dashboard.admin": DIRECTION,
    "dashboard.reception": roles(A, G, R),
    "dashboard.mechanic": roles(A, G, C, M),
    # Equipa. Só o Administrador gere Administradores e Gerentes (services).
    "users.view": roles(A, G, C),
    "users.manage": DIRECTION,
    # Clientes
    "customers.view": roles(A, G, R, C, X),
    "customers.manage": roles(A, G, R),
    "customers.deactivate": DIRECTION,
    # Veículos
    "vehicles.view": roles(A, G, R, C, M, X),
    "vehicles.manage": roles(A, G, R, C),
    "vehicles.transfer": roles(A, G, R),
    "vehicles.mileage": roles(A, G, R, C, M),
    "vehicles.deactivate": DIRECTION,
    # Equipa técnica (mecânicos). O Mecânico vê-se a si próprio (selector).
    "mechanics.view": roles(A, G, R, C, M),
    "mechanics.manage": DIRECTION,
    "mechanics.absences": roles(A, G, C),
    "mechanics.deactivate": DIRECTION,
    # Custo/hora do mecânico: dado interno (margens).
    "mechanics.cost": DIRECTION,
    "specialties.manage": DIRECTION,
    # Agendamentos. O Mecânico só vê os seus (selector).
    "appointments.view": roles(A, G, R, C, M),
    "appointments.manage": roles(A, G, R, C),
    "appointments.cancel": roles(A, G, R, C),
    # Diagnósticos: a Recepção consulta, não altera. O Mecânico só os seus.
    "diagnostics.view": roles(A, G, R, C, M),
    "diagnostics.manage": roles(A, G, C, M),
    "diagnostics.reopen": roles(A, G, C),
    "inspection_templates.manage": roles(A, G, C),
    # Tipos de serviço e preços comerciais
    "catalog.view": ALL,
    "catalog.manage": DIRECTION,
    # Orçamentos: criados pela Recepção/Direcção; Chefe e Caixa consultam.
    "quotes.view": roles(A, G, R, C, X),
    "quotes.manage": roles(A, G, R),
    "quotes.decide": roles(A, G, R),
    # Aprova descontos acima do limite de quem os pede (sem limite próprio).
    "quotes.approve_discount": DIRECTION,
    # Ordens de serviço. A Recepção abre a OS na recepção do veículo.
    "service_orders.view": ALL,
    "service_orders.manage": roles(A, G, R, C),
    "service_orders.execute": roles(A, G, C, M),
    "service_orders.quality": roles(A, G, C),
    "service_orders.deliver": roles(A, G, R),
    "service_orders.cancel": DIRECTION,
    "service_orders.reopen": DIRECTION,
    # Autoriza iniciar trabalhos sem orçamento aprovado (excepção documentada).
    "service_orders.authorize_exception": DIRECTION,
    # Tarefas: o Chefe distribui; o Mecânico regista trabalho nas suas.
    "tasks.manage": roles(A, G, C),
    "tasks.work": roles(A, G, C, M),
    # Armazém e stock
    "inventory.view": ALL,
    "inventory.manage": roles(A, G, W),
    "inventory.adjust": roles(A, G, W),
    # Custo das peças (custo médio e de entrada): dado interno.
    "inventory.cost": roles(A, G, W),
    # Saída e devolução de peças por OS; reserva e entrega dos pedidos de peças.
    "inventory.issue": roles(A, G, W),
    # Pedidos de peças: o Mecânico pede, o Chefe valida, o Armazém reserva e entrega.
    "part_requests.create": roles(A, G, C, M),
    "part_requests.validate": roles(A, G, C),
    # Compras: o Armazém prepara e recebe; a Direcção aprova (quem pede não aprova).
    "suppliers.view": roles(A, G, W),
    "suppliers.manage": roles(A, G, W),
    "purchases.view": roles(A, G, W),
    "purchases.manage": roles(A, G, W),
    "purchases.approve": DIRECTION,
    "purchases.receive": roles(A, G, W),
    # Facturação interna e caixa. A Recepção consulta (para entregar o veículo);
    # estornos, anulações e entregas a crédito são da Direcção.
    "billing.view": roles(A, G, R, X),
    "billing.issue": roles(A, G, X),
    "billing.receive": roles(A, G, X),
    "billing.reverse": DIRECTION,
    "billing.cancel": DIRECTION,
    "billing.credit": DIRECTION,
    # Recursos humanos: salários e comissões (só o Administrador define os da Direcção).
    "hr.view": DIRECTION,
    "hr.manage": DIRECTION,
    # Relatórios por perfil: cada um vê os da sua área (o Mecânico, só a sua produtividade).
    "reports.financial": roles(A, G, X),
    "reports.orders": roles(A, G, R, C),
    "reports.productivity": roles(A, G, C, M),
    "reports.inventory": roles(A, G, W),
    # Registo de auditoria (só leitura).
    "audit.view": DIRECTION,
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
