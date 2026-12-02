"""Cria uma empresa de demonstração com dados fictícios (apenas em DEBUG).

Uso: python manage.py seed_demo

- Idempotente: se a empresa de demonstração já existir, não altera nada.
- As contas usam o domínio reservado ``.test`` e uma palavra-passe aleatória,
  gravada em ``backend/.demo_credentials.json`` (ignorado pelo git). Nunca usar
  em produção (docs/08_TESTING_STRATEGY.md).
"""

import json
import secrets
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.accounts.models import Role
from apps.accounts.services import add_membership, create_user
from apps.customers.services import create_customer
from apps.subscriptions.models import Plan
from apps.subscriptions.services import onboard_tenant
from apps.tenants.models import Tenant
from apps.vehicles.services import create_vehicle
from apps.workshops.services import create_workshop

DEMO_NIF = "5000000001"
CREDENTIALS_FILE = Path(settings.BASE_DIR) / ".demo_credentials.json"
USERS = [
    ("demo-dono@mecanicapro.test", "Dono", "Demo", Role.OWNER),
    ("demo-rececao@mecanicapro.test", "Rececionista", "Demo", Role.RECEPTIONIST),
    ("demo-chefe@mecanicapro.test", "Chefe", "Oficina", Role.WORKSHOP_CHIEF),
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


class Command(BaseCommand):
    help = "Cria a empresa de demonstração (apenas desenvolvimento)."

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("seed_demo só pode correr com DEBUG=True (desenvolvimento).")
        if Tenant.objects.filter(nif=DEMO_NIF).exists():
            self.stdout.write("A empresa de demonstração já existe; nada a fazer.")
            if CREDENTIALS_FILE.exists():
                self.stdout.write(f"Credenciais em {CREDENTIALS_FILE}")
            return
        password = secrets.token_urlsafe(12)
        with transaction.atomic():
            plan, _ = Plan.objects.get_or_create(
                code="demo",
                defaults={"name": "Demonstração", "monthly_price": 0, "trial_days": 30},
            )
            tenant = onboard_tenant(
                plan=plan,
                legal_name="Auto Demo, Lda",
                trade_name="Auto Demo",
                nif=DEMO_NIF,
                email="geral@autodemo.test",
            ).tenant
            create_workshop(
                tenant=tenant,
                name="Auto Demo — Talatona",
                code="TAL",
                province="Luanda",
                municipality="Talatona",
            )
            owner = None
            for email, first, last, role in USERS:
                user = create_user(email=email, password=password, first_name=first, last_name=last)
                add_membership(tenant=tenant, user=user, role=role)
                owner = owner or user
            customers = [
                create_customer(tenant=tenant, actor=owner, confirm_duplicate=True, **data)
                for data in CUSTOMERS
            ]
            for index, data, mileage in VEHICLES:
                create_vehicle(
                    tenant=tenant,
                    customer=customers[index],
                    actor=owner,
                    current_mileage=mileage,
                    **data,
                )
        CREDENTIALS_FILE.write_text(
            json.dumps({"password": password, "users": [u[0] for u in USERS]}, indent=2),
            encoding="utf-8",
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Empresa de demonstração criada. Credenciais em {CREDENTIALS_FILE} "
                "(não versionado)."
            )
        )
