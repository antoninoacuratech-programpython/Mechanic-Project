"""Login do admin do Django com o mesmo bloqueio por tentativas falhadas da API.

O formulário do admin não passa pelos endpoints de autenticação, por isso sem
isto ficaria sem limite de tentativas — e é aí que entram os superutilizadores.
"""

from functools import wraps

from django.contrib import admin
from django.http import HttpResponse

from apps.core.audit import audit, client_ip
from apps.core.exceptions import DomainError

from . import lockout


def protect_admin_login(site: admin.AdminSite = admin.site) -> None:
    original = site.login

    @wraps(original)
    def login(request, extra_context=None):
        if request.method != "POST":
            return original(request, extra_context)
        email = request.POST.get("username", "")
        ip = client_ip(request)
        try:
            lockout.ensure_not_locked(email, ip)
        except DomainError as exc:
            return HttpResponse(
                str(exc.detail), status=429, content_type="text/plain; charset=utf-8"
            )
        response = original(request, extra_context)
        if request.user.is_authenticated and request.user.is_staff:
            lockout.reset(email, ip)
            audit("auth.admin_login", request=request, actor=request.user)
        else:
            lockout.register_failure(email, ip)
            audit("auth.admin_login_failed", request=request, changes={"email": email[:150]})
        return response

    site.login = login
