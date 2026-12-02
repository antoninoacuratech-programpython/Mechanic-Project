"""Mecânicos (Tarefa 3.3): perfil, especialidades, horário e ausências."""

from datetime import UTC, datetime, time, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Role
from apps.accounts.tests.factories import UserFactory
from apps.mechanics import selectors
from apps.mechanics.models import DEFAULT_SPECIALTIES, Specialty, WorkSchedule
from apps.mechanics.services import ensure_default_specialties
from apps.mechanics.signals import create_default_specialties

from .factories import AbsenceFactory, MechanicFactory

pytestmark = pytest.mark.django_db

LIST = reverse("mechanics:mechanic-list")
ABSENCES = reverse("mechanics:absence-list")
SPECIALTIES = reverse("mechanics:specialty-list")
CANDIDATES = reverse("mechanics:mechanic-candidates")


def url(mechanic, name="detail"):
    return reverse(f"mechanics:mechanic-{name}", kwargs={"pk": mechanic.pk})


def code(response):
    return response.json()["error"]["code"]


@pytest.fixture
def specialties():
    ensure_default_specialties()


# --- Especialidades ------------------------------------------------------------------


def test_default_specialties_are_created_once():
    Specialty.objects.all().delete()

    create_default_specialties(sender=None)
    Specialty.objects.filter(name="Motor").update(name="Motores")
    create_default_specialties(sender=None)

    names = set(Specialty.objects.values_list("name", flat=True))
    assert names == (set(DEFAULT_SPECIALTIES) - {"Motor"}) | {"Motores"}


def test_specialty_name_is_unique_ignoring_case(as_role, specialties):
    response = as_role(Role.ADMIN).post(SPECIALTIES, {"name": "motor"}, format="json")

    assert response.status_code == 409
    assert code(response) == "SPECIALTY_EXISTS"


def test_only_admin_creates_specialties(as_role):
    assert as_role(Role.RECEPTIONIST).post(SPECIALTIES, {"name": "GPL"}).status_code == 403
    assert as_role(Role.MECHANIC).post(SPECIALTIES, {"name": "GPL"}).status_code == 403
    assert as_role(Role.ADMIN).post(SPECIALTIES, {"name": "GPL"}).status_code == 201


# --- Registo e permissões -------------------------------------------------------------


def test_register_mechanic_with_specialties(as_role, specialties):
    motor = Specialty.objects.get(name="Motor")
    payload = {
        "full_name": "  Paulo Neto ",
        "phone": "923 777 888",
        "employee_code": "m-01",
        "hourly_cost": "2500.00",
        "specialties": [{"specialty": str(motor.pk), "level": "SENIOR"}],
    }

    response = as_role(Role.ADMIN).post(LIST, payload, format="json")

    assert response.status_code == 201, response.json()
    body = response.json()
    assert body["full_name"] == "Paulo Neto"
    assert body["phone"] == "+244923777888"
    assert body["employee_code"] == "M-01"
    assert body["hourly_cost"] == "2500.00"
    assert body["skills"][0]["specialty"]["name"] == "Motor"
    assert body["skills"][0]["level_label"] == "Sénior"


def test_hourly_cost_visible_only_with_cost_permission(as_role):
    mechanic = MechanicFactory(hourly_cost=3000)

    assert "hourly_cost" not in as_role(Role.RECEPTIONIST).get(url(mechanic)).json()
    assert "hourly_cost" not in as_role(Role.MECHANIC).get(url(mechanic)).json()
    assert as_role(Role.ADMIN).get(url(mechanic)).json()["hourly_cost"] == "3000.00"


def test_mechanic_role_can_view_but_not_manage(as_role):
    client = as_role(Role.MECHANIC)

    assert client.get(LIST).status_code == 200
    assert client.post(LIST, {"full_name": "X"}, format="json").status_code == 403


def test_deactivation_requires_admin(as_role):
    mechanic = MechanicFactory()

    assert as_role(Role.RECEPTIONIST).post(url(mechanic, "deactivate")).status_code == 403
    response = as_role(Role.ADMIN).post(url(mechanic, "deactivate"))

    assert response.status_code == 200
    assert response.json()["is_active"] is False


def test_duplicate_employee_code_is_rejected(as_role):
    MechanicFactory(employee_code="M-01")
    payload = {"full_name": "Outro", "employee_code": "m-01"}

    response = as_role(Role.ADMIN).post(LIST, payload, format="json")

    assert response.status_code == 409
    assert code(response) == "MECHANIC_CODE_EXISTS"


# --- Ligação a utilizador -----------------------------------------------------------


def test_link_user_rules(as_role, mechanic_user):
    admin = as_role(Role.ADMIN)
    mechanic_account = UserFactory(role=Role.MECHANIC)
    receptionist = UserFactory(role=Role.RECEPTIONIST)
    inactive = UserFactory(role=Role.MECHANIC, is_active=False)
    base = {"full_name": "Com conta"}

    candidates = {c["user_id"] for c in admin.get(CANDIDATES).json()}
    linked = admin.post(LIST, {**base, "user": str(mechanic_account.pk)}, format="json")
    again = admin.post(LIST, {**base, "user": str(mechanic_account.pk)}, format="json")
    wrong_role = admin.post(LIST, {**base, "user": str(receptionist.pk)}, format="json")
    not_active = admin.post(LIST, {**base, "user": str(inactive.pk)}, format="json")

    assert str(mechanic_account.pk) in candidates
    assert str(mechanic_user.pk) not in candidates  # já tem ficha
    assert str(receptionist.pk) not in candidates
    assert str(inactive.pk) not in candidates
    assert linked.status_code == 201
    assert linked.json()["user"]["email"] == mechanic_account.email
    assert again.status_code == 409 and code(again) == "MECHANIC_USER_LINKED"
    assert wrong_role.status_code == 400
    assert not_active.status_code == 400
    after = {c["user_id"] for c in admin.get(CANDIDATES).json()}
    assert str(mechanic_account.pk) not in after


