from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.dependencies import get_current_user, require_role
from app.auth.jwt_handler import TokenClaims
from app.data.repositories import user_repo
from app.models.dtos import (
    LoginResponse,
    MaxBidResponse,
    TeamCreateRequest,
    TeamJoinAuthenticatedRequest,
    TeamJoinRequest,
    TeamSquadResponse,
)
from app.models.entities import Role, Team, TournamentStatus
from app.services.team_service import TeamServiceError, team_service
from app.services.tournament_service import tournament_service

router = APIRouter(tags=["teams"])


@router.post(
    "/api/tournaments/{tournament_id}/teams",
    response_model=Team,
)
async def create_team(
    tournament_id: str, req: TeamCreateRequest, claims: TokenClaims = Depends(require_role(Role.ADMIN))
) -> Team:
    admin = await user_repo.get(claims.sub)
    sender_email = admin.email if admin else None
    try:
        return await team_service.create(tournament_id, req, sender_email=sender_email)
    except TeamServiceError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/api/teams/join", response_model=LoginResponse)
async def join_team(req: TeamJoinRequest) -> LoginResponse:
    """Public — no auth required. Lets a prospective team owner redeem a
    join_code (shared by the admin) to self-register and claim a team."""
    try:
        return await team_service.join(req)
    except TeamServiceError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/api/teams/join-authenticated", response_model=LoginResponse)
async def join_team_authenticated(
    req: TeamJoinAuthenticatedRequest, claims: TokenClaims = Depends(get_current_user)
) -> LoginResponse:
    """For an already-logged-in team-owner account with no team yet — redeem
    a join_code without re-entering credentials."""
    try:
        return await team_service.join_authenticated(claims.sub, req.join_code)
    except TeamServiceError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.get(
    "/api/tournaments/{tournament_id}/teams",
    response_model=list[Team],
    dependencies=[Depends(get_current_user)],
)
async def list_teams(tournament_id: str) -> list[Team]:
    return await team_service.list_for_tournament(tournament_id)


@router.get("/api/teams/{team_id}/squad", response_model=TeamSquadResponse)
async def get_squad(team_id: str, claims: TokenClaims = Depends(get_current_user)) -> TeamSquadResponse:
    try:
        team = await team_service.get(team_id)
        tournament = await tournament_service.get(team.tournament_id)
        reveal_rating = claims.role == Role.ADMIN or tournament.status == TournamentStatus.COMPLETED
        return await team_service.get_squad(team_id, reveal_rating=reveal_rating)
    except TeamServiceError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get(
    "/api/teams/{team_id}/max-bid",
    response_model=MaxBidResponse,
    dependencies=[Depends(get_current_user)],
)
async def get_max_bid(team_id: str, tournament_id: str) -> MaxBidResponse:
    try:
        return await team_service.get_max_bid(team_id, tournament_id)
    except TeamServiceError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
