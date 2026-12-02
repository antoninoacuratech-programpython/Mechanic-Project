"""Checklist "Inspecção geral" para as empresas já existentes (as novas recebem-na por sinal).

Só acrescenta dados; reverter não apaga nada.
"""

from django.db import migrations

NAME = "Inspecção geral"
ITEMS = (
    ("Motor", "Nível e estado do óleo"),
    ("Motor", "Fugas de óleo ou líquidos"),
    ("Motor", "Correias (distribuição e acessórios)"),
    ("Motor", "Líquido de refrigeração"),
    ("Travões", "Pastilhas"),
    ("Travões", "Discos"),
    ("Travões", "Líquido de travões"),
    ("Suspensão e direcção", "Amortecedores"),
    ("Suspensão e direcção", "Rótulas e terminais de direcção"),
    ("Pneus", "Desgaste dos pneus"),
    ("Pneus", "Pressão dos pneus"),
    ("Sistema eléctrico", "Bateria"),
    ("Sistema eléctrico", "Iluminação e sinalização"),
    ("Habitáculo", "Ar condicionado"),
    ("Habitáculo", "Escovas limpa-vidros"),
)


def create_defaults(apps, schema_editor):
    Tenant = apps.get_model("tenants", "Tenant")
    Template = apps.get_model("diagnostics", "InspectionTemplate")
    Item = apps.get_model("diagnostics", "InspectionItem")
    for tenant in Tenant.objects.all():
        if Template.objects.filter(tenant=tenant).exists():
            continue
        template = Template.objects.create(tenant=tenant, name=NAME)
        Item.objects.bulk_create(
            [
                Item(tenant=tenant, template=template, group=group, label=label, position=i)
                for i, (group, label) in enumerate(ITEMS)
            ]
        )


class Migration(migrations.Migration):
    dependencies = [
        ("diagnostics", "0002_initial"),
        ("tenants", "0001_initial"),
    ]

    operations = [migrations.RunPython(create_defaults, migrations.RunPython.noop)]
