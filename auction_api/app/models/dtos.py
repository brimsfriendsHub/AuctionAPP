"""Request/response DTOs — kept separate from persisted entities so API
contracts can evolve independently of storage shape."""
from __future__ import annotations

from pydantic import BaseModel, Field

from app.models.entities import AuctionMode, BidIncrementRule, PlayerRole, PlayerStats, Role, TournamentStatus


class LoginRequest(BaseModel):
    email: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    role: Role
    user_id: str
    team_id: str | None = None


class RegisterRequest(BaseModel):
    email: str
    password: str
    role: Role = Role.TEAM_OWNER  # public signup only ever allows TEAM_OWNER or PLAYER — never ADMIN
    # Player-only profile fields — required by AuthService.register() when role == PLAYER.
    full_name: str | None = None
    description: str | None = None
    phone_number: str | None = None
    preferred_role: PlayerRole | None = None


class UserProfileUpdateRequest(BaseModel):
    full_name: str
    description: str | None = None
    phone_number: str | None = None
    preferred_role: PlayerRole


class ForgotPasswordRequest(BaseModel):
    email: str


class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str


class MessageResponse(BaseModel):
    message: str


class TournamentCreateRequest(BaseModel):
    name: str
    purse_per_team: float = 100_000.0
    squad_size_max: int = 15
    squad_size_min: int = 11
    main_xi: int = 11
    substitutes: int = 4
    timer_seconds: int = 30
    anti_snipe_seconds: int = 5
    auction_mode: AuctionMode = AuctionMode.MEGA


class TournamentRulesUpdateRequest(BaseModel):
    purse_per_team: float
    squad_size_max: int
    squad_size_min: int
    main_xi: int
    substitutes: int
    category_min_counts: dict[str, int] = Field(default_factory=dict)
    category_max_counts: dict[str, int] = Field(default_factory=dict)
    min_role_counts: dict[str, int] = Field(default_factory=dict)
    increment_ladder: list[BidIncrementRule]
    timer_seconds: int
    anti_snipe_seconds: int


class CategoryCreateRequest(BaseModel):
    name: str
    display_order: int = 0
    base_price: float


class CategoryUpdateRequest(BaseModel):
    name: str
    display_order: int = 0
    base_price: float


class TeamCreateRequest(BaseModel):
    name: str
    owner_email: str | None = None
    owner_password: str | None = None


class TeamJoinRequest(BaseModel):
    join_code: str
    email: str
    password: str


class TeamJoinAuthenticatedRequest(BaseModel):
    join_code: str


class PlayerCreateRequest(BaseModel):
    name: str
    category_id: str
    role: PlayerRole
    base_price: float
    rating: int | None = Field(default=None, ge=0, le=100)
    phone_number: str | None = None
    stats: PlayerStats = Field(default_factory=PlayerStats)


class PlayerUpdateRequest(BaseModel):
    name: str
    category_id: str
    role: PlayerRole
    base_price: float
    rating: int | None = Field(default=None, ge=0, le=100)
    phone_number: str | None = None
    stats: PlayerStats


class PlayerImportRow(BaseModel):
    name: str
    category_name: str
    role: str
    base_price: float
    rating: int | None = None
    phone_number: str | None = None
    photo_url: str | None = None
    matches_played: int = 0
    runs: int = 0
    wickets: int = 0
    average: float = 0.0
    strike_rate: float = 0.0
    economy: float = 0.0
    fantasy_points_total: float = 0.0
    fantasy_points_avg: float = 0.0


class ImportRowError(BaseModel):
    row_number: int
    message: str


class BulkImportResult(BaseModel):
    imported_count: int
    errors: list[ImportRowError] = Field(default_factory=list)


class TeamSquadResponse(BaseModel):
    team_id: str
    team_name: str
    tournament_id: str
    purse_total: float
    purse_spent: float
    purse_remaining: float
    player_count: int
    players: list[dict]


class MaxBidResponse(BaseModel):
    team_id: str
    max_affordable_bid: float
    purse_remaining: float
    squad_count: int


class BestXiPlayerEntry(BaseModel):
    player_id: str
    name: str
    role: PlayerRole
    rating: int | None
    sold_price: float | None


class TeamResultEntry(BaseModel):
    team_id: str
    team_name: str
    squad_size: int
    team_score: float
    rank: int | None
    disqualified: bool
    disqualification_reason: str | None
    best_xi: list[BestXiPlayerEntry]


class TournamentResultsResponse(BaseModel):
    tournament_id: str
    auction_mode: AuctionMode
    main_xi: int
    is_final: bool
    teams: list[TeamResultEntry]


class UserProfileResponse(BaseModel):
    user_id: str
    email: str
    role: Role
    full_name: str | None = None
    description: str | None = None
    phone_number: str | None = None
    preferred_role: PlayerRole | None = None
    photo_url: str | None = None


class PlayerRegistrationEntry(BaseModel):
    """One row of the logged-in player's own tournament registrations
    (GET /api/users/me/registrations) — drives Register/Unregister state and the
    2-active-tournament cap on the tournament-list homepage."""

    tournament_id: str
    tournament_name: str
    tournament_status: TournamentStatus
    player_id: str
    player_status: str
    category_id: str | None = None
    active: bool  # tournament_status != COMPLETED — counts toward the 2-active cap


class PlayerDirectoryRegistration(BaseModel):
    tournament_id: str
    tournament_name: str
    tournament_status: TournamentStatus
    player_id: str
    player_status: str
    category_id: str | None = None


class PlayerDirectoryEntry(BaseModel):
    user_id: str
    email: str
    full_name: str | None = None
    phone_number: str | None = None
    preferred_role: PlayerRole | None = None
    photo_url: str | None = None
    active_registration_count: int
    registrations: list[PlayerDirectoryRegistration]


class PlayerDirectoryResponse(BaseModel):
    players: list[PlayerDirectoryEntry]
