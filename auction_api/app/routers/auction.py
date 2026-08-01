from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.auth.dependencies import get_current_user, require_role
from app.models.entities import AuctionState, PlayerStatus, Role, TournamentStatus
from app.services.auction_state_manager import AuctionError, auction_state_manager
from app.services.player_service import player_service
from app.services.tournament_service import tournament_service

router = APIRouter(prefix="/api/tournaments/{tournament_id}/auction", tags=["auction"])


class SetQueueRequest(BaseModel):
    player_ids: list[str]


@router.get("/state", response_model=AuctionState, dependencies=[Depends(get_current_user)])
async def get_state(tournament_id: str) -> AuctionState:
    return await auction_state_manager.get_state(tournament_id)


@router.put("/queue", response_model=AuctionState, dependencies=[Depends(require_role(Role.ADMIN))])
async def set_queue(tournament_id: str, req: SetQueueRequest) -> AuctionState:
    available = await player_service.list_for_tournament(tournament_id, PlayerStatus.AVAILABLE)
    available_ids = {p.id for p in available}
    if not set(req.player_ids).issubset(available_ids):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Queue may only contain players currently in 'available' status for this tournament",
        )
    return await auction_state_manager.set_queue(tournament_id, req.player_ids)


@router.post("/start", response_model=AuctionState, dependencies=[Depends(require_role(Role.ADMIN))])
async def start_auction(tournament_id: str) -> AuctionState:
    await tournament_service.set_status(tournament_id, TournamentStatus.AUCTION_IN_PROGRESS)
    state = await auction_state_manager.get_state(tournament_id)
    if state.player_queue and not state.current_player_id:
        try:
            await auction_state_manager.present_player(tournament_id)
        except Exception:
            await auction_state_manager.broadcast_state_sync(tournament_id)
    else:
        await auction_state_manager.broadcast_state_sync(tournament_id)
    return await auction_state_manager.get_state(tournament_id)
