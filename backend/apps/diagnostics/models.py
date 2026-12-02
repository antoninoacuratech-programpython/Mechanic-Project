from django.conf import settings
from django.db import models
from apps.appointments.models import Appointment
from apps.customers.models import Customer
from apps.files.models import StoredFile
from apps.mechanics.models import Mechanic
from apps.tenants.models import TenantOwnedModel
from apps.vehicles.models import Vehicle
from apps.workshops.models import Workshop


DEFAULT_TEMPLATE_NAME = "Inspecção geral"
DEFAULT_TEMPLATE_ITEMS = (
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


class InspectionTemplate(TenantOwnedModel):
    name = models.CharField("nome", max_length=120)
    is_active = models.BooleanField("activo", default=True)

    class Meta:
        verbose_name = "modelo de inspecção"
        verbose_name_plural = "modelos de inspecção"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class InspectionItem(TenantOwnedModel):
    template = models.ForeignKey(InspectionTemplate, on_delete=models.CASCADE, related_name="items")
    group = models.CharField("grupo", max_length=80)
    label = models.CharField("item", max_length=160)
    position = models.PositiveSmallIntegerField("posição", default=0)

    class Meta:
        verbose_name = "item de inspecção"
        verbose_name_plural = "itens de inspecção"
        ordering = ["position"]


class DiagnosticStatus(models.TextChoices):
    EM_CURSO = "EM_CURSO", "Em curso"
    CONCLUIDO = "CONCLUIDO", "Concluído"


class Diagnostic(TenantOwnedModel):
    workshop = models.ForeignKey(
        Workshop, on_delete=models.PROTECT, related_name="diagnostics", verbose_name="oficina"
    )
    customer = models.ForeignKey(
        Customer, on_delete=models.PROTECT, related_name="diagnostics", verbose_name="cliente"
    )
    vehicle = models.ForeignKey(
        Vehicle, on_delete=models.PROTECT, related_name="diagnostics", verbose_name="veículo"
    )
    # Um agendamento dá origem a, no máximo, um diagnóstico (RF-APP-05).
    appointment = models.OneToOneField(
        Appointment,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="diagnostic",
        verbose_name="agendamento",
    )
    performed_by = models.ForeignKey(
        Mechanic,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="diagnostics",
        verbose_name="técnico",
    )
    template = models.ForeignKey(
        InspectionTemplate,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="diagnostics",
        verbose_name="checklist",
    )
    mileage_in = models.PositiveIntegerField("quilometragem de entrada")
    customer_complaint = models.TextField("reclamação do cliente")
    technical_diagnosis = models.TextField("diagnóstico técnico", blank=True)
    recommendations = models.TextField("recomendações", blank=True)
    status = models.CharField(
        "estado", max_length=12, choices=DiagnosticStatus.choices, default=DiagnosticStatus.EM_CURSO
    )
    completed_at = models.DateTimeField("concluído em", null=True, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "diagnóstico"
        verbose_name_plural = "diagnósticos"
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tenant", "workshop", "-created_at"]),
            models.Index(fields=["vehicle", "-created_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.vehicle} · {self.created_at:%Y-%m-%d}"


class DiagnosticSymptom(TenantOwnedModel):
    diagnostic = models.ForeignKey(Diagnostic, on_delete=models.CASCADE, related_name="symptoms")
    description = models.CharField("sintoma", max_length=200)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position"]


class Condition(models.TextChoices):
    BOM = "BOM", "Bom"
    ATENCAO = "ATENCAO", "Atenção"
    URGENTE = "URGENTE", "Urgente"
    NA = "NA", "N.A."


class InspectionResult(TenantOwnedModel):
    diagnostic = models.ForeignKey(Diagnostic, on_delete=models.CASCADE, related_name="results")
    item = models.ForeignKey(InspectionItem, on_delete=models.PROTECT, related_name="results")
    condition = models.CharField("estado", max_length=10, choices=Condition.choices)
    note = models.CharField("nota", max_length=200, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["diagnostic", "item"], name="diagnostics_result_unique"
            ),
        ]


class Severity(models.TextChoices):
    BAIXA = "BAIXA", "Baixa"
    MEDIA = "MEDIA", "Média"
    ALTA = "ALTA", "Alta"
    CRITICA = "CRITICA", "Crítica"


class DiagnosticFinding(TenantOwnedModel):
    """Problema identificado (RF-DIA-05) ou recomendação futura (RF-DIA-06)."""

    diagnostic = models.ForeignKey(Diagnostic, on_delete=models.CASCADE, related_name="findings")
    description = models.CharField("descrição", max_length=300)
    severity = models.CharField("gravidade", max_length=10, choices=Severity.choices)
    is_future_recommendation = models.BooleanField("recomendação futura", default=False)
    position = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["position"]


class DiagnosticPhoto(TenantOwnedModel):
    diagnostic = models.ForeignKey(Diagnostic, on_delete=models.CASCADE, related_name="photos")
    file = models.OneToOneField(
        StoredFile, on_delete=models.PROTECT, related_name="diagnostic_photo"
    )
    caption = models.CharField("legenda", max_length=200, blank=True)

    class Meta:
        verbose_name = "fotografia"
        verbose_name_plural = "fotografias"
        ordering = ["created_at"]
