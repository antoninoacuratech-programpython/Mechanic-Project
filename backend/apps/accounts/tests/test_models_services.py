import pytest
from django.contrib.auth import authenticate, get_user_model
from django.db import IntegrityError, transaction

from apps.accounts import services
from apps.accounts.models import Membership, Role, User
from apps.core.exceptions import DomainError
from apps.tenants.tests.factories import TenantFactory

from .factories import UserFactory

pytestmark = pytest.mark.django_db


# --- Utilizador ----------------------------------------------------------------


def test_custom_user_model_is_active():
    assert get_user_model() is User


def test_user_uses_uuid_and_lowercase_email():
    user = services.create_user(email="  Ana.Silva@Exemplo.AO ", password="x" * 12)

    assert user.email == "ana.silva@exemplo.ao"
    assert len(str(user.id)) == 36
    assert user.token_version == 0
    assert not user.is_platform_admin


def test_login_is_case_insensitive():
    services.create_user(email="ana@exemplo.ao", password="palavra-passe-segura")

    user = authenticate(username="ANA@Exemplo.ao", password="palavra-passe-segura")

    assert user is not None
    assert user.email == "ana@exemplo.ao"


def test_duplicate_email_rejected_by_service():
    services.create_user(email="ana@exemplo.ao")

    with pytest.raises(DomainError) as exc:
        services.create_user(email="ANA@exemplo.ao")

    assert exc.value.get_codes() == "USER_EMAIL_EXISTS"


def test_case_variant_email_blocked_by_database_constraint():
    UserFactory(email="ana@exemplo.ao")

    # Contorna o manager de propósito: a constraint da BD é a última barreira.
    with pytest.raises(IntegrityError):
        User.objects.bulk_create([User(email="ANA@exemplo.ao")])


def test_user_without_password_cannot_log_in():
    user = services.create_user(email="convidado@exemplo.ao")

    assert not user.has_usable_password()


def test_superuser_is_platform_admin():
    admin = User.objects.create_superuser(email="root@mecanicapro.ao", password="x" * 12)

    assert admin.is_platform_admin and admin.is_staff and admin.is_superuser


# --- Membership (ADR-0005) -----------------------------------------------------


def test_add_membership_defaults_company_wide_for_owner():
    tenant, user = TenantFactory(), UserFactory()

    membership = services.add_membership(tenant=tenant, user=user, role=Role.OWNER)

    assert membership.tenant == tenant
    assert membership.all_workshops is True
    assert membership.is_staff_role


def test_add_membership_mechanic_is_workshop_scoped_by_default():
    membership = services.add_membership(
        tenant=TenantFactory(), user=UserFactory(), role=Role.MECHANIC
    )

    assert membership.all_workshops is False


def test_staff_user_cannot_join_second_company():
    user = UserFactory()
    services.add_membership(tenant=TenantFactory(), user=user, role=Role.MANAGER)

    with pytest.raises(DomainError) as exc:
        services.add_membership(tenant=TenantFactory(), user=user, role=Role.MECHANIC)

    assert exc.value.get_codes() == "STAFF_MEMBERSHIP_EXISTS"


def test_customer_can_belong_to_several_companies():
    user = UserFactory()

    services.add_membership(tenant=TenantFactory(), user=user, role=Role.CUSTOMER)
    services.add_membership(tenant=TenantFactory(), user=user, role=Role.CUSTOMER)

    assert user.memberships.count() == 2


def test_staff_and_customer_memberships_can_coexist():
    user = UserFactory()

    services.add_membership(tenant=TenantFactory(), user=user, role=Role.RECEPTIONIST)
    services.add_membership(tenant=TenantFactory(), user=user, role=Role.CUSTOMER)

    assert user.memberships.count() == 2


def test_same_company_twice_is_rejected():
    tenant, user = TenantFactory(), UserFactory()
    services.add_membership(tenant=tenant, user=user, role=Role.CUSTOMER)

    with pytest.raises(DomainError) as exc:
        services.add_membership(tenant=tenant, user=user, role=Role.CUSTOMER)

    assert exc.value.get_codes() == "MEMBERSHIP_EXISTS"


def test_platform_admin_cannot_have_membership():
    admin = User.objects.create_superuser(email="root@mecanicapro.ao", password="x" * 12)

    with pytest.raises(DomainError) as exc:
        services.add_membership(tenant=TenantFactory(), user=admin, role=Role.OWNER)

    assert exc.value.get_codes() == "PLATFORM_ADMIN_MEMBERSHIP"


def test_invalid_role_is_rejected():
    with pytest.raises(DomainError) as exc:
        services.add_membership(tenant=TenantFactory(), user=UserFactory(), role="DEUS")

    assert exc.value.get_codes() == "INVALID_ROLE"


def test_database_blocks_second_active_staff_membership():
    """A constraint parcial protege contra corridas que escapem ao service."""
    user = UserFactory()
    Membership.objects.create(tenant=TenantFactory(), user=user, role=Role.MANAGER)

    with pytest.raises(IntegrityError), transaction.atomic():
        Membership.objects.create(tenant=TenantFactory(), user=user, role=Role.FINANCE)


def test_inactive_staff_membership_allows_new_company():
    user = UserFactory()
    old = Membership.objects.create(tenant=TenantFactory(), user=user, role=Role.MANAGER)
    old.is_active = False
    old.save()

    new = services.add_membership(tenant=TenantFactory(), user=user, role=Role.MANAGER)

    assert new.is_active
