from fastapi import APIRouter, HTTPException, status

from app.models.dtos import (
    ForgotPasswordRequest,
    LoginRequest,
    LoginResponse,
    MessageResponse,
    RegisterRequest,
    ResetPasswordRequest,
)
from app.services.auth_service import AuthError, auth_service

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
async def login(req: LoginRequest) -> LoginResponse:
    try:
        return await auth_service.login(req)
    except AuthError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc


@router.post("/register", response_model=LoginResponse)
async def register(req: RegisterRequest) -> LoginResponse:
    """Public — creates a team-owner account with no team yet. Log in, then
    redeem a join_code from /join to attach a specific team."""
    try:
        return await auth_service.register(req)
    except AuthError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/forgot-password", response_model=MessageResponse)
async def forgot_password(req: ForgotPasswordRequest) -> MessageResponse:
    """Works identically for admin and team-owner accounts. Always returns
    the same message regardless of whether the email is registered, so this
    endpoint can't be used to enumerate accounts."""
    await auth_service.request_password_reset(req.email)
    return MessageResponse(message="If that email is registered, a password reset link has been sent.")


@router.post("/reset-password", response_model=MessageResponse)
async def reset_password(req: ResetPasswordRequest) -> MessageResponse:
    try:
        await auth_service.reset_password(req.token, req.new_password)
    except AuthError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return MessageResponse(message="Password has been reset successfully.")
