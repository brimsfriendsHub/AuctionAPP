import { Injectable } from '@angular/core';
import { Socket, io } from 'socket.io-client';
import { Subject } from 'rxjs';
import {
  AuctionState,
  BidRejectedEvent,
  BidUpdatedEvent,
  PlayerPresentedEvent,
  PlayerSoldEvent,
  PlayerUnsoldEvent,
  PresenceUpdatedEvent,
  TeamPurseUpdatedEvent,
} from '../models/auction.model';
import { AuthService } from './auth.service';
import { environment } from '../../../environments/environment';

/** Angular's single integration point with the /auction Socket.IO namespace. */
@Injectable({ providedIn: 'root' })
export class AuctionSocketService {
  private socket: Socket | null = null;
  private currentTournamentId: string | null = null;

  readonly auctionStateSync$ = new Subject<AuctionState>();
  readonly playerPresented$ = new Subject<PlayerPresentedEvent>();
  readonly bidUpdated$ = new Subject<BidUpdatedEvent>();
  readonly bidRejected$ = new Subject<BidRejectedEvent>();
  readonly playerSold$ = new Subject<PlayerSoldEvent>();
  readonly playerUnsold$ = new Subject<PlayerUnsoldEvent>();
  readonly teamPurseUpdated$ = new Subject<TeamPurseUpdatedEvent>();
  readonly queueUpdated$ = new Subject<{ player_queue: string[] }>();
  readonly presenceUpdated$ = new Subject<PresenceUpdatedEvent>();

  constructor(private auth: AuthService) {}

  connectAndJoin(tournamentId: string): void {
    this.currentTournamentId = tournamentId;
    const token = this.auth.session?.token;

    this.socket = io(`${environment.apiUrl}/auction`, {
      path: '/socket.io',
      auth: { token },
      transports: ['websocket'],
    });

    this.socket.on('connect', () => this.joinAuction());
    this.socket.on('auction_state_sync', (data: AuctionState) => this.auctionStateSync$.next(data));
    this.socket.on('player_presented', (data: PlayerPresentedEvent) => this.playerPresented$.next(data));
    this.socket.on('bid_updated', (data: BidUpdatedEvent) => this.bidUpdated$.next(data));
    this.socket.on('bid_rejected', (data: BidRejectedEvent) => this.bidRejected$.next(data));
    this.socket.on('player_sold', (data: PlayerSoldEvent) => this.playerSold$.next(data));
    this.socket.on('player_unsold', (data: PlayerUnsoldEvent) => this.playerUnsold$.next(data));
    this.socket.on('team_purse_updated', (data: TeamPurseUpdatedEvent) => this.teamPurseUpdated$.next(data));
    this.socket.on('queue_updated', (data: { player_queue: string[] }) => this.queueUpdated$.next(data));
    this.socket.on('presence_updated', (data: PresenceUpdatedEvent) => this.presenceUpdated$.next(data));
  }

  private joinAuction(): void {
    if (this.currentTournamentId) {
      this.socket?.emit('join_auction', { tournament_id: this.currentTournamentId });
    }
  }

  presentPlayer(): void {
    this.emitWithTournament('present_player');
  }

  placeBid(customAmount?: number, roundTo?: number): void {
    this.socket?.emit('place_bid', {
      tournament_id: this.currentTournamentId,
      amount: customAmount,
      round_to: roundTo,
    });
  }

  reorderQueue(playerIds: string[]): void {
    this.socket?.emit('reorder_queue', {
      tournament_id: this.currentTournamentId,
      player_ids: playerIds,
    });
  }

  pauseTimer(): void {
    this.emitWithTournament('pause_timer');
  }

  resumeTimer(): void {
    this.emitWithTournament('resume_timer');
  }

  forceResolve(): void {
    this.emitWithTournament('force_resolve');
  }

  startNextRound(): void {
    this.emitWithTournament('start_next_round');
  }

  endAuction(): void {
    this.emitWithTournament('end_auction');
  }

  disconnect(): void {
    this.socket?.disconnect();
    this.socket = null;
  }

  private emitWithTournament(event: string): void {
    this.socket?.emit(event, { tournament_id: this.currentTournamentId });
  }
}
