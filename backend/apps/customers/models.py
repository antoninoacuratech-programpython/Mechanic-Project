from django.db import models
from apps.tenants.models import TenantOwnedModel
class CustomerType(models.TextChoices):
    INDIVIDUAL = "INDIVIDUAL", "Particular"
    COMPANY = "COMPANY", "Empresa"

class Customer(TenantOwnedModel):
    customer_type = models.CharField(
        "tipo", max_length=12, choices=CustomerType.choices, default=CustomerType.INDIVIDUAL
    )
    name = models.CharField("nome", max_length=200)
    nif = models.CharField("NIF", max_length=20, blank=True)
    id_document_number = models.CharField(
        "n.º do documento de identificação", max_length=30, blank=True
    )
    phone = models.CharField("telefone", max_length=16, blank=True, help_text="Formato E.164.")
    email = models.EmailField("e-mail", blank=True)
    address = models.CharField("morada", max_length=255, blank=True)
    notes = models.TextField("observações internas", blank=True)
    marketing_consent = models.BooleanField(
        "aceita comunicações", default=False, help_text="Consentimento para mensagens (RF-CUS-08)."
    )
    is_active = models.BooleanField("activo", default=True)
    created_by = models.ForeignKey(
        "accounts.User", on_delete=models.SET_NULL, null=True, editable=False, related_name="+"
    )

    class Meta:
        verbose_name = "cliente"
        verbose_name_plural = "clientes"
        ordering = ["name"]
        constraints = [
            # NIF único por empresa quando preenchido (particulares podem não o indicar).
            models.UniqueConstraint(
                fields=["tenant", "nif"],
                condition=~models.Q(nif=""),
                name="customers_tenant_nif_unique",
            ),
        ]
        indexes = [
            models.Index(fields=["tenant", "phone"], name="customers_tenant_phone_idx"),
            models.Index(fields=["tenant", "name"], name="customers_tenant_name_idx"),
        ]

    def __str__(self) -> str:
        return self.name


class CustomerContact(TenantOwnedModel):


    customer = models.ForeignKey(Customer, on_delete=models.CASCADE, related_name="contacts")
    name = models.CharField("nome", max_length=150)
    role = models.CharField("função", max_length=100, blank=True)
    phone = models.CharField("telefone", max_length=16, blank=True)
    email = models.EmailField("e-mail", blank=True)

    class Meta:
        verbose_name = "contacto de cliente"
        verbose_name_plural = "contactos de clientes"
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.customer})"
