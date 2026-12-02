"""Diagnósticos (Tarefa 3.5): recepção, checklist, conclusão, fotografias, âmbito."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from apps.accounts import services as account_services
from apps.accounts.models import Role
from apps.accounts.tests.factories import UserFactory
from apps.appointments.models import AppointmentStatus
from apps.appointments.tests.factories import AppointmentFactory
from apps.customers.tests.factories import CustomerFactory
from apps.diagnostics.models import DiagnosticStatus, InspectionTemplate
from apps.mechanics.tests.factories import MechanicFactory
from apps.subscriptions.services import get_subscription
from apps.tenants.tests.factories import TenantFactory
from apps.vehicles.models import MileageReading
from apps.vehicles.tests.factories import VehicleFactory
from apps.workshops.models import WorkshopAccess
from apps.workshops.tests.factories import WorkshopFactory

from .factories import DiagnosticFactory, DiagnosticPhotoFactory

pytestmark = pytest.mark.django_db

LIST = reverse("diagnostics:diagnostic-list")
JPEG = b"\xff\xd8\xff\xe0" + b"0" * 200
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 200


def url(diagnostic, name="detail"):
    return reverse(f"diagnostics:diagnostic-{name}", kwargs={"pk": diagnostic.pk})


def photo_url(photo, name="detail"):
    return reverse(f"diagnostics:photo-{name}", kwargs={"pk": photo.pk})


def code(response):
    return response.json()["error"]["code"]


@pytest.fixture(autouse=True)
def media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path


@pytest.fixture
def company():
    return TenantFactory()


@pytest.fixture
def setup(company):
    workshop = WorkshopFactory(tenant=company)
    customer = CustomerFactory(tenant=company)
    vehicle = VehicleFactory(tenant=company, customer=customer, current_mileage=40_000)
    mechanic = MechanicFactory(tenant=company, workshop=workshop)
    return {"workshop": workshop, "customer": customer, "vehicle": vehicle, "mechanic": mechanic}


@pytest.fixture
def as_role(company, client_for):
    def make(role, workshops=None, user=None):
        membership = account_services.add_membership(
            tenant=company, user=user or UserFactory(), role=role, all_workshops=workshops is None
        )
        for item in workshops or []:
            WorkshopAccess.objects.create(tenant=company, membership=membership, workshop=item)
        return client_for(membership.user, membership)

    return make


def payload(setup, **extra):
    return {
        "workshop": str(setup["workshop"].pk),
        "customer": str(setup["customer"].pk),
        "vehicle": str(setup["vehicle"].pk),
        "mileage_in": 41_250,
        "customer_complaint": "Barulho ao travar e volante a vibrar",
        "symptoms": ["Chiadeira nos travões", "Vibração a 80 km/h"],
        **extra,
    }


# --- Abertura ----------------------------------------------------------------------


def test_new_company_has_default_checklist(company):
    template = InspectionTemplate.objects.get(tenant=company)
    assert template.name == "Inspecção geral"
    assert template.items.count() == 15


def test_open_diagnostic_records_mileage_and_symptoms(as_role, setup):
    response = as_role(Role.RECEPTIONIST).post(LIST, payload(setup))

    assert response.status_code == 201, response.json()
    body = response.json()
    assert body["status"] == "EM_CURSO"
    assert body["symptoms"] == ["Chiadeira nos travões", "Vibração a 80 km/h"]
    assert body["template"]["name"] == "Inspecção geral"
    setup["vehicle"].refresh_from_db()
    assert setup["vehicle"].current_mileage == 41_250
    reading = MileageReading.objects.get(vehicle=setup["vehicle"], value=41_250)
    assert reading.source == "DIAGNOSTIC"
    assert str(reading.source_id) == body["id"]


def test_lower_mileage_requires_reason(as_role, setup):
    client = as_role(Role.OWNER)

    refused = client.post(LIST, payload(setup, mileage_in=39_000))
    accepted = client.post(
        LIST, payload(setup, mileage_in=39_000, mileage_override_reason="Painel substituído")
    )

    assert refused.status_code == 409 and code(refused) == "MILEAGE_DECREASE_REQUIRES_REASON"
    assert accepted.status_code == 201


def test_vehicle_must_belong_to_customer(as_role, company, setup):
    response = as_role(Role.OWNER).post(
        LIST, payload(setup, vehicle=str(VehicleFactory(tenant=company).pk))
    )

    assert response.status_code == 400
    assert "vehicle" in response.json()["error"]["fields"]


def test_from_appointment_fills_data_and_starts_service(as_role, company, setup):
    appointment = AppointmentFactory(
        tenant=company,
        workshop=setup["workshop"],
        customer=setup["customer"],
        vehicle=setup["vehicle"],
        assigned_mechanic=setup["mechanic"],
        status=AppointmentStatus.CONFIRMADO,
    )
    client = as_role(Role.RECEPTIONIST)
    body = {
        "appointment": str(appointment.pk),
        "mileage_in": 41_000,
        "customer_complaint": "Revisão marcada",
    }

    first = client.post(LIST, body)
    second = client.post(LIST, body)

    assert first.status_code == 201, first.json()
    assert first.json()["vehicle"]["id"] == str(setup["vehicle"].pk)
    assert first.json()["performed_by"]["id"] == str(setup["mechanic"].pk)
    appointment.refresh_from_db()
    assert appointment.status == AppointmentStatus.EM_ATENDIMENTO
    assert second.status_code == 409 and code(second) == "APPOINTMENT_ALREADY_DIAGNOSED"


def test_mechanic_opens_in_own_name_and_needs_profile(as_role, company, setup):
    user = UserFactory()
    setup["mechanic"].user = user
    setup["mechanic"].save()
    own = as_role(Role.MECHANIC, user=user)
    without_profile = as_role(Role.MECHANIC)

    response = own.post(LIST, payload(setup))
    refused = without_profile.post(LIST, payload(setup))

    assert response.status_code == 201
    assert response.json()["performed_by"]["id"] == str(setup["mechanic"].pk)
    assert refused.status_code == 409 and code(refused) == "MECHANIC_PROFILE_REQUIRED"


def test_finance_has_no_access(as_role):
    assert as_role(Role.FINANCE).get(LIST).status_code == 403


# --- Preenchimento e conclusão -----------------------------------------------------


def test_fill_checklist_findings_and_conclude(as_role, company, setup):
    diagnostic = DiagnosticFactory(
        tenant=company,
        workshop=setup["workshop"],
        customer=setup["customer"],
        vehicle=setup["vehicle"],
        template=InspectionTemplate.objects.get(tenant=company),
    )
    items = list(diagnostic.template.items.all()[:2])
    client = as_role(Role.WORKSHOP_CHIEF)

    early = client.post(url(diagnostic, "conclude"))
    patched = client.patch(
        url(diagnostic),
        {
            "results": [
                {"item": str(items[0].pk), "condition": "URGENTE", "note": "Pastilhas no metal"},
                {"item": str(items[1].pk), "condition": "BOM"},
            ],
            "findings": [
                {"description": "Pastilhas dianteiras gastas", "severity": "CRITICA"},
                {
                    "description": "Trocar pneus traseiros em 3 meses",
                    "severity": "MEDIA",
                    "is_future_recommendation": True,
                },
            ],
            "technical_diagnosis": "Sistema de travagem dianteiro com desgaste total.",
            "recommendations": "Substituir pastilhas e discos dianteiros.",
        },
    )
    concluded = client.post(url(diagnostic, "conclude"))
    locked = client.patch(url(diagnostic), {"recommendations": "x"})

    assert early.status_code == 400  # sem diagnóstico técnico
    assert patched.status_code == 200, patched.json()
    assert patched.json()["results"][0]["condition"] == "URGENTE"
    assert patched.json()["findings"][1]["is_future_recommendation"] is True
    assert concluded.json()["status"] == "CONCLUIDO"
    assert locked.status_code == 409 and code(locked) == "DIAGNOSTIC_LOCKED"


def test_results_only_accept_items_of_its_checklist(as_role, company, setup):
    diagnostic = DiagnosticFactory(
        tenant=company, template=InspectionTemplate.objects.get(tenant=company)
    )
    other = InspectionTemplate.objects.create(tenant=company, name="Outra")
    foreign_item = other.items.create(tenant=company, group="X", label="Y")

    response = as_role(Role.OWNER).patch(
        url(diagnostic), {"results": [{"item": str(foreign_item.pk), "condition": "BOM"}]}
    )

    assert response.status_code == 400


def test_reopen_only_for_management_and_chief(as_role, company):
    diagnostic = DiagnosticFactory(tenant=company, status=DiagnosticStatus.CONCLUIDO)

    assert as_role(Role.RECEPTIONIST).post(url(diagnostic, "reopen")).status_code == 403
    assert as_role(Role.WORKSHOP_CHIEF).post(url(diagnostic, "reopen")).status_code == 200


# --- Fotografias -------------------------------------------------------------------


def test_upload_view_and_remove_photo(as_role, company):
    diagnostic = DiagnosticFactory(tenant=company)
    client = as_role(Role.OWNER)
    upload = SimpleUploadedFile("travoes.jpg", JPEG, content_type="image/jpeg")

    created = client.post(
        url(diagnostic, "photos"), {"file": upload, "caption": "Disco"}, format="multipart"
    )
    photo_id = created.json()["id"]
    content = client.get(reverse("diagnostics:photo-content", kwargs={"pk": photo_id}))

    assert created.status_code == 201, created.json()
    assert created.json()["content_type"] == "image/jpeg"
    assert content.status_code == 200
    assert content["Content-Type"] == "image/jpeg"
    assert b"".join(content.streaming_content) == JPEG
    content.close()
    removed = client.delete(reverse("diagnostics:photo-detail", kwargs={"pk": photo_id}))
    assert removed.status_code == 204


def test_photo_type_is_checked_by_content_not_name(as_role, company):
    diagnostic = DiagnosticFactory(tenant=company)
    client = as_role(Role.OWNER)
    disguised = SimpleUploadedFile("foto.jpg", b"<script>alert(1)</script>" * 5, "image/jpeg")
    png = SimpleUploadedFile("sem-extensao", PNG, content_type="application/octet-stream")

    refused = client.post(url(diagnostic, "photos"), {"file": disguised}, format="multipart")
    accepted = client.post(url(diagnostic, "photos"), {"file": png}, format="multipart")

    assert refused.status_code == 400
    assert accepted.status_code == 201
    assert accepted.json()["content_type"] == "image/png"


def test_photo_counts_for_plan_storage(as_role, company):
    subscription = get_subscription(company)
    subscription.plan.max_storage_mb = 0
    subscription.plan.save()
    diagnostic = DiagnosticFactory(tenant=company)
    upload = SimpleUploadedFile("a.jpg", JPEG, content_type="image/jpeg")

    response = as_role(Role.OWNER).post(
        url(diagnostic, "photos"), {"file": upload}, format="multipart"
    )

    assert response.status_code == 403 and code(response) == "PLAN_LIMIT_REACHED"


# --- Âmbito ------------------------------------------------------------------------


def test_scope_by_workshop_and_mechanic(as_role, company, setup):
    user = UserFactory()
    setup["mechanic"].user = user
    setup["mechanic"].save()
    mine = DiagnosticFactory(
        tenant=company, workshop=setup["workshop"], performed_by=setup["mechanic"]
    )
    unassigned = DiagnosticFactory(tenant=company, workshop=setup["workshop"])
    elsewhere = DiagnosticFactory(tenant=company)
    hidden_photo = DiagnosticPhotoFactory(tenant=company, diagnostic=elsewhere)
    mechanic = as_role(Role.MECHANIC, user=user)
    chief = as_role(Role.WORKSHOP_CHIEF, workshops=[setup["workshop"]])

    mechanic_ids = {d["id"] for d in mechanic.get(LIST).json()["results"]}
    chief_ids = {d["id"] for d in chief.get(LIST).json()["results"]}

    assert mechanic_ids == {str(mine.pk)}
    assert chief_ids == {str(mine.pk), str(unassigned.pk)}
    assert chief.get(photo_url(hidden_photo, "content")).status_code == 404