def test_candidates_require_manage_permission(as_role):
    assert as_role(Role.RECEPTIONIST).get(CANDIDATES).status_code == 403


def test_mechanic_for_user(mechanic_user, receptionist_user):
    mechanic = selectors.mechanic_for_user(mechanic_user)

    assert mechanic is not None and mechanic.user_id == mechanic_user.pk
    assert selectors.mechanic_for_user(receptionist_user) is None
    assert selectors.mechanic_for_user(None) is None
    mechanic.is_active = False
    mechanic.save()
    assert selectors.mechanic_for_user(mechanic_user) is None


# --- Horário ----------------------------------------------------------------------


def test_set_and_read_weekly_schedule(as_role):
    mechanic = MechanicFactory()
    slots = [
        {"weekday": 0, "start_time": "13:00", "end_time": "17:00"},
        {"weekday": 0, "start_time": "08:00", "end_time": "12:00"},
        {"weekday": 5, "start_time": "08:00", "end_time": "13:00"},
    ]

    put = as_role(Role.ADMIN).put(url(mechanic, "schedule"), {"slots": slots}, format="json")
    get = as_role(Role.MECHANIC).get(url(mechanic, "schedule"))

    assert put.status_code == 200, put.json()
    assert [(s["weekday"], s["start_time"]) for s in get.json()] == [
        (0, "08:00:00"),
        (0, "13:00:00"),
        (5, "08:00:00"),
    ]
    assert get.json()[2]["weekday_label"] == "Sábado"


@pytest.mark.parametrize(
    ("slots", "expected"),
    [
        (
            [
                {"weekday": 1, "start_time": "08:00", "end_time": "12:00"},
                {"weekday": 1, "start_time": "11:00", "end_time": "15:00"},
            ],
            "SCHEDULE_OVERLAP",
        ),
        ([{"weekday": 1, "start_time": "12:00", "end_time": "08:00"}], "SCHEDULE_INVALID"),
    ],
)
def test_invalid_schedule_keeps_previous(as_role, slots, expected):
    mechanic = MechanicFactory()
    WorkSchedule.objects.create(mechanic=mechanic, weekday=0, start_time=time(8), end_time=time(17))

    response = as_role(Role.ADMIN).put(url(mechanic, "schedule"), {"slots": slots}, format="json")

    assert response.status_code == 400
    assert code(response) == expected
    assert mechanic.schedule.count() == 1


def test_mechanic_role_cannot_change_schedule(as_role):
    mechanic = MechanicFactory()

    response = as_role(Role.MECHANIC).put(url(mechanic, "schedule"), {"slots": []}, format="json")

    assert response.status_code == 403


# --- Ausências -------------------------------------------------------------------


def _absence(mechanic, start, hours=8, reason="Consulta médica"):
    return {
        "mechanic": str(mechanic.pk),
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=hours)).isoformat(),
        "reason": reason,
    }


def test_absences_reject_overlaps_and_inactive_mechanics(as_role):
    mechanic = MechanicFactory()
    inactive = MechanicFactory(is_active=False)
    admin = as_role(Role.ADMIN)
    start = datetime(2026, 12, 1, 8, tzinfo=UTC)

    first = admin.post(ABSENCES, _absence(mechanic, start), format="json")
    overlap = admin.post(ABSENCES, _absence(mechanic, start + timedelta(hours=4)), format="json")
    after = admin.post(ABSENCES, _absence(mechanic, start + timedelta(hours=8)), format="json")
    on_inactive = admin.post(ABSENCES, _absence(inactive, start), format="json")

    assert first.status_code == 201, first.json()
    assert overlap.status_code == 409 and code(overlap) == "ABSENCE_OVERLAP"
    assert after.status_code == 201  # encosta, não sobrepõe
    assert on_inactive.status_code == 409 and code(on_inactive) == "MECHANIC_INACTIVE"


def test_absence_requires_absences_permission(as_role):
    response = as_role(Role.RECEPTIONIST).post(
        ABSENCES, _absence(MechanicFactory(), timezone.now()), format="json"
    )

    assert response.status_code == 403


def test_remove_absence(as_role):
    absence = AbsenceFactory()
    detail = reverse("mechanics:absence-detail", kwargs={"pk": absence.pk})

    assert as_role(Role.MECHANIC).delete(detail).status_code == 403
    assert as_role(Role.ADMIN).delete(detail).status_code == 204


# --- Disponibilidade (usada pelos agendamentos) ---------------------------------------


def test_availability_combines_schedule_and_absences():
    mechanic = MechanicFactory()
    tz = timezone.get_current_timezone()
    monday_9 = datetime(2026, 11, 23, 9, tzinfo=tz)  # segunda-feira, hora local

    assert selectors.is_available(mechanic, monday_9, monday_9 + timedelta(hours=1))  # sem horário

    WorkSchedule.objects.create(mechanic=mechanic, weekday=0, start_time=time(8), end_time=time(12))
    assert selectors.is_available(mechanic, monday_9, monday_9 + timedelta(hours=2))
    assert not selectors.is_available(mechanic, monday_9, monday_9 + timedelta(hours=4))
    assert not selectors.is_available(
        mechanic, monday_9 + timedelta(days=1), monday_9 + timedelta(days=1, hours=1)
    )

    AbsenceFactory(mechanic=mechanic, start_at=monday_9, end_at=monday_9 + timedelta(hours=1))
    assert not selectors.is_available(mechanic, monday_9, monday_9 + timedelta(minutes=30))
