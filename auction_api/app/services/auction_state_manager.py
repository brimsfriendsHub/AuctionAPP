"""Concurrency-critical live-auction core.

All bid placement/validation happens in-memory here, guarded by a
per-tournament asyncio.Lock so concurrent bids are processed strictly
sequentially (first-valid-bid-wins). State is flushed to
auctionstate_{tournamentId}.json only on player-level transitions
(presented/sold/unsold), not per bid.

MVP scaling limit: this assumes a single Uvicorn worker process — locks and
in-memory session state are not shared across processes.
"""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import timedelta
from typing import Awaitable, Callable

from app.data.repositories import (
    auction_state_store_for,
    bids_repo_for,
    category_repo,
    player_repo,
    team_repo,
    tournament_repo,
)
from app.models.entities import (
    AuctionState,
    AuctionStatus,
    Bid,
    Player,
    PlayerStatus,
    Team,
    Tournament,
    TournamentStatus,
    utcnow,
)
from app.services.roster_rules_engine import roster_rules_engine
from app.services.tournament_service import tournament_service

Broadcaster = Callable[[str, dict, str], Awaitable[None]]


class AuctionError(Exception):
    pass


@dataclass
class BidResult:
    accepted: bool
    reason: str | None = None
    amount: float | None = None


class AuctionStateManager:
    def __init__(self) -> None:
        self._sessions: dict[str, AuctionState] = {}
        self._locks: dict[str, asyncio.Lock] = {}
        self._watchers: dict[str, asyncio.Task] = {}
        self._broadcaster: Broadcaster | None = None

    def set_broadcaster(self, broadcaster: Broadcaster) -> None:
        self._broadcaster = broadcaster

    async def _broadcast(self, tournament_id: str, event: str, data: dict) -> None:
        if self._broadcaster is not None:
            await self._broadcaster(event, data, f"tournament-{tournament_id}")

    def _lock(self, tournament_id: str) -> asyncio.Lock:
        if tournament_id not in self._locks:
            self._locks[tournament_id] = asyncio.Lock()
        return self._locks[tournament_id]

    async def get_state(self, tournament_id: str) -> AuctionState:
        if tournament_id not in self._sessions:
            stored = await auction_state_store_for(tournament_id).load()
            self._sessions[tournament_id] = stored or AuctionState(tournament_id=tournament_id)
        return self._sessions[tournament_id]

    async def _persist(self, tournament_id: str) -> None:
        state = self._sessions[tournament_id]
        await auction_state_store_for(tournament_id).save(state)

    async def broadcast_state_sync(self, tournament_id: str) -> None:
        """Nudge everyone in the room to re-sync — used when something outside
        the auction state itself changed (e.g. the tournament just started)."""
        state = await self.get_state(tournament_id)
        await self._broadcast(tournament_id, "auction_state_sync", state.model_dump(mode="json"))

    # ---- queue management -------------------------------------------------

    async def set_queue(self, tournament_id: str, player_ids: list[str]) -> AuctionState:
        async with self._lock(tournament_id):
            state = await self.get_state(tournament_id)
            state.player_queue = list(player_ids)
            await self._persist(tournament_id)
            return state

    async def reorder_queue(self, tournament_id: str, ordered_player_ids: list[str]) -> AuctionState:
        async with self._lock(tournament_id):
            state = await self.get_state(tournament_id)
            if set(ordered_player_ids) != set(state.player_queue):
                raise AuctionError("Reordered list must contain exactly the same players as the current queue")
            state.player_queue = ordered_player_ids
            await self._persist(tournament_id)
        await self._broadcast(tournament_id, "queue_updated", {"player_queue": ordered_player_ids})
        return state

    async def start_next_round(self, tournament_id: str) -> AuctionState:
        async with self._lock(tournament_id):
            state = await self.get_state(tournament_id)
            if state.player_queue:
                raise AuctionError("Current round's queue is not empty yet")
            if not state.unsold_pool:
                raise AuctionError("No unsold players to re-queue")

            requeued_ids = state.unsold_pool
            state.unsold_pool = []
            state.player_queue = requeued_ids
            state.round_number += 1
            state.status = AuctionStatus.NOT_STARTED

            for player_id in requeued_ids:
                player = await player_repo.get(player_id)
                if player is not None:
                    player.status = PlayerStatus.AVAILABLE
                    await player_repo.update(player)

            await self._persist(tournament_id)
        await self._broadcast(
            tournament_id, "queue_updated", {"player_queue": requeued_ids, "round_number": state.round_number}
        )
        return state

    # ---- presenting a player ------------------------------------------------

    async def present_player(self, tournament_id: str) -> Player:
        async with self._lock(tournament_id):
            state = await self.get_state(tournament_id)
            if state.status in (AuctionStatus.PLAYER_ON_BLOCK, AuctionStatus.PAUSED):
                raise AuctionError("A player is already on the block — resolve them first")
            if state.status == AuctionStatus.COMPLETED:
                raise AuctionError("Auction has already ended")
            if not state.player_queue:
                raise AuctionError("Player queue is empty")

            tournament = await tournament_repo.get(tournament_id)
            if tournament is None:
                raise AuctionError(f"Tournament {tournament_id} not found")

            player_id = state.player_queue.pop(0)
            player = await player_repo.get(player_id)
            if player is None:
                raise AuctionError(f"Player {player_id} not found")

            player.status = PlayerStatus.IN_AUCTION
            await player_repo.update(player)

            state.status = AuctionStatus.PLAYER_ON_BLOCK
            state.current_player_id = player_id
            state.current_highest_bid = 0.0
            state.current_highest_team_id = None
            state.current_player_bid_history = []
            state.timer_ends_at_utc = utcnow() + timedelta(seconds=tournament.timer_seconds)
            state.paused_remaining_seconds = None
            await self._persist(tournament_id)

        self._start_watcher(tournament_id)
        await self._broadcast(
            tournament_id,
            "player_presented",
            {
                "player_id": player.id,
                "name": player.name,
                "category_id": player.category_id,
                "base_price": player.base_price,
                "timer_seconds": tournament.timer_seconds,
                "timer_ends_at_utc": state.timer_ends_at_utc.isoformat(),
            },
        )
        return player

    # ---- bidding --------------------------------------------------------

    def _next_required_bid(self, tournament: Tournament, current_highest_bid: float, base_price: float) -> float:
        if current_highest_bid <= 0:
            return base_price
        for rule in sorted(tournament.increment_ladder, key=lambda r: r.up_to_amount):
            if current_highest_bid < rule.up_to_amount:
                return current_highest_bid + rule.increment
        return current_highest_bid + tournament.increment_ladder[-1].increment

    def _round_to_step(self, amount: float, step: float) -> float:
        return round(amount / step) * step

    def _resolve_custom_bid(
        self, minimum_amount: float, custom_amount: float, round_to: float | None
    ) -> BidResult | float:
        """Rounds/clamps a bidder-supplied custom amount, or returns a rejection.

        The client's amount/rounding choice is advisory only — this is the
        authoritative check, mirroring the rest of this file's trust model.
        """
        step = round_to if round_to in (10_000, 100_000) else 10_000
        rounded = self._round_to_step(custom_amount, step)

        if rounded < minimum_amount:
            return BidResult(
                accepted=False, reason=f"Custom bid must be at least {minimum_amount:,.0f} (the next required bid)"
            )
        return rounded

    async def place_bid(
        self,
        tournament_id: str,
        team_id: str,
        custom_amount: float | None = None,
        round_to: float | None = None,
    ) -> BidResult:
        async with self._lock(tournament_id):
            state = await self.get_state(tournament_id)
            if state.status != AuctionStatus.PLAYER_ON_BLOCK or state.current_player_id is None:
                return BidResult(accepted=False, reason="No player is currently on the block")
            if state.timer_ends_at_utc and utcnow() >= state.timer_ends_at_utc:
                return BidResult(accepted=False, reason="Bidding has closed for this player")
            if team_id == state.current_highest_team_id:
                return BidResult(accepted=False, reason="Your team is already the highest bidder")

            tournament = await tournament_repo.get(tournament_id)
            player = await player_repo.get(state.current_player_id)
            team = await team_repo.get(team_id)
            if tournament is None or player is None or team is None:
                return BidResult(accepted=False, reason="Auction data not found")

            required_amount = self._next_required_bid(tournament, state.current_highest_bid, player.base_price)

            if custom_amount is not None:
                resolved = self._resolve_custom_bid(required_amount, custom_amount, round_to)
                if isinstance(resolved, BidResult):
                    return resolved
                required_amount = resolved

            all_players = await player_repo.list_all()
            team_players = [p for p in all_players if p.id in team.player_ids]
            purse_spent = sum(p.sold_price or 0.0 for p in team_players)
            purse_remaining = team.purse_total - purse_spent

            all_categories = await category_repo.list_all()
            tournament_categories = [c for c in all_categories if c.tournament_id == tournament_id]

            violation = roster_rules_engine.validate_bid(
                team,
                tournament,
                player.category_id,
                team_players,
                purse_remaining,
                required_amount,
                tournament_categories,
            )
            if violation is not None:
                return BidResult(accepted=False, reason=violation.reason)

            state.current_highest_bid = required_amount
            state.current_highest_team_id = team_id
            state.current_player_bid_history.append(Bid(player_id=player.id, team_id=team_id, amount=required_amount))

            # Every accepted bid restarts the clock at the full per-player timer,
            # not just a near-expiry anti-snipe nudge.
            state.timer_ends_at_utc = utcnow() + timedelta(seconds=tournament.timer_seconds)

            await self._persist(tournament_id)
            timer_ends_at_utc = state.timer_ends_at_utc

        await self._broadcast(
            tournament_id,
            "bid_updated",
            {
                "team_id": team_id,
                "amount": required_amount,
                "timer_ends_at_utc": timer_ends_at_utc.isoformat() if timer_ends_at_utc else None,
            },
        )
        return BidResult(accepted=True, amount=required_amount)

    # ---- timer watcher / resolution --------------------------------------

    def _start_watcher(self, tournament_id: str) -> None:
        existing = self._watchers.get(tournament_id)
        if existing is not None and not existing.done():
            existing.cancel()
        self._watchers[tournament_id] = asyncio.create_task(self._watch_and_resolve(tournament_id))

    async def _watch_and_resolve(self, tournament_id: str) -> None:
        while True:
            async with self._lock(tournament_id):
                state = await self.get_state(tournament_id)
                if state.status != AuctionStatus.PLAYER_ON_BLOCK or state.timer_ends_at_utc is None:
                    return
                deadline = state.timer_ends_at_utc

            remaining = (deadline - utcnow()).total_seconds()
            if remaining > 0:
                await asyncio.sleep(remaining)

            async with self._lock(tournament_id):
                state = await self.get_state(tournament_id)
                if state.status != AuctionStatus.PLAYER_ON_BLOCK:
                    return
                if state.timer_ends_at_utc != deadline:
                    continue  # anti-snipe extended the timer — loop and wait again

            await self._resolve_current_player(tournament_id)
            return

    async def force_resolve(self, tournament_id: str) -> None:
        """Admin override to resolve the current player immediately."""
        await self._resolve_current_player(tournament_id)

    async def end_auction(self, tournament_id: str) -> AuctionState:
        """Admin override to end the whole auction early. Whoever is on the
        block gets resolved with their current highest bid first; any
        remaining queued/unsold players are simply left un-auctioned."""
        state = await self.get_state(tournament_id)
        if state.status in (AuctionStatus.PLAYER_ON_BLOCK, AuctionStatus.PAUSED):
            await self._resolve_current_player(tournament_id)

        async with self._lock(tournament_id):
            state = await self.get_state(tournament_id)
            if state.status == AuctionStatus.COMPLETED:
                return state
            state.status = AuctionStatus.COMPLETED
            state.timer_ends_at_utc = None
            await self._persist(tournament_id)

        await tournament_service.set_status(tournament_id, TournamentStatus.COMPLETED)
        await self._broadcast(tournament_id, "auction_state_sync", state.model_dump(mode="json"))
        return state

    async def _resolve_current_player(self, tournament_id: str) -> None:
        async with self._lock(tournament_id):
            state = await self.get_state(tournament_id)
            if state.current_player_id is None:
                return
            player = await player_repo.get(state.current_player_id)
            if player is None:
                return

            sold = state.current_highest_team_id is not None
            winning_team: Team | None = None

            if sold:
                player.status = PlayerStatus.SOLD
                player.sold_to_team_id = state.current_highest_team_id
                player.sold_price = state.current_highest_bid
                await player_repo.update(player)

                winning_team = await team_repo.get(state.current_highest_team_id)
                winning_team.player_ids.append(player.id)
                await team_repo.update(winning_team)

                state.sold_player_ids.append(player.id)

                bids_repo = bids_repo_for(tournament_id)
                for bid in state.current_player_bid_history:
                    await bids_repo.add(bid)
            else:
                player.status = PlayerStatus.UNSOLD
                await player_repo.update(player)
                state.unsold_pool.append(player.id)

            state.current_player_id = None
            state.current_highest_bid = 0.0
            state.current_highest_team_id = None
            state.current_player_bid_history = []
            state.timer_ends_at_utc = None
            state.status = (
                AuctionStatus.COMPLETED
                if not state.player_queue and not state.unsold_pool
                else AuctionStatus.NOT_STARTED
            )
            await self._persist(tournament_id)
            just_completed = state.status == AuctionStatus.COMPLETED

        if just_completed:
            await tournament_service.set_status(tournament_id, TournamentStatus.COMPLETED)

        if sold and winning_team is not None:
            purse_spent = sum(
                p.sold_price or 0.0 for p in await player_repo.list_all() if p.id in winning_team.player_ids
            )
            await self._broadcast(
                tournament_id,
                "player_sold",
                {"player_id": player.id, "team_id": winning_team.id, "amount": player.sold_price},
            )
            await self._broadcast(
                tournament_id,
                "team_purse_updated",
                {"team_id": winning_team.id, "purse_remaining": winning_team.purse_total - purse_spent},
            )
        else:
            await self._broadcast(tournament_id, "player_unsold", {"player_id": player.id})

    # ---- pause/resume -----------------------------------------------------

    async def pause_timer(self, tournament_id: str) -> None:
        async with self._lock(tournament_id):
            state = await self.get_state(tournament_id)
            if state.status != AuctionStatus.PLAYER_ON_BLOCK or state.timer_ends_at_utc is None:
                return
            state.paused_remaining_seconds = max(0.0, (state.timer_ends_at_utc - utcnow()).total_seconds())
            state.timer_ends_at_utc = None
            state.status = AuctionStatus.PAUSED
            await self._persist(tournament_id)
        await self._broadcast(tournament_id, "auction_state_sync", (await self.get_state(tournament_id)).model_dump(mode="json"))

    async def resume_timer(self, tournament_id: str) -> None:
        async with self._lock(tournament_id):
            state = await self.get_state(tournament_id)
            if state.status != AuctionStatus.PAUSED or state.paused_remaining_seconds is None:
                return
            state.timer_ends_at_utc = utcnow() + timedelta(seconds=state.paused_remaining_seconds)
            state.paused_remaining_seconds = None
            state.status = AuctionStatus.PLAYER_ON_BLOCK
            await self._persist(tournament_id)
        self._start_watcher(tournament_id)
        await self._broadcast(tournament_id, "auction_state_sync", (await self.get_state(tournament_id)).model_dump(mode="json"))


auction_state_manager = AuctionStateManager()
