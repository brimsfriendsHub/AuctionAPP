from __future__ import annotations

import re

from app.data.repositories import category_repo, player_repo
from app.models.dtos import PlayerCreateRequest, PlayerUpdateRequest
from app.models.entities import Player, PlayerStatus

_INDIAN_MOBILE_RE = re.compile(r"^[6-9]\d{9}$")


def is_valid_indian_mobile(phone_number: str) -> bool:
    normalized = re.sub(r"[\s\-]", "", phone_number)
    normalized = re.sub(r"^(\+91|91|0)", "", normalized)
    return bool(_INDIAN_MOBILE_RE.match(normalized))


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



player_service = PlayerService()
