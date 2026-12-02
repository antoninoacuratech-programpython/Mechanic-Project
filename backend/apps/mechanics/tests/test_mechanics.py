"""Mecânicos (Tarefa 3.3): perfil, especialidades, horário, ausências, acesso por oficina."""

from datetime import UTC, datetime, time, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts import services as account_services
from apps.accounts.models import Role
from apps.accounts.tests.factories import UserFactory
from apps.mechanics import selectors
from apps.mechanics.models import DEFAULT_SPECIALTIES, Specialty, WorkSchedule
from apps.tenants.tests.factories import TenantFactory
from apps.workshops.models import WorkshopAccess
from apps.workshops.tests.factories import WorkshopFactory

from .factories import AbsenceFactory, MechanicFactory

pytestmark = pytest.mark.django_db

LIST = reverse("mechanics:mechanic-list")
ABSENCES = reverse("mechanics:absence-list")
SPECIALTIES = reverse("mechanics:specialty-list")


def url(mechanic, name="detail"):
    return reverse(f"mechanics:mechanic-{name}", kwargs={"pk": mechanic.pk})


def code(response):
    return response.json()["error"]["code"]


@pytest.fixture
def company():
    return TenantFactory()


@pytest.fixture
def workshop(company):
    return WorkshopFactory(tenant=company)


@pytest.fixture
def as_role(company, client_for):
    """Cliente autenticado com o perfil dado; `workshops` limita o acesso a essas oficinas."""

    def make(role, workshops=None):
        membership = account_services.add_membership(
            tenant=company, user=UserFactory(), role=role, all_workshops=workshops is None
        )
        for item in workshops or []:
            WorkshopAccess.objects.create(tenant=company, membership=membership, workshop=item)
        return client_for(membership.user, membership)

    return make


# --- Especialidades ------------------------------------------------------------------


def test_new_company_gets_default_specialties(company):
    names = set(Specialty.objects.filter(tenant=company).values_list("name", flat=True))
    assert names == set(DEFAULT_SPECIALTIES)


def test_specialty_name_is_unique_ignoring_case(as_role):
    client = as_role(Role.MANAGER)

    response = client.post(SPECIALTIES, {"name": "motor"}, format="json")

    assert response.status_code == 409
    assert code(response) == "SPECIALTY_EXISTS"


def test_only_management_creates_specialties(as_role):
    assert as_role(Role.WORKSHOP_CHIEF).post(SPECIALTIES, {"name": "GPL"}).status_code == 403
    assert as_role(Role.ADMIN).post(SPECIALTIES, {"name": "GPL"}).status_code == 201


# --- Registo e permissões -------------------------------------------------------------


def test_register_mechanic_with_specialties(as_role, company, workshop):
    motor = Specialty.objects.get(tenant=company, name="Motor")
    payload = {
        "workshop": str(workshop.pk),
        "full_name": "  Paulo Neto ",
        "phone": "923 777 888",
        "employee_code": "m-01",
        "hourly_cost": "2500.00",
        "specialties": [{"specialty": str(motor.pk), "level": "SENIOR"}],
    }

    response = as_role(Role.OWNER).post(LIST, payload, format="json")

    assert response.status_code == 201, response.json()
    body = response.json()
    assert body["full_name"] == "Paulo Neto"
    assert body["phone"] == "+244923777888"
    assert body["employee_code"] == "M-01"
    assert body["hourly_cost"] == "2500.00"
    assert body["skills"][0]["specialty"]["name"] == "Motor"
    assert body["skills"][0]["level_label"] == "Sénior"


def test_hourly_cost_hidden_and_ignored_without_cost_permission(as_role, company, workshop):
    mechanic = MechanicFactory(tenant=company, workshop=workshop, hourly_cost=3000)
    chief = as_role(Role.WORKSHOP_CHIEF)

    detail = chief.get(url(mechanic))
    chief.patch(url(mechanic), {"hourly_cost": "1"}, format="json")

    assert "hourly_cost" not in detail.json()
    mechanic.refresh_from_db()
    assert mechanic.hourly_cost == 3000
    assert as_role(Role.FINANCE).get(url(mechanic)).json()["hourly_cost"] == "3000.00"


