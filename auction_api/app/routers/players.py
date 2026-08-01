import os

from fastapi import APIRouter, Depends, HTTPException, UploadFile, status
from google.cloud import storage

from app.auth.dependencies import get_current_user, require_role
from app.auth.jwt_handler import TokenClaims
from app.models.dtos import BulkImportResult, PlayerCreateRequest, PlayerUpdateRequest
from app.models.entities import Player, PlayerStatus, Role, TournamentStatus
from app.services.player_import_service import player_import_service
from app.services.player_service import PlayerServiceError, PlayerValidationError, player_service
from app.services.tournament_service import tournament_service

router = APIRouter(tags=["players"])

GCS_BUCKET_NAME = os.environ.get("GCS_BUCKET_NAME")
_photo_bucket = storage.Client().bucket(GCS_BUCKET_NAME) if GCS_BUCKET_NAME else None

_ALLOWED_PHOTO_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
_MIN_PHOTO_BYTES = 250 * 1024
_MAX_PHOTO_BYTES = 500 * 1024


def _photo_object_prefix(player_id: str) -> str:
    return f"players/{player_id}."


def _delete_existing_photo(player_id: str) -> None:
    for blob in _photo_bucket.list_blobs(prefix=_photo_object_prefix(player_id)):
        blob.delete()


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
    ext = _ALLOWED_PHOTO_TYPES.get(file.content_type or "")
    if ext is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported image type — expected JPEG, PNG, or WebP",
        )

    content = await file.read()
    if len(content) < _MIN_PHOTO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Image is below the 250KB minimum size"
        )
    if len(content) > _MAX_PHOTO_BYTES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Image exceeds the 500KB maximum size"
        )

    try:
        await player_service.get(player_id)
    except PlayerServiceError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    _delete_existing_photo(player_id)
    blob = _photo_bucket.blob(f"players/{player_id}.{ext}")
    blob.upload_from_string(content, content_type=file.content_type)

    photo_url = f"https://storage.googleapis.com/{GCS_BUCKET_NAME}/players/{player_id}.{ext}"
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

    _delete_existing_photo(player_id)
    return await player_service.clear_photo(player_id)


@router.delete(
    "/api/players/{player_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_role(Role.ADMIN))],
)
async def delete_player(player_id: str) -> None:
    try:
        _delete_existing_photo(player_id)
        await player_service.delete(player_id)
    except PlayerServiceError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

