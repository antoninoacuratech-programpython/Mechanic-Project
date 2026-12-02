"""Normalização de números de telefone (E.164), com Angola (+244) por omissão.

Usada para pesquisa e detecção de duplicados (RF-CUS-03, RF-CUS-06):
`923 456 789`, `+244 923-456-789` e `00244923456789` dão todos `+244923456789`;
o fixo `222 555 666` dá `+244222555666`.
"""

import re

DEFAULT_COUNTRY_CODE = "244"
# Números nacionais angolanos têm 9 dígitos: móveis 9XX, fixos 2XX.
_ANGOLA_NATIONAL = re.compile(r"^[29]\d{8}$")


class InvalidPhone(ValueError):
    pass


def normalize_phone(raw: str) -> str:
    """Devolve o telefone em E.164 (`+<dígitos>`), ou "" se vazio.

    Lança InvalidPhone se o número não tiver entre 9 e 15 dígitos.
    """
    value = (raw or "").strip()
    if not value:
        return ""
    has_plus = value.startswith("+")
    digits = re.sub(r"\D", "", value)
    if digits.startswith("00"):
        digits, has_plus = digits[2:], True
    if not has_plus and _ANGOLA_NATIONAL.match(digits):
        digits = DEFAULT_COUNTRY_CODE + digits
    if not 9 <= len(digits) <= 15:
        raise InvalidPhone("Número de telefone inválido.")
    return f"+{digits}"
