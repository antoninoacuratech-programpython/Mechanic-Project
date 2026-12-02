from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q
from django.db.models.functions import Lower

from apps.tenants.models import TenantOwnedModel
from apps.workshops.models import Workshop

DEFAULT_SPECIALTIES = (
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


class Specialty(TenantOwnedModel):
    name = models.CharField("nome", max_length=80)
    is_active = models.BooleanField("activa", default=True)

    class Meta:
        verbose_name = "especialidade"
        verbose_name_plural = "especialidades"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                F("tenant"), Lower("name"), name="mechanics_specialty_unique_name"
            ),
        ]

    def __str__(self) -> str:
        return self.name


class SkillLevel(models.TextChoices):
    JUNIOR = "JUNIOR", "Júnior"
    PLENO = "PLENO", "Pleno"
    SENIOR = "SENIOR", "Sénior"


class Mechanic(TenantOwnedModel):
    workshop = models.ForeignKey(
        Workshop, on_delete=models.PROTECT, related_name="mechanics", verbose_name="oficina"
    )
    # Opcional: há mecânicos sem acesso à aplicação (RF-MEC-01).
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="mechanic_profiles",
        verbose_name="utilizador",
    )
    full_name = models.CharField("nome completo", max_length=150)
    phone = models.CharField("telefone", max_length=20, blank=True)
    employee_code = models.CharField("n.º de funcionário", max_length=20, blank=True)
    # Custo interno (produtividade/margens): só gestão e financeiro o vêem.
    hourly_cost = models.DecimalField(
        "custo por hora (Kz)",
        max_digits=14,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(0)],
    )
    notes = models.TextField("observações internas", blank=True)
    is_active = models.BooleanField("activo", default=True)

    class Meta:
        verbose_name = "mecânico"
        verbose_name_plural = "mecânicos"
        ordering = ["full_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "user"],
                condition=Q(user__isnull=False),
                name="mechanics_mechanic_unique_user",
            ),
            models.UniqueConstraint(
                fields=["tenant", "employee_code"],
                condition=~Q(employee_code=""),
                name="mechanics_mechanic_unique_code",
            ),
            models.CheckConstraint(
                condition=Q(hourly_cost__isnull=True) | Q(hourly_cost__gte=0),
                name="mechanics_mechanic_cost_gte_0",
            ),
        ]

    def __str__(self) -> str:
        return self.full_name


class MechanicSpecialty(TenantOwnedModel):
    mechanic = models.ForeignKey(Mechanic, on_delete=models.CASCADE, related_name="skills")
    specialty = models.ForeignKey(Specialty, on_delete=models.PROTECT, related_name="skills")
    level = models.CharField("nível", max_length=10, choices=SkillLevel.choices)

    class Meta:
        verbose_name = "especialidade do mecânico"
        verbose_name_plural = "especialidades dos mecânicos"
        ordering = ["specialty__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["mechanic", "specialty"], name="mechanics_skill_unique"
            ),
        ]


class Weekday(models.IntegerChoices):
    MONDAY = 0, "Segunda-feira"
    TUESDAY = 1, "Terça-feira"
    WEDNESDAY = 2, "Quarta-feira"
    THURSDAY = 3, "Quinta-feira"
    FRIDAY = 4, "Sexta-feira"
    SATURDAY = 5, "Sábado"
    SUNDAY = 6, "Domingo"


class WorkSchedule(TenantOwnedModel):
    """Um período de trabalho semanal; vários por dia (ex.: manhã e tarde)."""

    mechanic = models.ForeignKey(Mechanic, on_delete=models.CASCADE, related_name="schedule")
    weekday = models.PositiveSmallIntegerField(
        "dia da semana", choices=Weekday.choices, validators=[MaxValueValidator(6)]
    )
    start_time = models.TimeField("início")
    end_time = models.TimeField("fim")

    class Meta:
        verbose_name = "período de trabalho"
        verbose_name_plural = "horário semanal"
        ordering = ["weekday", "start_time"]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_time__gt=F("start_time")), name="mechanics_schedule_end_after_start"
            ),
            models.CheckConstraint(
                condition=Q(weekday__lte=6), name="mechanics_schedule_weekday_valid"
            ),
        ]


class Absence(TenantOwnedModel):
    mechanic = models.ForeignKey(Mechanic, on_delete=models.CASCADE, related_name="absences")
    start_at = models.DateTimeField("início")
    end_at = models.DateTimeField("fim")
    reason = models.CharField("motivo", max_length=200, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "ausência"
        verbose_name_plural = "ausências"
        ordering = ["-start_at"]
        indexes = [models.Index(fields=["mechanic", "start_at"])]
        constraints = [
            models.CheckConstraint(
                condition=Q(end_at__gt=F("start_at")), name="mechanics_absence_end_after_start"
            ),
        ]
