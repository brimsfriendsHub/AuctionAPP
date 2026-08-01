from __future__ import annotations

from app.auth.jwt_handler import create_access_token
from app.data.repositories import category_repo, player_repo, team_repo, tournament_repo, user_repo
from app.models.dtos import (
    LoginResponse,
    MaxBidResponse,
    TeamCreateRequest,
    TeamJoinRequest,
    TeamSquadResponse,
)
from app.models.entities import Player, Role, Team
from app.services.auth_service import AuthError, auth_service
from app.services.email_service import email_service
from app.services.roster_rules_engine import roster_rules_engine


class TeamServiceError(Exception):
    pass


class TeamService:
    async def create(self, tournament_id: str, req: TeamCreateRequest, sender_email: str | None = None) -> Team:
        tournament = await tournament_repo.get(tournament_id)
        if tournament is None:
            raise TeamServiceError(f"Tournament {tournament_id} not found")

        team = Team(tournament_id=tournament_id, name=req.name, purse_total=tournament.purse_per_team)
        team = await team_repo.add(team)

        if req.owner_email:
            if req.owner_password:
                try:
                    owner = await auth_service.create_user(req.owner_email, req.owner_password, Role.TEAM_OWNER, team.id)
                except AuthError as exc:
                    await team_repo.delete(team.id)
                    raise TeamServiceError(str(exc)) from exc
                team.owner_user_id = owner.id
                team = await team_repo.update(team)

            # Dispatch email notification — sent from the admin who created the team
            email_service.send_team_invitation(req.owner_email, tournament.name, team.join_code, sender_email=sender_email)

        tournament.team_ids.append(team.id)
        await tournament_repo.update(tournament)
        return team

    async def join(self, req: TeamJoinRequest) -> LoginResponse:
        teams = await team_repo.list_all()
        code = req.join_code.strip().upper()
        team = next((t for t in teams if t.join_code == code), None)
        if team is None:
            raise TeamServiceError("Invalid join code")
        if team.owner_user_id is not None:
            raise TeamServiceError("This team has already been claimed")

        try:
            owner = await auth_service.create_user(req.email, req.password, Role.TEAM_OWNER, team.id)
        except AuthError as exc:
            raise TeamServiceError(str(exc)) from exc

        team.owner_user_id = owner.id
        await team_repo.update(team)

        token = create_access_token(owner.id, owner.role, owner.team_id)
        return LoginResponse(access_token=token, role=owner.role, user_id=owner.id, team_id=owner.team_id)

    async def join_authenticated(self, user_id: str, join_code: str) -> LoginResponse:
        """Redeem a join_code for the CURRENTLY LOGGED IN user — no new
        credentials needed. Used once someone already has an account
        (via /api/auth/register or an admin-issued login) and just wants to
        attach it to a specific team."""
        user = await user_repo.get(user_id)
        if user is None:
            raise TeamServiceError("User not found")
        if user.role != Role.TEAM_OWNER:
            raise TeamServiceError("Only team-owner accounts can join a team")
        if user.team_id is not None:
            raise TeamServiceError("Your account is already linked to a team")

        teams = await team_repo.list_all()
        code = join_code.strip().upper()
        team = next((t for t in teams if t.join_code == code), None)
        if team is None:
            raise TeamServiceError("Invalid join code")
        if team.owner_user_id is not None:
            raise TeamServiceError("This team has already been claimed")

        team.owner_user_id = user.id
        await team_repo.update(team)
        user.team_id = team.id
        user = await user_repo.update(user)

        token = create_access_token(user.id, user.role, user.team_id)
        return LoginResponse(access_token=token, role=user.role, user_id=user.id, team_id=user.team_id)

    async def get(self, team_id: str) -> Team:
        team = await team_repo.get(team_id)
        if team is None:
            raise TeamServiceError(f"Team {team_id} not found")
        return team

    async def list_for_tournament(self, tournament_id: str) -> list[Team]:
        teams = await team_repo.list_all()
        return [t for t in teams if t.tournament_id == tournament_id]

    async def compute_purse_spent(self, team: Team, players: list[Player] | None = None) -> float:
        if players is None:
            all_players = await player_repo.list_all()
            players = [p for p in all_players if p.id in team.player_ids]
        return sum(p.sold_price or 0.0 for p in players)

    async def get_squad(self, team_id: str, *, reveal_rating: bool = True) -> TeamSquadResponse:
        team = await self.get(team_id)
        all_players = await player_repo.list_all()
        won_players = [p for p in all_players if p.id in team.player_ids]
        purse_spent = await self.compute_purse_spent(team, won_players)
        return TeamSquadResponse(
            team_id=team.id,
            team_name=team.name,
            tournament_id=team.tournament_id,
            purse_total=team.purse_total,
            purse_spent=purse_spent,
            purse_remaining=team.purse_total - purse_spent,
            player_count=len(won_players),
            players=[
                {
                    "id": p.id,
                    "name": p.name,
                    "category_id": p.category_id,
                    "role": p.role.value,
                    "photo_url": p.photo_url,
                    "rating": p.rating if reveal_rating else None,
                    "base_price": p.base_price,
                    "sold_price": p.sold_price,
                    "stats": p.stats.model_dump(mode="json"),
                }
                for p in won_players
            ],
        )

    async def get_max_bid(self, team_id: str, tournament_id: str) -> MaxBidResponse:
        team = await self.get(team_id)
        tournament = await tournament_repo.get(tournament_id)
        if tournament is None:
            raise TeamServiceError(f"Tournament {tournament_id} not found")
        purse_spent = await self.compute_purse_spent(team)
        purse_remaining = team.purse_total - purse_spent
        all_players = await player_repo.list_all()
        team_players = [p for p in all_players if p.id in team.player_ids]
        all_categories = await category_repo.list_all()
        tournament_categories = [c for c in all_categories if c.tournament_id == tournament_id]
        max_affordable = roster_rules_engine.max_affordable_bid(
            tournament, purse_remaining, team_players, tournament_categories
        )
        return MaxBidResponse(
            team_id=team.id,
            max_affordable_bid=max_affordable,
            purse_remaining=purse_remaining,
            squad_count=len(team.player_ids),
        )


team_service = TeamService()