def test_mechanic_role_can_view_but_not_manage(as_role, company, workshop):
    client = as_role(Role.MECHANIC)
    payload = {"workshop": str(workshop.pk), "full_name": "X"}

    assert client.get(LIST).status_code == 200
    assert client.post(LIST, payload, format="json").status_code == 403


def test_deactivation_requires_management(as_role, company, workshop):
    mechanic = MechanicFactory(tenant=company, workshop=workshop)

    assert as_role(Role.WORKSHOP_CHIEF).post(url(mechanic, "deactivate")).status_code == 403
    response = as_role(Role.MANAGER).post(url(mechanic, "deactivate"))

    assert response.status_code == 200
    assert response.json()["is_active"] is False


def test_duplicate_employee_code_is_rejected(as_role, company, workshop):
    MechanicFactory(tenant=company, workshop=workshop, employee_code="M-01")
    payload = {"workshop": str(workshop.pk), "full_name": "Outro", "employee_code": "m-01"}

    response = as_role(Role.OWNER).post(LIST, payload, format="json")

    assert response.status_code == 409
    assert code(response) == "MECHANIC_CODE_EXISTS"


# --- Acesso por oficina (RF-WSH-04) ----------------------------------------------------


def test_chief_only_sees_mechanics_of_assigned_workshops(as_role, company):
    mine, other = WorkshopFactory(tenant=company), WorkshopFactory(tenant=company)
    visible = MechanicFactory(tenant=company, workshop=mine)
    hidden = MechanicFactory(tenant=company, workshop=other)
    chief = as_role(Role.WORKSHOP_CHIEF, workshops=[mine])

    ids = {item["id"] for item in chief.get(LIST).json()["results"]}

    assert ids == {str(visible.pk)}
    assert chief.get(url(hidden)).status_code == 404
    assert chief.get(url(hidden, "schedule")).status_code == 404


def test_chief_cannot_register_in_unassigned_workshop(as_role, company):
    mine, other = WorkshopFactory(tenant=company), WorkshopFactory(tenant=company)
    chief = as_role(Role.WORKSHOP_CHIEF, workshops=[mine])

    response = chief.post(LIST, {"workshop": str(other.pk), "full_name": "X"}, format="json")

    assert response.status_code == 400
    assert "workshop" in response.json()["error"]["fields"]


def test_inactive_workshop_is_refused(as_role, company):
    closed = WorkshopFactory(tenant=company, is_active=False)

    response = as_role(Role.OWNER).post(
        LIST, {"workshop": str(closed.pk), "full_name": "X"}, format="json"
    )

    assert response.status_code == 409
    assert code(response) == "WORKSHOP_INACTIVE"


# --- Ligação a utilizador -----------------------------------------------------------


def test_link_user_rules(as_role, company, workshop):
    owner = as_role(Role.OWNER)
    mechanic_member = account_services.add_membership(
        tenant=company, user=UserFactory(), role=Role.MECHANIC
    )
    receptionist = account_services.add_membership(
        tenant=company, user=UserFactory(), role=Role.RECEPTIONIST
    )
    outsider = UserFactory()
    base = {"workshop": str(workshop.pk), "full_name": "Com conta"}

    candidates = {c["user_id"] for c in owner.get(reverse("mechanics:mechanic-candidates")).json()}
    linked = owner.post(LIST, {**base, "user": str(mechanic_member.user_id)}, format="json")
    again = owner.post(LIST, {**base, "user": str(mechanic_member.user_id)}, format="json")
    wrong_role = owner.post(LIST, {**base, "user": str(receptionist.user_id)}, format="json")
    foreign = owner.post(LIST, {**base, "user": str(outsider.pk)}, format="json")

    assert str(mechanic_member.user_id) in candidates
    assert str(receptionist.user_id) not in candidates
    assert linked.status_code == 201
    assert linked.json()["user"]["email"] == mechanic_member.user.email
    assert again.status_code == 409 and code(again) == "MECHANIC_USER_LINKED"
    assert wrong_role.status_code == 400
    assert foreign.status_code == 400
    after = {c["user_id"] for c in owner.get(reverse("mechanics:mechanic-candidates")).json()}
    assert str(mechanic_member.user_id) not in after


# --- Horário ----------------------------------------------------------------------


