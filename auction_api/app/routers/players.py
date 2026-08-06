from fastapi import APIRouter, Depends, HTTPException, UploadFile, status

from app.auth.dependencies import get_current_user, require_role
from app.auth.jwt_handler import TokenClaims
from app.data.repositories import user_repo
from app.models.dtos import BulkImportResult, PlayerCreateRequest, PlayerDirectoryResponse, PlayerUpdateRequest
from app.models.entities import Player, PlayerStatus, Role, TournamentStatus
from app.services import photo_storage
from app.services.player_import_service import player_import_service
from app.services.player_service import PlayerServiceError, PlayerValidationError, player_service
from app.services.tournament_service import tournament_service

router = APIRouter(tags=["players"])

_PHOTO_PREFIX = "players"


@router.post(
    "/api/tournaments/{tournament_id}/players",
    response_model=Player,
    dependencies=[Depends(require_role(Role.ADMIN))],
)
async def create_player(tournament_id: str, req: PlayerCreateRequest) -> Player:
    try:
        return await player_service.create(tournament_id, req)
    except PlayerValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/api/tournaments/{tournament_id}/players/bulk-import",
    response_model=BulkImportResult,
    dependencies=[Depends(require_role(Role.ADMIN))],
)
async def bulk_import_players(tournament_id: str, file: UploadFile) -> BulkImportResult:
    content = await file.read()
    return await player_import_service.import_file(tournament_id, file.filename or "upload", content)


@router.get(
    "/api/tournaments/{tournament_id}/players",
    response_model=list[Player],
)
async def list_players(
    tournament_id: str,
    status_filter: PlayerStatus | None = None,
    claims: TokenClaims = Depends(get_current_user),
) -> list[Player]:
    tournament = await tournament_service.get(tournament_id)
    reveal_rating = claims.role == Role.ADMIN or tournament.status == TournamentStatus.COMPLETED
    return await player_service.list_for_tournament(tournament_id, status_filter, reveal_rating=reveal_rating)


@router.put(
    "/api/players/{player_id}", response_model=Player, dependencies=[Depends(require_role(Role.ADMIN))]
)
async def update_player(player_id: str, req: PlayerUpdateRequest) -> Player:
    try:
        return await player_service.update(player_id, req)
    except PlayerValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except PlayerServiceError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/api/players/{player_id}/photo",
    response_model=Player,
    dependencies=[Depends(require_role(Role.ADMIN))],
)
async def upload_player_photo(player_id: str, file: UploadFile) -> Player:
    try:
        await player_service.get(player_id)
    except PlayerServiceError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    photo_url = await photo_storage.upload_photo(_PHOTO_PREFIX, player_id, file)
    return await player_service.set_photo(player_id, photo_url)


@router.delete(
    "/api/players/{player_id}/photo",
    response_model=Player,
    dependencies=[Depends(require_role(Role.ADMIN))],
)
async def delete_player_photo(player_id: str) -> Player:
    try:
        await player_service.get(player_id)
    except PlayerServiceError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    photo_storage.delete_existing_photo(_PHOTO_PREFIX, player_id)
    return await player_service.clear_photo(player_id)


@router.delete(
    "/api/players/{player_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_role(Role.ADMIN))],
)
async def delete_player(player_id: str) -> None:
    try:
        photo_storage.delete_existing_photo(_PHOTO_PREFIX, player_id)
        await player_service.delete(player_id)
    except PlayerServiceError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


async def _load_self(claims: TokenClaims):
    user = await user_repo.get(claims.sub)
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user


@router.post(
    "/api/tournaments/{tournament_id}/players/register-self",
    response_model=Player,
)
async def register_self(tournament_id: str, claims: TokenClaims = Depends(require_role(Role.PLAYER))) -> Player:
    user = await _load_self(claims)
    try:
        return await player_service.register_self(tournament_id, user)
    except PlayerValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except PlayerServiceError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete(
    "/api/tournaments/{tournament_id}/players/register-self",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def unregister_self(tournament_id: str, claims: TokenClaims = Depends(require_role(Role.PLAYER))) -> None:
    user = await _load_self(claims)
    try:
        await player_service.unregister_self(tournament_id, user)
    except PlayerValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except PlayerServiceError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get(
    "/api/players/directory",
    response_model=PlayerDirectoryResponse,
    dependencies=[Depends(require_role(Role.ADMIN))],
)
async def get_player_directory() -> PlayerDirectoryResponse:
    return PlayerDirectoryResponse(players=await player_service.list_directory())


@router.delete(
    "/api/players/directory/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_role(Role.ADMIN))],
)
async def delete_player_account(user_id: str) -> None:
    try:
        await player_service.delete_player_account(user_id)
    except PlayerValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except PlayerServiceError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

