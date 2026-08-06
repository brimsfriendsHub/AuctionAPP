"""Small validation helpers shared across services (kept dependency-free of any
one service so both player_service and auth_service can import without a
circular import)."""
from __future__ import annotations

import re

_INDIAN_MOBILE_RE = re.compile(r"^[6-9]\d{9}$")


def is_valid_indian_mobile(phone_number: str) -> bool:
    normalized = re.sub(r"[\s\-]", "", phone_number)
    normalized = re.sub(r"^(\+91|91|0)", "", normalized)
    return bool(_INDIAN_MOBILE_RE.match(normalized))