def test_set_and_read_weekly_schedule(as_role, company, workshop):
    mechanic = MechanicFactory(tenant=company, workshop=workshop)
    chief = as_role(Role.WORKSHOP_CHIEF, workshops=[workshop])
    slots = [
        {"weekday": 0, "start_time": "13:00", "end_time": "17:00"},
        {"weekday": 0, "start_time": "08:00", "end_time": "12:00"},
        {"weekday": 5, "start_time": "08:00", "end_time": "13:00"},
    ]

    put = chief.put(url(mechanic, "schedule"), {"slots": slots}, format="json")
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
def test_invalid_schedule_keeps_previous(as_role, company, workshop, slots, expected):
    mechanic = MechanicFactory(tenant=company, workshop=workshop)
    WorkSchedule.objects.create(
        tenant=company, mechanic=mechanic, weekday=0, start_time=time(8), end_time=time(17)
    )

    response = as_role(Role.OWNER).put(url(mechanic, "schedule"), {"slots": slots}, format="json")

    assert response.status_code == 400
    assert code(response) == expected
    assert mechanic.schedule.count() == 1


def test_mechanic_role_cannot_change_schedule(as_role, company, workshop):
    mechanic = MechanicFactory(tenant=company, workshop=workshop)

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


def test_absences_reject_overlaps_and_inactive_mechanics(as_role, company, workshop):
    mechanic = MechanicFactory(tenant=company, workshop=workshop)
    inactive = MechanicFactory(tenant=company, workshop=workshop, is_active=False)
    chief = as_role(Role.WORKSHOP_CHIEF, workshops=[workshop])
    start = datetime(2026, 12, 1, 8, tzinfo=UTC)

    first = chief.post(ABSENCES, _absence(mechanic, start), format="json")
    overlap = chief.post(ABSENCES, _absence(mechanic, start + timedelta(hours=4)), format="json")
    after = chief.post(ABSENCES, _absence(mechanic, start + timedelta(hours=8)), format="json")
    on_inactive = chief.post(ABSENCES, _absence(inactive, start), format="json")

    assert first.status_code == 201, first.json()
    assert overlap.status_code == 409 and code(overlap) == "ABSENCE_OVERLAP"
    assert after.status_code == 201  # encosta, não sobrepõe
    assert on_inactive.status_code == 409 and code(on_inactive) == "MECHANIC_INACTIVE"


def test_absence_in_unassigned_workshop_is_refused(as_role, company):
    mine, other = WorkshopFactory(tenant=company), WorkshopFactory(tenant=company)
    hidden = MechanicFactory(tenant=company, workshop=other)
    chief = as_role(Role.WORKSHOP_CHIEF, workshops=[mine])

    response = chief.post(ABSENCES, _absence(hidden, timezone.now()), format="json")

    assert response.status_code == 400


def test_remove_absence(as_role, company, workshop):
    absence = AbsenceFactory(tenant=company, mechanic__workshop=workshop)
    detail = reverse("mechanics:absence-detail", kwargs={"pk": absence.pk})

    assert as_role(Role.MECHANIC).delete(detail).status_code == 403
    assert as_role(Role.MANAGER).delete(detail).status_code == 204


# --- Disponibilidade (usada pelos agendamentos) ---------------------------------------


def test_availability_combines_schedule_and_absences(company, workshop):
    mechanic = MechanicFactory(tenant=company, workshop=workshop)
    tz = timezone.get_current_timezone()
    monday_9 = datetime(2026, 11, 23, 9, tzinfo=tz)  # segunda-feira, hora local

    assert selectors.is_available(mechanic, monday_9, monday_9 + timedelta(hours=1))  # sem horário

    WorkSchedule.objects.create(
        tenant=company, mechanic=mechanic, weekday=0, start_time=time(8), end_time=time(12)
    )
    assert selectors.is_available(mechanic, monday_9, monday_9 + timedelta(hours=2))
    assert not selectors.is_available(mechanic, monday_9, monday_9 + timedelta(hours=4))
    assert not selectors.is_available(
        mechanic, monday_9 + timedelta(days=1), monday_9 + timedelta(days=1, hours=1)
    )

    AbsenceFactory(
        tenant=company, mechanic=mechanic, start_at=monday_9, end_at=monday_9 + timedelta(hours=1)
    )
    assert not selectors.is_available(mechanic, monday_9, monday_9 + timedelta(minutes=30))
