"""Preenche a oficina com dados fictícios de demonstração (apenas em DEBUG).

Uso: python manage.py seed_demo

- Idempotente: se o Administrador de demonstração já existir, não altera nada.
- Cria um utilizador por perfil (Administrador, Recepcionista, Mecânico) com uma
  palavra-passe aleatória gravada em ``backend/.demo_credentials.json`` (ignorado
  pelo git), clientes, veículos, produtos com estoque (alguns abaixo do mínimo),
  tipos de serviço, um orçamento por decidir e uma OS em curso.
"""

import json
import secrets
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.models import Role, User
from apps.accounts.services import create_user
from apps.core.models import Oficina
from apps.customers.services import create_customer
from apps.inventory.services import receive_stock, save_part
from apps.mechanics.services import create_mechanic
from apps.service_orders.models import ItemType
from apps.service_orders.services import (
    create_order,
    create_quote,
    save_catalog_item,
    save_category,
)
from apps.vehicles.services import create_vehicle

CREDENTIALS_FILE = Path(settings.BASE_DIR) / ".demo_credentials.json"
USERS = [
    ("demo-admin@mecanicapro.test", "Administrador", "Demo", Role.ADMIN),
    ("demo-rececao@mecanicapro.test", "Recepcionista", "Demo", Role.RECEPTIONIST),
    ("demo-mecanico@mecanicapro.test", "Mecânico", "Demo", Role.MECHANIC),
    ("demo-gerente@mecanicapro.test", "Gerente", "Demo", Role.MANAGER),
    ("demo-chefe@mecanicapro.test", "Chefe", "Demo", Role.WORKSHOP_CHIEF),
    ("demo-armazem@mecanicapro.test", "Armazém", "Demo", Role.WAREHOUSE),
    ("demo-caixa@mecanicapro.test", "Caixa", "Demo", Role.CASHIER),
]
CUSTOMERS = [
    {"name": "João Manuel Domingos", "phone": "923 111 222", "nif": "004567890LA041"},
    {"name": "Maria Fernanda Lopes", "phone": "924 333 444", "email": "maria.lopes@example.com"},
    {
        "name": "Transportes Kwanza Lda",
        "customer_type": "COMPANY",
        "phone": "222 555 666",
        "nif": "5417123456",
    },
]
VEHICLES = [
    (
        0,
        {
            "plate": "LD-12-34-AB",
            "make": "Toyota",
            "model": "Hilux",
            "year": 2019,
            "fuel_type": "GASOLEO",
            "color": "Branco",
        },
        85_400,
    ),
    (
        1,
        {
            "plate": "LD-56-78-CD",
            "make": "Hyundai",
            "model": "i10",
            "year": 2021,
            "fuel_type": "GASOLINA",
            "color": "Cinzento",
        },
        32_150,
    ),
    (
        2,
        {
            "plate": "LD-90-12-EF",
            "make": "Mitsubishi",
            "model": "Canter",
            "year": 2017,
            "fuel_type": "GASOLEO",
        },
        210_000,
    ),
    (
        2,
        {
            "plate": "LD-34-56-GH",
            "make": "Toyota",
            "model": "Land Cruiser",
            "year": 2020,
            "fuel_type": "GASOLEO",
            "color": "Preto",
        },
        120_300,
    ),
]
# (sku, nome, marca, unidade, preço de venda, custo, quantidade, mínimo, localização)
PARTS = [
    ("OLEO-5W30", "Óleo de motor 5W30", "Total", "L", "6500", "4200", 40, 20, "A1"),
    ("FILT-OLEO-HLX", "Filtro de óleo Hilux", "Toyota", "UN", "9800", "6000", 12, 5, "A2"),
    ("FILT-AR-HLX", "Filtro de ar Hilux", "Toyota", "UN", "14500", "9500", 3, 5, "A2"),
    ("PAST-TRAV-I10", "Pastilhas de travão i10", "Bosch", "JOGO", "28000", "18500", 2, 4, "B1"),
    ("VELA-NGK", "Vela de ignição", "NGK", "UN", "4500", "2600", 24, 8, "B2"),
    ("BAT-70AH", "Bateria 70Ah", "Varta", "UN", "95000", "68000", 4, 2, "C1"),
    ("LAMP-H4", "Lâmpada H4", "Philips", "UN", "3500", "1900", 1, 6, "B3"),
]
# (código, nome, preço, horas)
SERVICES = [
    ("MUD-OLEO", "Mudança de óleo e filtro", "15000", "1.0"),
    ("REV-GERAL", "Revisão geral", "45000", "3.0"),
    ("TRAV-DIANT", "Substituição de pastilhas (dianteiras)", "20000", "1.5"),
    ("DIAG-ELET", "Diagnóstico electrónico", "12000", "0.5"),
    ("ALINH", "Alinhamento e calibragem", "18000", "1.0"),
]


