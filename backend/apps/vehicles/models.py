"""Veículos (RF-VEH-01..07). Pertencem à empresa; o proprietário actual é um cliente."""

from django.core.validators import MinValueValidator
from django.db import models

from apps.customers.models import Customer
from apps.tenants.models import TenantOwnedModel


class FuelType(models.TextChoices):
    GASOLINA = "GASOLINA", "Gasolina"
    GASOLEO = "GASOLEO", "Gasóleo"
    HIBRIDO = "HIBRIDO", "Híbrido"
    ELECTRICO = "ELECTRICO", "Eléctrico"
    GPL = "GPL", "GPL"
    OUTRO = "OUTRO", "Outro"


class Vehicle(TenantOwnedModel):
    customer = models.ForeignKey(
        Customer, on_delete=models.PROTECT, related_name="vehicles", verbose_name="proprietário"
    )
    plate = models.CharField("matrícula", max_length=20)
    # Só letras e algarismos, maiúsculas: "LD-12-34-AB" e "ld 12 34 ab" são o mesmo veículo.
    plate_normalized = models.CharField(max_length=20, editable=False)
    make = models.CharField("marca", max_length=60)
    model = models.CharField("modelo", max_length=60, blank=True)
    year = models.PositiveSmallIntegerField("ano", null=True, blank=True)
    color = models.CharField("cor", max_length=40, blank=True)
    vin = models.CharField("n.º de chassis (VIN)", max_length=30, blank=True)
    fuel_type = models.CharField("combustível", max_length=10, choices=FuelType.choices, blank=True)
    current_mileage = models.PositiveIntegerField("quilometragem actual", default=0)
    notes = models.TextField("observações internas", blank=True)
    is_active = models.BooleanField("activo", default=True)

    class Meta:
        verbose_name = "veículo"
        verbose_name_plural = "veículos"
        ordering = ["plate_normalized"]
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "plate_normalized"], name="vehicles_tenant_plate_unique"
            ),
            models.UniqueConstraint(
                fields=["tenant", "vin"],
                condition=~models.Q(vin=""),
                name="vehicles_tenant_vin_unique",
            ),
        ]
        indexes = [models.Index(fields=["tenant", "customer"], name="vehicles_tenant_customer_idx")]

    def __str__(self) -> str:
        return f"{self.plate} — {self.make} {self.model}".strip()


class VehicleOwnership(TenantOwnedModel):
    """Histórico de proprietários (RF-VEH-04). O registo aberto tem `end_date` nulo."""

    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="ownerships")
    customer = models.ForeignKey(Customer, on_delete=models.PROTECT, related_name="+")
    start_date = models.DateField("desde")
    end_date = models.DateField("até", null=True, blank=True)

    class Meta:
        verbose_name = "proprietário (histórico)"
        verbose_name_plural = "proprietários (histórico)"
        ordering = ["-start_date", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["vehicle"],
                condition=models.Q(end_date__isnull=True),
                name="vehicles_one_open_ownership",
            ),
        ]


class MileageSource(models.TextChoices):
    MANUAL = "MANUAL", "Registo manual"
    DIAGNOSTIC = "DIAGNOSTIC", "Diagnóstico"
    ORDER_IN = "ORDER_IN", "Entrada de OS"
    ORDER_OUT = "ORDER_OUT", "Entrega de OS"


class MileageReading(TenantOwnedModel):
    """Leituras de quilometragem (RF-VEH-05). Imutáveis."""

    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="mileage_readings")
    value = models.PositiveIntegerField("quilometragem", validators=[MinValueValidator(0)])
    source = models.CharField("origem", max_length=12, choices=MileageSource.choices)
    source_id = models.UUIDField("registo de origem", null=True, blank=True)
    override_reason = models.CharField(
        "justificação (valor inferior ao anterior)", max_length=255, blank=True
    )
    recorded_by = models.ForeignKey(
        "accounts.User", on_delete=models.SET_NULL, null=True, related_name="+"
    )

    class Meta:
        verbose_name = "leitura de quilometragem"
        verbose_name_plural = "leituras de quilometragem"
        ordering = ["-created_at"]
