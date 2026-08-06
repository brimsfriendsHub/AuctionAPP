from __future__ import annotations

import os

import socketio
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routers import auction, auth, players, teams, tournaments, users
from app.services.auth_service import auth_service
from app.sockets.auction_namespace import sio

fastapi_app = FastAPI(title="Auction API")

_default_origins = ["http://localhost:4200", "http://127.0.0.1:4200"]
_env_origins = os.environ.get("ALLOWED_ORIGINS")
allow_origins = [o.strip() for o in _env_origins.split(",")] if _env_origins else _default_origins

fastapi_app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

fastapi_app.include_router(auth.router)
fastapi_app.include_router(tournaments.router)
fastapi_app.include_router(teams.router)
fastapi_app.include_router(players.router)
fastapi_app.include_router(auction.router)
fastapi_app.include_router(users.router)


@fastapi_app.on_event("startup")
async def on_startup() -> None:
    await auth_service.ensure_bootstrap_admin()


@fastapi_app.get("/api/health")
async def health() -> dict:
    return {"status": "ok"}


socket_app = socketio.ASGIApp(sio, other_asgi_app=fastapi_app, socketio_path="socket.io")
