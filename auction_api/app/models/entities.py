"""Core persisted entities (Pydantic models mirrored 1:1 into JSON files)."""
from __future__ import annotations

import secrets
from datetime import datetime, timezone
from enum import StrEnum
from uuid import uuid4

from pydantic import BaseModel, Field


def new_id() -> str:
    return str(uuid4())


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


_JOIN_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # excludes 0/O/1/I to avoid ambiguity


def generate_join_code(length: int = 6) -> str:
    return "".join(secrets.choice(_JOIN_CODE_ALPHABET) for _ in range(length))


class Role(StrEnum):
    ADMIN = "admin"
    TEAM_OWNER = "team_owner"
    PLAYER = "player"


class TournamentStatus(StrEnum):
    DRAFT = "draft"
    TEAMS_LOCKED = "teams_locked"
    AUCTION_IN_PROGRESS = "auction_in_progress"
    COMPLETED = "completed"


class PlayerStatus(StrEnum):
    AVAILABLE = "available"
    IN_AUCTION = "in_auction"
    SOLD = "sold"
    UNSOLD = "unsold"


class PlayerRole(StrEnum):
    WK = "WK"
    BAT = "BAT"
    BOWL = "BOWL"
    AR = "AR"


class AuctionMode(StrEnum):
    MEGA = "mega"
    MINI = "mini"


class BidIncrementRule(BaseModel):
    up_to_amount: float
    increment: float


UNBOUNDED_AMOUNT = 1_000_000_000_000.0  # large finite sentinel — JSON has no Infinity literal

DEFAULT_INCREMENT_LADDER: list[BidIncrementRule] = [
    BidIncrementRule(up_to_amount=20_000, increment=1_000),
    BidIncrementRule(up_to_amount=50_000, increment=2_000),
    BidIncrementRule(up_to_amount=100_000, increment=5_000),
    BidIncrementRule(up_to_amount=UNBOUNDED_AMOUNT, increment=10_000),
]


class Tournament(BaseModel):
    id: str = Field(default_factory=new_id)
    name: str
    status: TournamentStatus = TournamentStatus.DRAFT
    purse_per_team: float = 100_000.0  # defaults to Rs. 1 lakh
    squad_size_max: int = 15
    squad_size_min: int = 11
    main_xi: int = 11
    substitutes: int = 4
    category_min_counts: dict[str, int] = Field(default_factory=dict)
    category_max_counts: dict[str, int] = Field(default_factory=dict)
    increment_ladder: list[BidIncrementRule] = Field(default_factory=lambda: list(DEFAULT_INCREMENT_LADDER))
    timer_seconds: int = 30
    anti_snipe_seconds: int = 5
    auction_mode: AuctionMode = AuctionMode.MEGA
    min_role_counts: dict[str, int] = Field(default_factory=dict)
    team_ids: list[str] = Field(default_factory=list)
    category_ids: list[str] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=utcnow)
    row_version: int = 1


class Category(BaseModel):
    id: str = Field(default_factory=new_id)
    tournament_id: str
    name: str
    display_order: int = 0
    base_price: float = 0.0
    row_version: int = 1


class Team(BaseModel):
    id: str = Field(default_factory=new_id)
    tournament_id: str
    name: str
    owner_user_id: str | None = None
    join_code: str = Field(default_factory=generate_join_code)
    purse_total: float = 0.0
    player_ids: list[str] = Field(default_factory=list)
    row_version: int = 1


class MatchPerformance(BaseModel):
    match_label: str
    runs: int = 0
    wickets: int = 0
    fantasy_points: float = 0.0


class PlayerStats(BaseModel):
    matches_played: int = 0
    runs: int = 0
    wickets: int = 0
    average: float = 0.0
    strike_rate: float = 0.0
    economy: float = 0.0
    fantasy_points_total: float = 0.0
    fantasy_points_avg: float = 0.0
    recent_form: list[MatchPerformance] = Field(default_factory=list)


class Player(BaseModel):
    id: str = Field(default_factory=new_id)
    tournament_id: str
    # `id` identifies this one tournament-registration row (used in photo storage
    # keys, sold_to_team_id references, queue/bid ids, etc.) — it is NOT the same
    # thing as `user_id` below: a single person can hold up to two concurrent
    # Player rows (one per tournament, per the 2-active-registration cap), each
    # with its own `id` but the same `user_id`. `user_id` is what lets
    # register_self/unregister_self and the cap check find "all of this person's
    # rows" across tournaments; `id` alone can't do that.
    user_id: str | None = None  # set only for self-registered players; links back to the owning User
    is_admin_created: bool = True  # False only for rows created via register_self — the provenance flag
    name: str
    category_id: str | None = None  # None = pending admin category assignment (self-registered, not yet gradeable)
    role: PlayerRole = PlayerRole.BAT
    base_price: float | None = None  # None alongside category_id — derived once admin assigns a category
    status: PlayerStatus = PlayerStatus.AVAILABLE
    sold_to_team_id: str | None = None
    sold_price: float | None = None
    photo_url: str | None = None
    rating: int | None = Field(default=None, ge=0, le=100)
    phone_number: str | None = None
    stats: PlayerStats = Field(default_factory=PlayerStats)
    row_version: int = 1


class User(BaseModel):
    id: str = Field(default_factory=new_id)
    email: str
    password_hash: str
    role: Role
    team_id: str | None = None
    reset_token: str | None = None
    reset_token_expires_at: datetime | None = None
    # Profile fields — populated only for role == PLAYER, snapshotted onto each
    # self-registered Player row at registration time (see player_service.register_self).
    full_name: str | None = None
    description: str | None = None
    phone_number: str | None = None
    preferred_role: PlayerRole | None = None
    photo_url: str | None = None
    row_version: int = 1


class Bid(BaseModel):
    id: str = Field(default_factory=new_id)
    player_id: str
    team_id: str
    amount: float
    timestamp: datetime = Field(default_factory=utcnow)


class AuctionStatus(StrEnum):
    NOT_STARTED = "not_started"
    PLAYER_ON_BLOCK = "player_on_block"
    PAUSED = "paused"
    COMPLETED = "completed"


class AuctionState(BaseModel):
    tournament_id: str
    round_number: int = 1
    status: AuctionStatus = AuctionStatus.NOT_STARTED
    current_player_id: str | None = None
    current_highest_bid: float = 0.0
    current_highest_team_id: str | None = None
    timer_ends_at_utc: datetime | None = None
    paused_remaining_seconds: float | None = None
    player_queue: list[str] = Field(default_factory=list)
    unsold_pool: list[str] = Field(default_factory=list)
    sold_player_ids: list[str] = Field(default_factory=list)
    current_player_bid_history: list[Bid] = Field(default_factory=list)
