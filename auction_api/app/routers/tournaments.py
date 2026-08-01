from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.dependencies import get_current_user, require_role
from app.models.dtos import (
    CategoryCreateRequest,
    CategoryUpdateRequest,
    TournamentCreateRequest,
    TournamentResultsResponse,
    TournamentRulesUpdateRequest,
)
from app.models.entities import Category, Role, Tournament
from app.services.results_service import results_service
from app.services.tournament_service import TournamentRuleError, tournament_service

router = APIRouter(prefix="/api/tournaments", tags=["tournaments"])


@router.post("", response_model=Tournament, dependencies=[Depends(require_role(Role.ADMIN))])
async def create_tournament(req: TournamentCreateRequest) -> Tournament:
    return await tournament_service.create(req)


@router.get("", response_model=list[Tournament], dependencies=[Depends(get_current_user)])
async def list_tournaments() -> list[Tournament]:
    return await tournament_service.list_all()


@router.get("/{tournament_id}", response_model=Tournament, dependencies=[Depends(get_current_user)])
async def get_tournament(tournament_id: str) -> Tournament:
    try:
        return await tournament_service.get(tournament_id)
    except TournamentRuleError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.put(
    "/{tournament_id}/rules", response_model=Tournament, dependencies=[Depends(require_role(Role.ADMIN))]
)
async def update_rules(tournament_id: str, req: TournamentRulesUpdateRequest) -> Tournament:
    try:
        return await tournament_service.update_rules(tournament_id, req)
    except TournamentRuleError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post(
    "/{tournament_id}/categories",
    response_model=Category,
    dependencies=[Depends(require_role(Role.ADMIN))],
)
async def add_category(tournament_id: str, req: CategoryCreateRequest) -> Category:
    try:
        return await tournament_service.add_category(tournament_id, req)
    except TournamentRuleError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get(
    "/{tournament_id}/categories", response_model=list[Category], dependencies=[Depends(get_current_user)]
)
async def list_categories(tournament_id: str) -> list[Category]:
    return await tournament_service.list_categories(tournament_id)


@router.put(
    "/categories/{category_id}",
    response_model=Category,
    dependencies=[Depends(require_role(Role.ADMIN))],
)
async def update_category(category_id: str, req: CategoryUpdateRequest) -> Category:
    try:
        return await tournament_service.update_category(category_id, req)
    except TournamentRuleError as exc:
        status_code = status.HTTP_404_NOT_FOUND if "not found" in str(exc) else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc


@router.delete(
    "/categories/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_role(Role.ADMIN))],
)
async def delete_category(category_id: str) -> None:
    try:
        await tournament_service.delete_category(category_id)
    except TournamentRuleError as exc:
        status_code = status.HTTP_404_NOT_FOUND if "not found" in str(exc) else status.HTTP_400_BAD_REQUEST
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc


@router.get(
    "/{tournament_id}/results",
    response_model=TournamentResultsResponse,
    dependencies=[Depends(get_current_user)],
)
async def get_results(tournament_id: str) -> TournamentResultsResponse:
    try:
        return await results_service.compute_results(tournament_id)
    except TournamentRuleError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.delete(
    "/{tournament_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_role(Role.ADMIN))],
)
async def delete_tournament(tournament_id: str) -> None:
    try:
        await tournament_service.delete(tournament_id)
    except TournamentRuleError as exc:
        status_code = (
            status.HTTP_404_NOT_FOUND if "not found" in str(exc) else status.HTTP_400_BAD_REQUEST
        )
        raise HTTPException(status_code=status_code, detail=str(exc)) from exc
