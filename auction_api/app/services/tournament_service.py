from __future__ import annotations

from app.data.repositories import (
    category_repo,
    delete_tournament_scoped_files,
    player_repo,
    team_repo,
    tournament_repo,
    user_repo,
)
from app.models.dtos import (
    CategoryCreateRequest,
    CategoryUpdateRequest,
    TournamentCreateRequest,
    TournamentRulesUpdateRequest,
)
from app.models.entities import Category, Tournament, TournamentStatus

DELETABLE_STATUSES = {TournamentStatus.DRAFT, TournamentStatus.TEAMS_LOCKED, TournamentStatus.COMPLETED}
MIN_CATEGORIES_PER_TOURNAMENT = 3
MAX_CATEGORIES_PER_TOURNAMENT = 5


class TournamentRuleError(Exception):
    pass


class TournamentService:
    async def create(self, req: TournamentCreateRequest) -> Tournament:
        tournament = Tournament(
            name=req.name,
            purse_per_team=req.purse_per_team,
            squad_size_max=req.squad_size_max,
            squad_size_min=req.squad_size_min,
            main_xi=req.main_xi,
            substitutes=req.substitutes,
            timer_seconds=req.timer_seconds,
            anti_snipe_seconds=req.anti_snipe_seconds,
        )
        return await tournament_repo.add(tournament)

    async def get(self, tournament_id: str) -> Tournament:
        tournament = await tournament_repo.get(tournament_id)
        if tournament is None:
            raise TournamentRuleError(f"Tournament {tournament_id} not found")
        return tournament

    async def list_all(self) -> list[Tournament]:
        return await tournament_repo.list_all()

    async def update_rules(self, tournament_id: str, req: TournamentRulesUpdateRequest) -> Tournament:
        tournament = await self.get(tournament_id)
        if tournament.status != TournamentStatus.DRAFT:
            raise TournamentRuleError(
                "Tournament rules are read-only once bidding has started (status is no longer 'draft')"
            )

        min_sum = sum(req.category_min_counts.values())
        if min_sum > req.squad_size_min:
            raise TournamentRuleError(
                f"Sum of category minimums ({min_sum}) exceeds squad_size_min ({req.squad_size_min})"
            )

        categories = await self.list_categories(tournament_id)
        if len(categories) < MIN_CATEGORIES_PER_TOURNAMENT:
            raise TournamentRuleError(f"At least {MIN_CATEGORIES_PER_TOURNAMENT} categories are required")
        for category in categories:
            max_for_category = req.category_max_counts.get(category.id)
            if max_for_category is None or max_for_category <= 0:
                raise TournamentRuleError(f"Category '{category.name}' needs a Max in Squad greater than 0")
        max_sum = sum(req.category_max_counts.get(c.id, 0) for c in categories)
        if max_sum != req.squad_size_max:
            raise TournamentRuleError(
                f"Sum of category maximums ({max_sum}) must equal squad size max ({req.squad_size_max})"
            )

        tournament.purse_per_team = req.purse_per_team
        tournament.squad_size_max = req.squad_size_max
        tournament.squad_size_min = req.squad_size_min
        tournament.main_xi = req.main_xi
        tournament.substitutes = req.substitutes
        tournament.category_min_counts = req.category_min_counts
        tournament.category_max_counts = req.category_max_counts
        tournament.increment_ladder = req.increment_ladder
        tournament.timer_seconds = req.timer_seconds
        tournament.anti_snipe_seconds = req.anti_snipe_seconds
        return await tournament_repo.update(tournament)

    async def set_status(self, tournament_id: str, status: TournamentStatus) -> Tournament:
        tournament = await self.get(tournament_id)
        tournament.status = status
        return await tournament_repo.update(tournament)

    async def add_category(self, tournament_id: str, req: CategoryCreateRequest) -> Category:
        tournament = await self.get(tournament_id)
        if req.base_price <= 0:
            raise TournamentRuleError("Category base price is mandatory and must be greater than 0")
        existing_count = len(await self.list_categories(tournament_id))
        if existing_count >= MAX_CATEGORIES_PER_TOURNAMENT:
            raise TournamentRuleError(
                f"A tournament may have at most {MAX_CATEGORIES_PER_TOURNAMENT} categories"
            )
        category = Category(
            tournament_id=tournament_id,
            name=req.name,
            display_order=req.display_order,
            base_price=req.base_price,
        )
        await category_repo.add(category)
        tournament.category_ids.append(category.id)
        await tournament_repo.update(tournament)
        return category

    async def list_categories(self, tournament_id: str) -> list[Category]:
        categories = await category_repo.list_all()
        return sorted(
            (c for c in categories if c.tournament_id == tournament_id),
            key=lambda c: c.display_order,
        )

    async def _get_category(self, category_id: str) -> Category:
        category = await category_repo.get(category_id)
        if category is None:
            raise TournamentRuleError(f"Category {category_id} not found")
        return category

    async def _require_category_unmapped(self, category_id: str) -> None:
        players = await player_repo.list_all()
        if any(p.category_id == category_id for p in players):
            raise TournamentRuleError(
                "This category is mapped to one or more players — it can only be edited or "
                "deleted once no players reference it"
            )

    async def update_category(self, category_id: str, req: CategoryUpdateRequest) -> Category:
        if req.base_price <= 0:
            raise TournamentRuleError("Category base price is mandatory and must be greater than 0")
        category = await self._get_category(category_id)
        await self._require_category_unmapped(category_id)
        category.name = req.name
        category.display_order = req.display_order
        category.base_price = req.base_price
        return await category_repo.update(category)

    async def delete_category(self, category_id: str) -> None:
        category = await self._get_category(category_id)
        await self._require_category_unmapped(category_id)
        current_count = len(await self.list_categories(category.tournament_id))
        if current_count <= MIN_CATEGORIES_PER_TOURNAMENT:
            raise TournamentRuleError(
                f"A tournament must have at least {MIN_CATEGORIES_PER_TOURNAMENT} categories"
            )
        tournament = await self.get(category.tournament_id)
        tournament.category_ids = [cid for cid in tournament.category_ids if cid != category_id]
        await tournament_repo.update(tournament)
        await category_repo.delete(category_id)

    async def delete(self, tournament_id: str) -> None:
        tournament = await self.get(tournament_id)
        if tournament.status not in DELETABLE_STATUSES:
            raise TournamentRuleError(
                "Only tournaments that haven't started or have completed can be deleted"
            )

        for category in await category_repo.list_all():
            if category.tournament_id == tournament_id:
                await category_repo.delete(category.id)

        for team in await team_repo.list_all():
            if team.tournament_id == tournament_id:
                if team.owner_user_id:
                    owner = await user_repo.get(team.owner_user_id)
                    if owner is not None and owner.team_id == team.id:
                        owner.team_id = None
                        await user_repo.update(owner)
                await team_repo.delete(team.id)

        for player in await player_repo.list_all():
            if player.tournament_id == tournament_id:
                await player_repo.delete(player.id)

        delete_tournament_scoped_files(tournament_id)
        await tournament_repo.delete(tournament_id)


tournament_service = TournamentService()
