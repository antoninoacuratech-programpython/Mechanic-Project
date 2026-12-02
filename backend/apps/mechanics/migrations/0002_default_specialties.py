"""Especialidades habituais para as empresas já existentes (as novas recebem-nas por sinal).

Só acrescenta (não altera nem apaga): reversível sem perda de dados de clientes.
"""

from django.db import migrations

DEFAULTS = (
    "Motor",
    "Electricidade",
    "Travões",
    "Suspensão",
    "Transmissão",
    "Chaparia",
    "Pintura",
    "Ar condicionado",
    "Diagnóstico electrónico",
    "Pneus",
)


def create_defaults(apps, schema_editor):
    Tenant = apps.get_model("tenants", "Tenant")
    Specialty = apps.get_model("mechanics", "Specialty")
    for tenant in Tenant.objects.all():
        existing = {
            n.lower()
            for n in Specialty.objects.filter(tenant=tenant).values_list("name", flat=True)
        }
        Specialty.objects.bulk_create(
            [Specialty(tenant=tenant, name=n) for n in DEFAULTS if n.lower() not in existing]
        )


class Migration(migrations.Migration):
    dependencies = [
        ("mechanics", "0001_initial"),
        ("tenants", "0001_initial"),
    ]

    operations = [migrations.RunPython(create_defaults, migrations.RunPython.noop)]
