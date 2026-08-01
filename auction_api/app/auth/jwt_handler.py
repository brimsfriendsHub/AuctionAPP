from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

import jwt

from app.models.entities import Role

SECRET_KEY = os.environ.get("JWT_SECRET_KEY", "dev-secret-change-me")  # MVP: single static secret, no rotation
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_HOURS = 8


class TokenClaims:
    def __init__(self, sub: str, role: Role, team_id: str | None):
        self.sub = sub
        self.role = role
        self.team_id = team_id


def create_access_token(user_id: str, role: Role, team_id: str | None) -> str:
    payload = {
        "sub": user_id,
        "role": role.value,
        "team_id": team_id,
        "exp": datetime.now(timezone.utc) + timedelta(hours=ACCESS_TOKEN_EXPIRE_HOURS),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def decode_access_token(token: str) -> TokenClaims:
    payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    return TokenClaims(sub=payload["sub"], role=Role(payload["role"]), team_id=payload.get("team_id"))
