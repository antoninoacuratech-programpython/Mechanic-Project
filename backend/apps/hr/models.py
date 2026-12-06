"""Remuneração dos colaboradores (salário base e comissão), com histórico.

Cada alteração é um registo novo com data de início; os registos não se
editam nem apagam. A condição em vigor numa data é o último registo com
`valid_from` até essa data.
"""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from apps.core.models import BaseModel
from apps.mechanics.models import Mechanic


class Compensation(BaseModel):
    """Condição de remuneração de um utilizador ou de um mecânico sem acesso à aplicação."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="compensations",
        verbose_name="utilizador",
    )
    mechanic = models.ForeignKey(
        Mechanic,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="compensations",
        verbose_name="mecânico",
    )
    base_salary = models.DecimalField(
        "salário base (Kz/mês)", max_digits=14, decimal_places=2, validators=[MinValueValidator(0)]
    )
    # Percentagem sobre a mão-de-obra (sem IVA) das OS entregues em que trabalhou.
    commission_rate = models.DecimalField(
        "comissão (%)",
        max_digits=5,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0), MaxValueValidator(100)],
    )
    valid_from = models.DateField("em vigor desde")
    notes = models.CharField("notas", max_length=255, blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "remuneração"
        verbose_name_plural = "remunerações"
        ordering = ["-valid_from", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=(Q(user__isnull=False, mechanic__isnull=True))
                | (Q(user__isnull=True, mechanic__isnull=False)),
                name="hr_comp_user_xor_mechanic",
            ),
            models.UniqueConstraint(
                fields=["user", "valid_from"],
                condition=Q(user__isnull=False),
                name="hr_comp_user_unique_date",
            ),
            models.UniqueConstraint(
                fields=["mechanic", "valid_from"],
                condition=Q(mechanic__isnull=False),
                name="hr_comp_mechanic_unique_date",
            ),
        ]
