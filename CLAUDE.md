# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project overview

A live sports-auction web app (cricket-team-auction flavored: purses, squads, categories, roles). Two independent
projects in one repo, run separately during development:

- `auction_api/` — FastAPI backend, Python, JSON-file persistence, Socket.IO for the live-bidding room.
- `auction-app-client/` — Angular 19 frontend, standalone components, lazy-loaded routes.

The frontend dev server proxies `/api`, `/media`, and `/socket.io` to the backend at `127.0.0.1:8000`
(`auction-app-client/proxy.conf.json`) — always run both together for end-to-end work.

## Commands

### Backend (`auction_api/`)

```bash
# from auction_api/, with venv activated
uvicorn app.main:socket_app --reload --port 8000
```

The app object is `socket_app` (a Socket.IO ASGI wrapper around the FastAPI app), not `fastapi_app` — using
the latter with uvicorn will serve HTTP but silently drop all `/socket.io` traffic.

There is no test suite yet (`auction_api/tests/` is empty) and no lint config — `pytest`, `pytest-asyncio`, and
`httpx` are installed as dependencies for when tests are added.

A bootstrap admin (`admin@auction.local` / `admin123`) is auto-created on every server startup if no admin user
exists yet (`auth_service.ensure_bootstrap_admin()`, called from `main.py`'s startup hook) — this isn't limited to
the demo scripts below.

Demo/seed data scripts (destructive — they overwrite `app_data/*.json`):
```bash
python setup_live_demo.py          # 4-team scenario, admin@auction.local / admin123
python setup_live_demo_5teams.py   # 5-team scenario
python clear_dummy_data.py
```

### Frontend (`auction-app-client/`)

```bash
npm start          # ng serve, proxied to backend per proxy.conf.json
npm run build       # ng build -> dist/auction-app-client
npm test            # ng test (Karma/Jasmine)
```

To run a single spec file, use Angular CLI's `--include`, e.g.
`ng test --include='**/auth.guard.spec.ts'`.

## Architecture

### Persistence: JSON files, not a database

`auction_api/app/data/json_repository.py` implements `JsonRepository[T]` (one JSON file per entity type, e.g.
`teams.json`, `players.json`) and `SingleJsonStore[T]` (one JSON file per single object, used for auction
snapshots). All writes are atomic (write to `.tmp`, `os.replace`) and guarded by a per-file `asyncio.Lock`, so
concurrent writes to the same file can't interleave/corrupt it — but different files never block each other.
`auction_api/app/data/repositories.py` wires up the singleton repo instances and per-tournament factories
(`bids_repo_for`, `auction_state_store_for`). All data lives under `auction_api/app/app_data/`.

Optimistic-concurrency `row_version` is bumped on every `JsonRepository.update()`.

Player photos are the one exception to JSON-only persistence: they're stored as files under
`auction_api/app/media/players/` and served via `StaticFiles` at `/media` (see `routers/players.py`).

All config (JWT secret, CORS origins, media path) is hardcoded in source — there's no `.env`/environment-based
config layer to look for.

### Live auction: in-memory authority, JSON as snapshot

`auction_api/app/services/auction_state_manager.py` (`AuctionStateManager`) is the concurrency-critical core.
All bid placement/validation happens **in memory**, guarded by a per-tournament `asyncio.Lock` so bids are
processed strictly sequentially (first-valid-bid-wins). State is only flushed to
`app_data/auctionstate_{tournamentId}.json` on player-level transitions (presented/sold/unsold) — not per bid.

**MVP scaling limit** (called out explicitly in that file): this assumes a single Uvicorn worker process — locks
and in-memory session state are not shared across processes. Do not assume horizontal scalability without
addressing this.

Per-bid flow: `place_bid` recomputes the required next bid server-side from the tournament's increment ladder
(`Tournament.increment_ladder`), validates any client-supplied custom amount/rounding (advisory only — server is
authoritative), then re-validates roster/budget rules via `roster_rules_engine` before accepting. Accepting a bid
always resets the timer to the full per-player duration (not just an anti-snipe nudge). A background
`asyncio.Task` (`_watch_and_resolve`) sleeps until the timer deadline and auto-resolves the player unless the
deadline has since moved (extended by a later bid).

`roster_rules_engine.py` (`RosterRulesEngine`) is the single source of truth for squad-capacity, category-capacity,
and afford-a-bid rules. The purse-reserve check is category-quota-based: for every category with a configured max
(`Tournament.category_max_counts`), it reserves (remaining unfilled slots in that category) x (that category's
`base_price`), summed across all categories — the exact cost of completing every category quota from the team's
*current* composition, not a cross-category cheapest-remaining-player guess. A bid is rejected if it would leave
the team's purse below that reserve. The Angular client mirrors this math (`maxAffordableBid` in
`live-auction.component.ts`) for instant UI feedback only — it is never trusted; every rule is re-checked
server-side on every bid under the lock. The live-auction bid button also proactively disables itself (with a
distinct message) when the team has already filled the current player's category or its overall squad size max,
mirroring `has_category_capacity`/`has_squad_capacity` — previously these were only enforced as a post-click
server rejection.

