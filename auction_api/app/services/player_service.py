from __future__ import annotations

from app.data.repositories import category_repo, player_repo, tournament_repo, user_repo
from app.models.dtos import (
    PlayerCreateRequest,
    PlayerDirectoryEntry,
    PlayerDirectoryRegistration,
    PlayerRegistrationEntry,
    PlayerUpdateRequest,
)
from app.models.entities import Player, PlayerRole, PlayerStatus, Role, TournamentStatus, User
from app.services import photo_storage
from app.services.validators import is_valid_indian_mobile

# Re-exported for backwards compatibility — other modules previously imported
# is_valid_indian_mobile from here; the implementation now lives in validators.py.
__all__ = ["PlayerService", "PlayerServiceError", "PlayerValidationError", "is_valid_indian_mobile", "player_service"]

_MAX_ACTIVE_REGISTRATIONS = 2
_SELF_REGISTRATION_ALLOWED_STATUSES = {TournamentStatus.DRAFT, TournamentStatus.TEAMS_LOCKED}


class PlayerServiceError(Exception):
    pass


class PlayerValidationError(PlayerServiceError):
    """Client-supplied data is invalid — maps to 400, not 404."""


class PlayerService:
    async def _require_min_base_price(self, category_id: str, base_price: float) -> None:
        category = await category_repo.get(category_id)
        if category is None:
            raise PlayerValidationError(f"Category {category_id} not found")
        if base_price < category.base_price:
            raise PlayerValidationError(
                f"Base price {base_price} is below the '{category.name}' category floor ({category.base_price})"
            )

    def _require_valid_phone(self, phone_number: str | None) -> None:
        if phone_number and not is_valid_indian_mobile(phone_number):
            raise PlayerValidationError(
                f"Phone number '{phone_number}' is not a valid 10-digit Indian mobile number"
            )

    async def create(self, tournament_id: str, req: PlayerCreateRequest) -> Player:
        await self._require_min_base_price(req.category_id, req.base_price)
        self._require_valid_phone(req.phone_number)
        player = Player(
            tournament_id=tournament_id,
            is_admin_created=True,
            name=req.name,
            category_id=req.category_id,
            role=req.role,
            base_price=req.base_price,
            rating=req.rating,
            phone_number=req.phone_number,
            stats=req.stats,
        )
        return await player_repo.add(player)

    async def get(self, player_id: str) -> Player:
        player = await player_repo.get(player_id)
        if player is None:
            raise PlayerServiceError(f"Player {player_id} not found")
        return player

    async def update(self, player_id: str, req: PlayerUpdateRequest) -> Player:
        await self._require_min_base_price(req.category_id, req.base_price)
        self._require_valid_phone(req.phone_number)
        player = await self.get(player_id)
        player.name = req.name
        player.category_id = req.category_id
        player.role = req.role
        player.base_price = req.base_price
        player.rating = req.rating
        player.phone_number = req.phone_number
        player.stats = req.stats
        return await player_repo.update(player)

    async def list_for_tournament(
        self, tournament_id: str, status: PlayerStatus | None = None, *, reveal_rating: bool = True
    ) -> list[Player]:
        players = await player_repo.list_all()
        result = [p for p in players if p.tournament_id == tournament_id]
        if status is not None:
            result = [p for p in result if p.status == status]
        if not reveal_rating:
            result = [p.model_copy(update={"rating": None}) for p in result]
        return result

    async def set_photo(self, player_id: str, photo_url: str) -> Player:
        player = await self.get(player_id)
        player.photo_url = photo_url
        return await player_repo.update(player)

    async def clear_photo(self, player_id: str) -> Player:
        player = await self.get(player_id)
        player.photo_url = None
        return await player_repo.update(player)

    async def delete(self, player_id: str) -> None:
        player = await self.get(player_id)
        if player.status != PlayerStatus.AVAILABLE:
            raise PlayerServiceError("Only players in available status can be deleted")
        await player_repo.delete(player_id)

    async def register_self(self, tournament_id: str, user: User) -> Player:
        """Self-service registration: a PLAYER-role user opts into a tournament's
        auction. Produces a Player row with no category/base_price yet — pending
        until an admin assigns a category via the normal update() path."""
        tournament = await tournament_repo.get(tournament_id)
        if tournament is None:
            raise PlayerServiceError(f"Tournament {tournament_id} not found")
        if tournament.status not in _SELF_REGISTRATION_ALLOWED_STATUSES:
            raise PlayerValidationError(
                "Registration is closed for this tournament — it must be in draft or teams-locked status"
            )

        all_players = await player_repo.list_all()
        if any(p.tournament_id == tournament_id and p.user_id == user.id for p in all_players):
            raise PlayerValidationError("You are already registered for this tournament")

        active_count = await self._count_active_registrations(user.id, all_players)
        if active_count >= _MAX_ACTIVE_REGISTRATIONS:
            raise PlayerValidationError(
                f"You already have {_MAX_ACTIVE_REGISTRATIONS} active tournament registrations — "
                "wait for one to complete before registering for another"
            )

        player = Player(
            tournament_id=tournament_id,
            user_id=user.id,
            is_admin_created=False,
            name=user.full_name or "",
            role=user.preferred_role or PlayerRole.BAT,
            phone_number=user.phone_number,
            photo_url=user.photo_url,
            category_id=None,
            base_price=None,
        )
        return await player_repo.add(player)

    async def unregister_self(self, tournament_id: str, user: User) -> None:
        """Undoes register_self — only the owning player may call this, and only
        while the tournament is still in the same DRAFT/TEAMS_LOCKED window
        registration itself requires. Admin's own delete() is untouched."""
        all_players = await player_repo.list_all()
        player = next(
            (p for p in all_players if p.tournament_id == tournament_id and p.user_id == user.id), None
        )
        if player is None:
            raise PlayerServiceError("You are not registered for this tournament")

        tournament = await tournament_repo.get(tournament_id)
        if tournament is None or tournament.status not in _SELF_REGISTRATION_ALLOWED_STATUSES:
            raise PlayerValidationError(
                "You can no longer unregister — this tournament's auction has started or completed"
            )
        if player.status != PlayerStatus.AVAILABLE:
            raise PlayerServiceError("Only players in available status can unregister")

        await player_repo.delete(player.id)

    async def _count_active_registrations(self, user_id: str, all_players: list[Player] | None = None) -> int:
        """Number of the user's Player rows in tournaments not yet COMPLETED —
        the live count the 2-active-registration cap is enforced against."""
        if all_players is None:
            all_players = await player_repo.list_all()
        own_players = [p for p in all_players if p.user_id == user_id]
        if not own_players:
            return 0
        tournaments = await tournament_repo.list_all()
        tournaments_by_id = {t.id: t for t in tournaments}
        count = 0
        for p in own_players:
            tournament = tournaments_by_id.get(p.tournament_id)
            if tournament is not None and tournament.status != TournamentStatus.COMPLETED:
                count += 1
        return count

    async def list_registrations_for_user(self, user_id: str) -> list[PlayerRegistrationEntry]:
        all_players = await player_repo.list_all()
        own_players = [p for p in all_players if p.user_id == user_id]
        tournaments_by_id = {t.id: t for t in await tournament_repo.list_all()}
        entries = []
        for p in own_players:
            tournament = tournaments_by_id.get(p.tournament_id)
            if tournament is None:
                continue
            entries.append(
                PlayerRegistrationEntry(
                    tournament_id=tournament.id,
                    tournament_name=tournament.name,
                    tournament_status=tournament.status,
                    player_id=p.id,
                    player_status=p.status.value,
                    category_id=p.category_id,
                    active=tournament.status != TournamentStatus.COMPLETED,
                )
            )
        return entries

    async def list_directory(self) -> list[PlayerDirectoryEntry]:
        """Admin-only global view — every self-registered-or-otherwise PLAYER
        account, joined with all of their tournament registrations."""
        users = await user_repo.list_all()
        player_users = [u for u in users if u.role == Role.PLAYER]
        if not player_users:
            return []

        all_players = await player_repo.list_all()
        tournaments_by_id = {t.id: t for t in await tournament_repo.list_all()}

        entries = []
        for u in player_users:
            own_players = [p for p in all_players if p.user_id == u.id]
            registrations = []
            active_count = 0
            for p in own_players:
                tournament = tournaments_by_id.get(p.tournament_id)
                if tournament is None:
                    continue
                registrations.append(
                    PlayerDirectoryRegistration(
                        tournament_id=tournament.id,
                        tournament_name=tournament.name,
                        tournament_status=tournament.status,
                        player_id=p.id,
                        player_status=p.status.value,
                        category_id=p.category_id,
                    )
                )
                if tournament.status != TournamentStatus.COMPLETED:
                    active_count += 1
            entries.append(
                PlayerDirectoryEntry(
                    user_id=u.id,
                    email=u.email,
                    full_name=u.full_name,
                    phone_number=u.phone_number,
                    preferred_role=u.preferred_role,
                    photo_url=u.photo_url,
                    active_registration_count=active_count,
                    registrations=registrations,
                )
            )
        return entries

    async def delete_player_account(self, user_id: str) -> None:
        """Admin-only: permanently removes a player's login account and every
        tournament registration they hold. Blocked if any registration has
        already been sold or is currently up for auction — that data belongs
        to a team's roster / auction history and must not silently vanish out
        from under it. (Admin-created players are untouched by this — there's
        no account to delete for those, only Player rows, which already have
        their own delete path.)"""
        user = await user_repo.get(user_id)
        if user is None:
            raise PlayerServiceError("Player account not found")
        if user.role != Role.PLAYER:
            raise PlayerServiceError("Only player accounts can be deleted from the directory")

        all_players = await player_repo.list_all()
        own_players = [p for p in all_players if p.user_id == user_id]
        blocking = [p for p in own_players if p.status in (PlayerStatus.SOLD, PlayerStatus.IN_AUCTION)]
        if blocking:
            tournaments_by_id = {t.id: t for t in await tournament_repo.list_all()}
            names = ", ".join(
                tournaments_by_id[p.tournament_id].name for p in blocking if p.tournament_id in tournaments_by_id
            )
            raise PlayerValidationError(
                f"Can't delete — already sold or currently up for auction in: {names}"
            )

        for p in own_players:
            await player_repo.delete(p.id)

        photo_storage.delete_existing_photo("profiles", user_id)
        await user_repo.delete(user_id)


player_service = PlayerService()