class Command(BaseCommand):
    help = "Preenche a oficina com dados de demonstração (apenas desenvolvimento)."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_demo só pode correr com DEBUG=True (desenvolvimento).")
        if User.objects.filter(email=USERS[0][0]).exists():
            self._add_missing_users()
            self.stdout.write("Os dados de demonstração já existem.")
            if CREDENTIALS_FILE.exists():
                self.stdout.write(f"Credenciais em {CREDENTIALS_FILE}")
            return
        password = secrets.token_urlsafe(12)
        with transaction.atomic():
            self._seed(password)
        CREDENTIALS_FILE.write_text(
            json.dumps({"password": password, "users": [u[0] for u in USERS]}, indent=2),
            encoding="utf-8",
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Dados de demonstração criados. Credenciais em {CREDENTIALS_FILE} "
                "(não versionado)."
            )
        )

    def _add_missing_users(self) -> None:
        """Acrescenta perfis novos a uma demonstração já criada, com a mesma senha."""
        if not CREDENTIALS_FILE.exists():
            return
        data = json.loads(CREDENTIALS_FILE.read_text(encoding="utf-8"))
        added = []
        for email, first, last, role in USERS:
            if not User.objects.filter(email=email).exists():
                create_user(
                    email=email,
                    password=data["password"],
                    role=role,
                    first_name=first,
                    last_name=last,
                )
                added.append(email)
        if added:
            data["users"] = [u[0] for u in USERS]
            CREDENTIALS_FILE.write_text(json.dumps(data, indent=2), encoding="utf-8")
            self.stdout.write(f"Utilizadores acrescentados: {', '.join(added)}")

    def _seed(self, password: str) -> None:
        oficina = Oficina.get()
        oficina.name = "Auto Demo"
        oficina.legal_name = "Auto Demo, Lda"
        oficina.nif = "5000000001"
        oficina.email = "geral@autodemo.test"
        oficina.phone = "923 000 000"
        oficina.city = "Luanda"
        oficina.province = "Luanda"
        oficina.default_vat_rate = Decimal("14")
        oficina.save()

        users = {}
        for email, first, last, role in USERS:
            users[role] = create_user(
                email=email, password=password, role=role, first_name=first, last_name=last
            )
        # Acima de 5 % de desconto, a Recepção pede aprovação ao Gerente.
        users[Role.RECEPTIONIST].discount_limit = Decimal(5)
        users[Role.RECEPTIONIST].save(update_fields=["discount_limit"])
        admin = users[Role.ADMIN]
        mechanic = create_mechanic(
            user=users[Role.MECHANIC],
            full_name="Mecânico Demo",
            phone="925 000 111",
            hourly_cost=Decimal("3500"),
        )
        create_mechanic(full_name="Paulo Sebastião", phone="925 222 333")

        customers = [
            create_customer(actor=admin, confirm_duplicate=True, **data) for data in CUSTOMERS
        ]
        vehicles = [
            create_vehicle(customer=customers[index], actor=admin, current_mileage=mileage, **data)
            for index, data, mileage in VEHICLES
        ]

        parts = {}
        for sku, name, brand, unit, price, cost, qty, minimum, location in PARTS:
            part = save_part(
                sku=sku,
                name=name,
                brand=brand,
                unit=unit,
                sale_price=Decimal(price),
                min_stock=Decimal(minimum),
                location=location,
            )
            receive_stock(
                part=part,
                quantity=Decimal(qty),
                unit_cost=Decimal(cost),
                reason="Estoque inicial",
                actor=admin,
            )
            parts[sku] = part

        category = save_category(name="Manutenção")
        services = {
            code: save_catalog_item(
                category=category,
                code=code,
                name=name,
                default_price=Decimal(price),
                estimated_hours=Decimal(hours),
            )
            for code, name, price, hours in SERVICES
        }

        create_quote(
            actor=users[Role.RECEPTIONIST],
            customer=customers[1],
            vehicle=vehicles[1],
            notes="Ruído ao travar. Substituir pastilhas dianteiras.",
            items=[
                {"item_type": ItemType.LABOUR, "service_item": services["TRAV-DIANT"]},
                {
                    "item_type": ItemType.PART,
                    "part": parts["PAST-TRAV-I10"],
                    "quantity": Decimal(1),
                },
            ],
        )
        create_order(
            actor=users[Role.RECEPTIONIST],
            customer=customers[0],
            vehicle=vehicles[0],
            mileage_in=85_400,
            responsible=mechanic,
        )
