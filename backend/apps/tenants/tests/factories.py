import factory


def default_test_plan():
    """Plano sem limites para testes que não tratam de limites de plano."""
    from apps.subscriptions.models import Plan

    plan, _ = Plan.objects.get_or_create(
        code="teste-ilimitado",
        defaults={"name": "Teste ilimitado", "monthly_price": 0, "trial_days": 14},
    )
    return plan


class TenantFactory(factory.Factory):
    """Cria empresas pelo fluxo real de adesão: empresa + configurações + assinatura.

    Aceita `plan=` (por omissão, um plano sem limites) e `status=` (aplicado
    depois da adesão, para simular empresas suspensas, etc.).
    Nota: importa `subscriptions` (camada acima de `tenants`) — aceitável apenas
    em código de teste, para que todas as empresas de teste tenham assinatura.
    """

    class Meta:
        model = dict

    legal_name = factory.Sequence(lambda n: f"Oficina Exemplo {n}, Lda")
    trade_name = factory.Sequence(lambda n: f"Oficina Exemplo {n}")
    nif = factory.Sequence(lambda n: f"5000{n:06d}")

    @classmethod
    def _create(cls, model_class, **kwargs):
        from apps.subscriptions.services import onboard_tenant

        plan = kwargs.pop("plan", None) or default_test_plan()
        status = kwargs.pop("status", None)
        tenant = onboard_tenant(plan=plan, **kwargs).tenant
        if status:
            tenant.status = status
            tenant.save(update_fields=["status", "updated_at"])
        return tenant

    @classmethod
    def _build(cls, model_class, **kwargs):
        raise NotImplementedError("Use TenantFactory() (create).")
