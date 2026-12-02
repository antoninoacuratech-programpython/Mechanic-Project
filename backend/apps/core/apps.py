from django.apps import AppConfig


class CoreConfig(AppConfig):
    """Infra-estrutura comum: identificação de pedidos, erros, saúde.

    Os modelos abstractos (UUID, timestamps, tenant) entram na Fase 2.
    """

    name = "apps.core"
    label = "core"
    verbose_name = "Núcleo"