### Real-time transport: Socket.IO `/auction` namespace

`auction_api/app/sockets/auction_namespace.py` is the only consumer of `AuctionStateManager`'s mutating methods
over the wire. Auth happens at `connect` time via a JWT passed in the Socket.IO `auth` payload (not headers) —
`_sessions[sid]` then tracks `{user_id, role, team_id, tournament_id}` for the life of the connection. Rooms are
per-tournament (`tournament-{id}`); admin-only events (`present_player`, `reorder_queue`, `pause_timer`,
`resume_timer`, `force_resolve`, `end_auction`, `start_next_round`) check `role == Role.ADMIN` inline before
delegating to the manager. `place_bid` requires `role == Role.TEAM_OWNER` with a `team_id`. The manager's
`set_broadcaster` hook is wired to `sio.emit` here, keeping `auction_state_manager.py` itself transport-agnostic.

On the client, `auction-app-client/src/app/core/services/auction-socket.service.ts` is the single integration
point with this namespace — components never touch `socket.io-client` directly.

### Auth

JWT-based (`auction_api/app/auth/jwt_handler.py`), single static dev secret (`SECRET_KEY`, explicitly marked
MVP-only, no rotation). Claims carry `sub` (user id), `role`, and `team_id`. `auction_api/app/auth/dependencies.py`
exposes `get_current_user` and `require_role(*roles)` as FastAPI dependencies for REST routes; the Socket.IO
namespace decodes the same token independently at connect time. Two roles only: `admin` and `team_owner`
(`Role` enum in `models/entities.py`). Team owners join a tournament via a `join_code` on the `Team` entity.

CORS in `main.py` allows `"*"` alongside explicit `localhost` origins with `allow_credentials=True` — a likely
leftover from dev debugging rather than an intentional prod setting; tighten this before any non-local deployment.

### Models

`auction_api/app/models/entities.py` — persisted Pydantic models (mirrored 1:1 into JSON files): `Tournament`,
`Category`, `Team`, `Player`, `User`, `Bid`, `AuctionState`. `auction_api/app/models/dtos.py` — request/response
shapes for the REST API, kept separate from persisted entities.

Key tournament-configurable rules live on `Tournament`: `increment_ladder` (bid step size by price band),
`squad_size_min/max`, `category_min_counts`/`category_max_counts`, `timer_seconds`, `auction_mode` (mega/mini).
Each `Category` also carries its own `base_price` floor — players in that category must be created/imported at or
above it (enforced server-side in `player_service.py` and `player_import_service.py`).

`auction_api/app/services/player_import_service.py` bulk-imports players from CSV/JSON/Excel (`pandas` +
`openpyxl`), normalizing role aliases (wk/bat/bowl/ar) before writing through the player/category repos.

### Frontend structure

Standalone Angular components (no NgModules), lazy-loaded per route in `app.routes.ts`. Route groups mirror the
domain: `admin/*` (tournament/category/player/team management + auction control, `roleGuard('admin')`),
`auction-room/live-auction` (the live bidding room, `authGuard`), `team-dashboard/my-squad`, `tournament-results`,
and `auth/*` (login/signup/join-by-code). `core/services/api.service.ts` wraps all REST calls;
`core/services/auction-socket.service.ts` wraps the Socket.IO namespace; `core/interceptors/auth.interceptor.ts`
attaches the JWT to outgoing HTTP requests.
