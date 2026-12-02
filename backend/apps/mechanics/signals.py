def create_default_specialties(sender, **kwargs) -> None:
    """Após `migrate`, a oficina passa a ter as especialidades habituais (RF-MEC-02).

    Idempotente: só cria quando ainda não existe nenhuma especialidade, para não
    recriar as que o Administrador tenha removido ou renomeado.
    """
    from .models import Specialty
    from .services import ensure_default_specialties

    if not Specialty.objects.exists():
        ensure_default_specialties()
