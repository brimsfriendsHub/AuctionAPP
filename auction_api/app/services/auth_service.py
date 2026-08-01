from __future__ import annotations

import os
import secrets
from datetime import timedelta

from app.auth.jwt_handler import create_access_token
from app.auth.security import hash_password, verify_password
from app.data.repositories import user_repo
from app.models.dtos import LoginRequest, LoginResponse, RegisterRequest
from app.models.entities import Role, User, utcnow
from app.services.email_service import email_service

_RESET_TOKEN_TTL = timedelta(hours=1)


class AuthError(Exception):
    pass


class AuthService:
    async def login(self, req: LoginRequest) -> LoginResponse:
        users = await user_repo.list_all()
        user = next((u for u in users if u.email.lower() == req.email.lower()), None)
        if user is None or not verify_password(req.password, user.password_hash):
            raise AuthError("Invalid email or password")
        token = create_access_token(user.id, user.role, user.team_id)
        return LoginResponse(access_token=token, role=user.role, user_id=user.id, team_id=user.team_id)

    async def register(self, req: RegisterRequest) -> LoginResponse:
        """Public self-registration. Creates a team-owner account with no team
        attached yet — the new user logs in with this account and then
        redeems a join_code (see team_service.join_authenticated) to attach
        a specific team."""
        user = await self.create_user(req.email, req.password, Role.TEAM_OWNER, team_id=None)
        token = create_access_token(user.id, user.role, user.team_id)
        return LoginResponse(access_token=token, role=user.role, user_id=user.id, team_id=user.team_id)

    async def create_user(self, email: str, password: str, role: Role, team_id: str | None = None) -> User:
        users = await user_repo.list_all()
        if any(u.email.lower() == email.lower() for u in users):
            raise AuthError(f"Email {email} is already registered")
        user = User(email=email, password_hash=hash_password(password), role=role, team_id=team_id)
        return await user_repo.add(user)

    async def request_password_reset(self, email: str) -> None:
        """Works for both admin and team-owner accounts — both are just
        User rows distinguished by role. Silently no-ops for an unknown
        email so this endpoint can't be used to enumerate registered
        accounts."""
        users = await user_repo.list_all()
        user = next((u for u in users if u.email.lower() == email.lower()), None)
        if user is None:
            return
        user.reset_token = secrets.token_urlsafe(32)
        user.reset_token_expires_at = utcnow() + _RESET_TOKEN_TTL
        user = await user_repo.update(user)

        frontend_base_url = os.environ.get("FRONTEND_BASE_URL", "http://localhost:4200")
        reset_link = f"{frontend_base_url}/reset-password?token={user.reset_token}"
        email_service.send_password_reset_email(user.email, reset_link)

    async def reset_password(self, token: str, new_password: str) -> None:
        users = await user_repo.list_all()
        user = next((u for u in users if u.reset_token == token), None)
        if user is None or user.reset_token_expires_at is None or user.reset_token_expires_at < utcnow():
            raise AuthError("Invalid or expired reset token")
        user.password_hash = hash_password(new_password)
        user.reset_token = None
        user.reset_token_expires_at = None
        await user_repo.update(user)

    async def ensure_bootstrap_admin(self) -> None:
        """Ensures every env-configured admin account exists, creating
        whichever are missing. Runs on every startup — deploying with a new
        BOOTSTRAP_ADMIN_EMAIL (or EXTRA_BOOTSTRAP_ADMINS) provisions those
        admins alongside any that already exist, rather than only ever
        creating one the very first time the app has zero admins.

        EXTRA_BOOTSTRAP_ADMINS format: comma-separated "email:password"
        pairs, e.g. "a@x.com:pw1,b@x.com:pw2". Passwords containing a comma
        or colon aren't supported by this format — use BOOTSTRAP_ADMIN_EMAIL/
        PASSWORD for those instead.
        """
        primary_email = os.environ.get("BOOTSTRAP_ADMIN_EMAIL", "admin@auction.local")
        primary_password = os.environ.get("BOOTSTRAP_ADMIN_PASSWORD", "admin123")
        admins = [(primary_email, primary_password)]

        extra = os.environ.get("EXTRA_BOOTSTRAP_ADMINS", "")
        for pair in extra.split(","):
            pair = pair.strip()
            if not pair or ":" not in pair:
                continue
            email, password = pair.split(":", 1)
            admins.append((email.strip(), password))

        users = await user_repo.list_all()
        existing_emails = {u.email.lower() for u in users}
        for email, password in admins:
            if email.lower() in existing_emails:
                continue
            await self.create_user(email, password, Role.ADMIN)
            existing_emails.add(email.lower())


auth_service = AuthService()
