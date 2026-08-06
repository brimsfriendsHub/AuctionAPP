from fastapi import APIRouter, Depends, HTTPException, UploadFile, status

from app.auth.dependencies import require_role
from app.auth.jwt_handler import TokenClaims
from app.data.repositories import user_repo
from app.models.dtos import PlayerRegistrationEntry, UserProfileResponse, UserProfileUpdateRequest
from app.models.entities import Role
from app.services import photo_storage
from app.services.auth_service import AuthError, auth_service
from app.services.player_service import PlayerServiceError, PlayerValidationError, player_service

router = APIRouter(prefix="/api/users/me", tags=["users"])

_PHOTO_PREFIX = "profiles"


def _to_profile_response(user) -> UserProfileResponse:
    return UserProfileResponse(
        user_id=user.id,
        email=user.email,
        role=user.role,
        full_name=user.full_name,
        description=user.description,
        phone_number=user.phone_number,
        preferred_role=user.preferred_role,
        photo_url=user.photo_url,
    )


@router.get("", response_model=UserProfileResponse)
async def get_my_profile(claims: TokenClaims = Depends(require_role(Role.PLAYER))) -> UserProfileResponse:
    user = await user_repo.get(claims.sub)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return _to_profile_response(user)


@router.put("", response_model=UserProfileResponse)
async def update_my_profile(
    req: UserProfileUpdateRequest, claims: TokenClaims = Depends(require_role(Role.PLAYER))
) -> UserProfileResponse:
    try:
        user = await auth_service.update_profile(
            claims.sub, req.full_name, req.description, req.phone_number, req.preferred_role
        )
    except AuthError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return _to_profile_response(user)


@router.post("/photo", response_model=UserProfileResponse)
async def upload_my_photo(
    file: UploadFile, claims: TokenClaims = Depends(require_role(Role.PLAYER))
) -> UserProfileResponse:
    user = await user_repo.get(claims.sub)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    photo_url = await photo_storage.upload_photo(_PHOTO_PREFIX, user.id, file)
    user.photo_url = photo_url
    user = await user_repo.update(user)
    return _to_profile_response(user)


@router.delete("/photo", response_model=UserProfileResponse)
async def delete_my_photo(claims: TokenClaims = Depends(require_role(Role.PLAYER))) -> UserProfileResponse:
    user = await user_repo.get(claims.sub)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    photo_storage.delete_existing_photo(_PHOTO_PREFIX, user.id)
    user.photo_url = None
    user = await user_repo.update(user)
    return _to_profile_response(user)


@router.get("/registrations", response_model=list[PlayerRegistrationEntry])
async def get_my_registrations(claims: TokenClaims = Depends(require_role(Role.PLAYER))) -> list[PlayerRegistrationEntry]:
    return await player_service.list_registrations_for_user(claims.sub)


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
async def delete_my_account(claims: TokenClaims = Depends(require_role(Role.PLAYER))) -> None:
    """Self-service account deletion — same rule admin's directory delete uses
    (player_service.delete_player_account): blocked if any registration has
    already been sold or is currently up for auction."""
    try:
        await player_service.delete_player_account(claims.sub)
    except PlayerValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except PlayerServiceError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
