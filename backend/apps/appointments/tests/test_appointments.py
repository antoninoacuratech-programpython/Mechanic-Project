"""Agendamentos (Tarefa 3.4): validação, conflitos, estados, calendário e âmbito."""

from datetime import datetime, time, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Role
from apps.appointments.models import Appointment, AppointmentStatus
from apps.customers.tests.factories import CustomerFactory
from apps.mechanics.models import Absence, WorkSchedule
from apps.mechanics.tests.factories import MechanicFactory
from apps.vehicles.tests.factories import VehicleFactory

from .factories import AppointmentFactory

pytestmark = pytest.mark.django_db

LIST = reverse("appointments:appointment-list")
TZ = timezone.get_current_timezone()
# Segunda-feira, 10:00 em Luanda.
MONDAY_10 = datetime(2026, 11, 23, 10, tzinfo=TZ)


def url(appointment, name="detail"):
    return reverse(f"appointments:appointment-{name}", kwargs={"pk": appointment.pk})


def code(response):
    return response.json()["error"]["code"]


@pytest.fixture
def setup(mechanic_user):
    """Cenário coerente; o responsável é o mecânico ligado a `mechanic_user`."""
    customer = CustomerFactory()
    vehicle = VehicleFactory(customer=customer)
    return {"customer": customer, "vehicle": vehicle, "mechanic": mechanic_user.mechanic_profile}


def payload(setup, start=MONDAY_10, hours=1, **extra):
    return {
        "customer": str(setup["customer"].pk),
        "vehicle": str(setup["vehicle"].pk),
        "assigned_mechanic": str(setup["mechanic"].pk),
        "service": "Revisão 10 000 km",
        "start_at": start.isoformat(),
        "end_at": (start + timedelta(hours=hours)).isoformat(),
        **extra,
    }


# --- Criação e validação --------------------------------------------------------------


def test_receptionist_creates_appointment(as_role, setup):
    response = as_role(Role.RECEPTIONIST).post(LIST, payload(setup), format="json")

    assert response.status_code == 201, response.json()
    body = response.json()
    assert body["status"] == "AGENDADO"
    assert body["vehicle"]["plate"] == setup["vehicle"].plate
    assert body["assigned_mechanic"]["full_name"] == setup["mechanic"].full_name
    assert set(body["allowed_transitions"]) == {
        "CONFIRMADO",
        "EM_ATENDIMENTO",
        "CANCELADO",
        "NAO_COMPARECEU",
    }


def test_vehicle_must_belong_to_customer(as_role, setup):
    other_vehicle = VehicleFactory()

    response = as_role(Role.ADMIN).post(
        LIST, payload(setup, vehicle=str(other_vehicle.pk)), format="json"
    )

    assert response.status_code == 400
    assert "vehicle" in response.json()["error"]["fields"]


def test_inactive_mechanic_is_refused(as_role, setup):
    inactive = MechanicFactory(is_active=False)

    response = as_role(Role.ADMIN).post(
        LIST, payload(setup, assigned_mechanic=str(inactive.pk)), format="json"
    )

    assert response.status_code == 409
    assert code(response) == "MECHANIC_INACTIVE"


def test_end_must_be_after_start(as_role, setup):
    response = as_role(Role.ADMIN).post(LIST, payload(setup, hours=-1), format="json")

    assert response.status_code == 400


def test_inactive_customer_is_refused(as_role, setup):
    setup["customer"].is_active = False
    setup["customer"].save()

    response = as_role(Role.ADMIN).post(LIST, payload(setup), format="json")

    assert response.status_code == 409
    assert code(response) == "CUSTOMER_INACTIVE"


def test_mechanic_cannot_create(as_role, setup):
    assert as_role(Role.MECHANIC).post(LIST, payload(setup), format="json").status_code == 403


# --- Conflitos (RF-APP-04) ----------------------------------------------------------


