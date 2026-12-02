"""Mostra que servidor PostgreSQL os testes vão usar e confirma a ligação.

Uso (pasta backend):  .venv\\Scripts\\python scripts\\check_test_db.py

Não altera nada: só abre uma ligação, lê a versão e verifica se o utilizador
pode criar bases de dados (necessário para o pytest criar `test_<nome>`).
"""

import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["DJANGO_SETTINGS_MODULE"] = "config.settings.test"

import django

django.setup()

from django.conf import settings  # noqa: E402
from django.db import connection  # noqa: E402


def main() -> int:
    db = settings.DATABASES["default"]
    origin = (
        "TEST_DATABASE_URL"
        if os.environ.get("TEST_DATABASE_URL") or _in_env_file()
        else "DATABASE_URL"
    )
    print(f"Origem: {origin}")
    print(f"Servidor: {db.get('HOST')}:{db.get('PORT') or 5432}  utilizador: {db.get('USER')}")
    print(f"Base de testes que o pytest vai criar: test_{db.get('NAME')}")
    started = time.monotonic()
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT version()")
            version = cursor.fetchone()[0]
            cursor.execute(
                "SELECT rolcreatedb OR rolsuper FROM pg_roles WHERE rolname = current_user"
            )
            can_create = cursor.fetchone()[0]
    except Exception as exc:  # diagnóstico: mostra a causa sem traceback
        print(f"FALHA ao ligar: {re.sub(r'//[^@]+@', '//***@', str(exc)).splitlines()[0]}")
        return 1
    print(f"Ligação OK em {time.monotonic() - started:.1f}s — {version.split(',')[0]}")
    if not can_create:
        print("ATENÇÃO: o utilizador não pode criar bases de dados; o pytest vai falhar.")
        return 1
    print("Pronto: o utilizador pode criar a base de testes.")
    return 0


def _in_env_file() -> bool:
    env_file = Path(__file__).resolve().parent.parent / ".env"
    if not env_file.exists():
        return False
    return any(
        line.startswith("TEST_DATABASE_URL=") and line.strip() != "TEST_DATABASE_URL="
        for line in env_file.read_text(encoding="utf-8").splitlines()
    )


if __name__ == "__main__":
    raise SystemExit(main())
