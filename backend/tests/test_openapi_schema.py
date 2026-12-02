"""O schema OpenAPI tem de ser gerado sem erros nem avisos (RNF-19)."""

from django.core.management import call_command


def test_openapi_schema_is_valid_without_warnings(tmp_path):
    output = tmp_path / "schema.yml"

    call_command("spectacular", "--validate", "--fail-on-warn", "--file", str(output))

    content = output.read_text(encoding="utf-8")
    assert "/api/health/live/" in content
    assert "/api/health/ready/" in content
    assert "/api/v1/auth/login/" in content
    assert "/api/v1/users/" in content
    assert "/api/v1/users/{id}/deactivate/" in content
    # Rotas do modelo multi-empresa removidas.
    assert "select-tenant" not in content
    assert "/invitations/" not in content
    assert "/api/v1/platform/" not in content
