"""Singleton repository instances, one per entity file."""
from __future__ import annotations

from pathlib import Path

from app.data.json_repository import JsonRepository, SingleJsonStore
from app.models.entities import AuctionState, Bid, Category, Player, Team, Tournament, User

APP_DATA_DIR = Path(__file__).resolve().parent.parent / "app_data"

tournament_repo = JsonRepository(APP_DATA_DIR, "tournaments.json", Tournament)
category_repo = JsonRepository(APP_DATA_DIR, "categories.json", Category)
team_repo = JsonRepository(APP_DATA_DIR, "teams.json", Team)
player_repo = JsonRepository(APP_DATA_DIR, "players.json", Player)
user_repo = JsonRepository(APP_DATA_DIR, "users.json", User)

_bid_repos: dict[str, JsonRepository[Bid]] = {}
_auction_state_stores: dict[str, SingleJsonStore[AuctionState]] = {}


def bids_repo_for(tournament_id: str) -> JsonRepository[Bid]:
    """One append-only bid-audit-log file per tournament."""
    if tournament_id not in _bid_repos:
        _bid_repos[tournament_id] = JsonRepository(APP_DATA_DIR, f"bids_{tournament_id}.json", Bid)
    return _bid_repos[tournament_id]


def auction_state_store_for(tournament_id: str) -> SingleJsonStore[AuctionState]:
    """One snapshot file per tournament, flushed on player-level transitions."""
    if tournament_id not in _auction_state_stores:
        _auction_state_stores[tournament_id] = SingleJsonStore(
            APP_DATA_DIR, f"auctionstate_{tournament_id}.json", AuctionState
        )
    return _auction_state_stores[tournament_id]


def delete_tournament_scoped_files(tournament_id: str) -> None:
    """Remove the per-tournament bids/auction-state JSON files and evict their cached repo/store instances."""
    _bid_repos.pop(tournament_id, None)
    _auction_state_stores.pop(tournament_id, None)
    (APP_DATA_DIR / f"bids_{tournament_id}.json").unlink(missing_ok=True)
    (APP_DATA_DIR / f"auctionstate_{tournament_id}.json").unlink(missing_ok=True)