def test_overlap_warns_and_can_be_confirmed(as_role, setup):
    client = as_role(Role.RECEPTIONIST)
    client.post(LIST, payload(setup), format="json")

    warned = client.post(
        LIST, payload(setup, start=MONDAY_10 + timedelta(minutes=30)), format="json"
    )
    confirmed = client.post(
        LIST,
        payload(setup, start=MONDAY_10 + timedelta(minutes=30), confirm_conflicts=True),
        format="json",
    )

    assert warned.status_code == 409
    assert code(warned) == "APPOINTMENT_CONFLICTS"
    assert warned.json()["error"]["details"]["conflicts"][0]["type"] == "OVERLAP"
    assert confirmed.status_code == 201


def test_back_to_back_and_cancelled_do_not_conflict(as_role, setup):
    client = as_role(Role.ADMIN)
    first = client.post(LIST, payload(setup), format="json").json()
    client.post(url(Appointment(pk=first["id"]), "transition"), {"to": "CANCELADO", "reason": "x"})

    same_slot = client.post(LIST, payload(setup), format="json")
    next_slot = client.post(
        LIST, payload(setup, start=MONDAY_10 + timedelta(hours=1)), format="json"
    )

    assert same_slot.status_code == 201
    assert next_slot.status_code == 201


def test_absence_and_outside_schedule_are_reported(as_role, setup):
    mechanic = setup["mechanic"]
    WorkSchedule.objects.create(mechanic=mechanic, weekday=0, start_time=time(8), end_time=time(12))
    Absence.objects.create(
        mechanic=mechanic, start_at=MONDAY_10, end_at=MONDAY_10 + timedelta(hours=1)
    )

    response = as_role(Role.ADMIN).post(LIST, payload(setup, hours=3), format="json")

    types = {c["type"] for c in response.json()["error"]["details"]["conflicts"]}
    assert types == {"ABSENCE", "OUTSIDE_SCHEDULE"}


def test_without_mechanic_there_are_no_conflict_checks(as_role, setup):
    client = as_role(Role.ADMIN)
    client.post(LIST, payload(setup, assigned_mechanic=None), format="json")

    response = client.post(LIST, payload(setup, assigned_mechanic=None), format="json")

    assert response.status_code == 201


# --- Estados (§5.3) -----------------------------------------------------------------


def test_happy_path_transitions(as_role, setup):
    appointment = AppointmentFactory(**setup_for(setup))
    admin = as_role(Role.ADMIN)

    for to in ("CONFIRMADO", "EM_ATENDIMENTO", "CONCLUIDO"):
        response = admin.post(url(appointment, "transition"), {"to": to}, format="json")
        assert response.status_code == 200, response.json()

    assert response.json()["allowed_transitions"] == []


def test_invalid_transition_is_refused(as_role, setup):
    appointment = AppointmentFactory(**setup_for(setup))

    response = as_role(Role.ADMIN).post(url(appointment, "transition"), {"to": "CONCLUIDO"})

    assert response.status_code == 409
    assert code(response) == "INVALID_TRANSITION"


def test_cancel_requires_reason_and_permission(as_role, setup):
    appointment = AppointmentFactory(**setup_for(setup))

    by_mechanic = as_role(Role.MECHANIC).post(
        url(appointment, "transition"), {"to": "CANCELADO", "reason": "Cliente pediu"}
    )
    no_reason = as_role(Role.RECEPTIONIST).post(url(appointment, "transition"), {"to": "CANCELADO"})
    ok = as_role(Role.RECEPTIONIST).post(
        url(appointment, "transition"), {"to": "CANCELADO", "reason": "Cliente pediu"}
    )

    assert by_mechanic.status_code == 403
    assert no_reason.status_code == 400
    assert ok.status_code == 200
    assert ok.json()["cancel_reason"] == "Cliente pediu"


def test_no_show_only_after_start(as_role, setup):
    future = AppointmentFactory(
        **setup_for(setup),
        start_at=timezone.now() + timedelta(hours=2),
        end_at=timezone.now() + timedelta(hours=3),
    )
    past = AppointmentFactory(
        **setup_for(setup),
        start_at=timezone.now() - timedelta(hours=2),
        end_at=timezone.now() - timedelta(hours=1),
    )
    client = as_role(Role.ADMIN)

    early = client.post(url(future, "transition"), {"to": "NAO_COMPARECEU"})
    late = client.post(url(past, "transition"), {"to": "NAO_COMPARECEU"})

    assert early.status_code == 409 and code(early) == "APPOINTMENT_NOT_STARTED"
    assert late.status_code == 200


def test_started_appointment_cannot_be_edited(as_role, setup):
    appointment = AppointmentFactory(**setup_for(setup), status=AppointmentStatus.EM_ATENDIMENTO)

    response = as_role(Role.ADMIN).patch(url(appointment), {"notes": "x"}, format="json")

    assert response.status_code == 409
    assert code(response) == "APPOINTMENT_LOCKED"


def test_reschedule_rechecks_conflicts(as_role, setup):
    AppointmentFactory(
        **setup_for(setup),
        start_at=MONDAY_10,
        end_at=MONDAY_10 + timedelta(hours=1),
    )
    other = AppointmentFactory(
        **setup_for(setup),
        start_at=MONDAY_10 + timedelta(hours=2),
        end_at=MONDAY_10 + timedelta(hours=3),
    )
    client = as_role(Role.ADMIN)

    notes_only = client.patch(url(other), {"notes": "Trazer livrete"}, format="json")
    moved = client.patch(
        url(other),
        {"start_at": MONDAY_10.isoformat(), "end_at": (MONDAY_10 + timedelta(hours=1)).isoformat()},
        format="json",
    )

    assert notes_only.status_code == 200
    assert moved.status_code == 409 and code(moved) == "APPOINTMENT_CONFLICTS"


# --- Calendário e âmbito ------------------------------------------------------------


def test_calendar_range_filter(as_role, setup):
    inside = AppointmentFactory(
        **setup_for(setup),
        start_at=MONDAY_10,
        end_at=MONDAY_10 + timedelta(hours=1),
    )
    AppointmentFactory(
        **setup_for(setup),
        start_at=MONDAY_10 + timedelta(days=10),
        end_at=MONDAY_10 + timedelta(days=10, hours=1),
    )
    params = {
        "start_from": MONDAY_10.replace(hour=0).isoformat(),
        "start_to": (MONDAY_10.replace(hour=0) + timedelta(days=7)).isoformat(),
    }

    response = as_role(Role.ADMIN).get(LIST, params)
    too_long = as_role(Role.ADMIN).get(
        LIST, {**params, "start_to": (MONDAY_10 + timedelta(days=90)).isoformat()}
    )

    assert [a["id"] for a in response.json()["results"]] == [str(inside.pk)]
    assert too_long.status_code == 400


def test_mechanic_only_sees_own_appointments(as_role, setup):
    mine = AppointmentFactory(**setup_for(setup))
    unassigned = AppointmentFactory(**{**setup_for(setup), "assigned_mechanic": None})
    someone_else = AppointmentFactory(assigned_mechanic=MechanicFactory())
    mechanic_client = as_role(Role.MECHANIC)

    mechanic_ids = {a["id"] for a in mechanic_client.get(LIST).json()["results"]}
    admin_ids = {a["id"] for a in as_role(Role.ADMIN).get(LIST).json()["results"]}

    assert mechanic_ids == {str(mine.pk)}
    assert admin_ids == {str(mine.pk), str(unassigned.pk), str(someone_else.pk)}
    assert mechanic_client.get(url(someone_else)).status_code == 404


def setup_for(setup):
    """Campos coerentes para AppointmentFactory a partir do cenário."""
    return {
        "customer": setup["customer"],
        "vehicle": setup["vehicle"],
        "assigned_mechanic": setup["mechanic"],
    }
