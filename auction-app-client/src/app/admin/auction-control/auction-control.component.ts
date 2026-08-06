import { Component, OnDestroy, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { Subscription } from 'rxjs';
import { ApiService } from '../../core/services/api.service';
import { AuctionSocketService } from '../../core/services/auction-socket.service';
import { AuctionState, PresenceUpdatedEvent } from '../../core/models/auction.model';
import { Team } from '../../core/models/team.model';
import { Player } from '../../core/models/player.model';
import { Category, Tournament } from '../../core/models/tournament.model';
import { cardInOutAnimation } from '../../shared/animations/card.animations';
import { playerBlurb } from '../../shared/utils/player-blurb';
import { PlayerCardDeckComponent } from '../../shared/components/player-card-deck/player-card-deck.component';

@Component({
  selector: 'app-auction-control',
  standalone: true,
  imports: [CommonModule, RouterLink, PlayerCardDeckComponent],
  templateUrl: './auction-control.component.html',
  animations: [cardInOutAnimation],
})
export class AuctionControlComponent implements OnInit, OnDestroy {
  tournamentId!: string;
  tournament: Tournament | null = null;
  state: AuctionState | null = null;
  presence: PresenceUpdatedEvent | null = null;
  teams: Team[] = [];
  players: Player[] = [];
  categories: Category[] = [];
  currentPlayer: Player | null = null;
  bidLog: { teamName: string; amount: number }[] = [];
  startingAuction = false;
  endingAuction = false;
  isAnimatingNext = false;
  cardStatus: 'in_auction' | 'sold' | 'unsold' = 'in_auction';
  lastSoldPrice: number | null = null;
  lastSoldTeamName: string | null = null;

  private subs: Subscription[] = [];

  constructor(private route: ActivatedRoute, private api: ApiService, public socket: AuctionSocketService) {}

  ngOnInit(): void {
    this.tournamentId = this.route.snapshot.paramMap.get('id')!;
    this.refreshTournament();
    this.api.listTeams(this.tournamentId).subscribe((t) => (this.teams = t));
    this.api.listPlayers(this.tournamentId).subscribe((p) => (this.players = p));
    this.api.listCategories(this.tournamentId).subscribe((c) => (this.categories = c));

    this.socket.connectAndJoin(this.tournamentId);

    this.subs.push(
      this.socket.auctionStateSync$.subscribe((s) => {
        this.state = s;
        this.currentPlayer = s.current_player_id
          ? this.players.find((p) => p.id === s.current_player_id) ?? this.currentPlayer
          : null;
        this.endingAuction = false;
        this.refreshTournament();
      }),
      this.socket.presenceUpdated$.subscribe((p) => (this.presence = p)),
      this.socket.playerPresented$.subscribe((e) => {
        this.currentPlayer = this.players.find((p) => p.id === e.player_id) ?? null;
        this.bidLog = [];
        this.api.getAuctionState(this.tournamentId).subscribe((s) => (this.state = s));
      }),
      this.socket.bidUpdated$.subscribe((e) => {
        const teamName = this.teams.find((t) => t.id === e.team_id)?.name ?? e.team_id;
        this.bidLog.unshift({ teamName, amount: e.amount });
        this.api.getAuctionState(this.tournamentId).subscribe((s) => (this.state = s));
      }),
      this.socket.playerSold$.subscribe((e) => {
        this.cardStatus = 'sold';
        this.lastSoldPrice = e.amount;
        this.lastSoldTeamName = this.teams.find((t) => t.id === e.team_id)?.name ?? e.team_id;
        setTimeout(() => {
          this.cardStatus = 'in_auction';
          this.currentPlayer = null;
          this.refreshAll();
        }, 2200);
      }),
      this.socket.playerUnsold$.subscribe(() => {
        this.cardStatus = 'unsold';
        setTimeout(() => {
          this.cardStatus = 'in_auction';
          this.currentPlayer = null;
          this.refreshAll();
        }, 1800);
      }),
      this.socket.queueUpdated$.subscribe(() => this.refreshAll())
    );
  }

  refreshAll(): void {
    this.api.listTeams(this.tournamentId).subscribe((t) => (this.teams = t));
    this.api.listPlayers(this.tournamentId).subscribe((p) => (this.players = p));
    this.api.getAuctionState(this.tournamentId).subscribe((s) => (this.state = s));
    this.refreshTournament();
  }

  refreshTournament(): void {
    this.api.getTournament(this.tournamentId).subscribe((t) => (this.tournament = t));
  }

  isTeamOnline(teamId: string): boolean {
    return this.presence?.connected_team_ids.includes(teamId) ?? false;
  }

  get connectedCount(): number {
    return this.presence?.connected_team_ids.length ?? 0;
  }

  startAuction(): void {
    this.startingAuction = true;
    this.api.startAuction(this.tournamentId).subscribe({
      next: () => {
        this.startingAuction = false;
        this.refreshAll();
        setTimeout(() => {
          if (!this.currentPlayer) {
            this.presentPlayer();
          }
        }, 300);
      },
      error: () => (this.startingAuction = false),
    });
  }

  endAuction(): void {
    this.endingAuction = true;
    this.socket.endAuction();
  }

  playerName(id: string | null): string {
    if (!id) return '';
    return this.players.find((p) => p.id === id)?.name ?? id;
  }

  teamName(id: string | null): string {
    if (!id) return '';
    return this.teams.find((t) => t.id === id)?.name ?? id;
  }

  categoryName(id: string | null): string {
    return this.categories.find((c) => c.id === id)?.name ?? '';
  }

  blurb(player: Player): string {
    return playerBlurb(this.categoryName(player.category_id), player.stats);
  }

  get upcomingQueuePlayers(): Player[] {
    if (!this.state?.player_queue) return [];
    return this.state.player_queue
      .map((id) => this.players.find((p) => p.id === id))
      .filter((p): p is Player => p != null && p.id !== this.currentPlayer?.id);
  }

  presentPlayer(): void {
    if (this.currentPlayer) {
      this.isAnimatingNext = true;
      setTimeout(() => {
        this.isAnimatingNext = false;
        this.socket.presentPlayer();
      }, 400);
    } else {
      this.socket.presentPlayer();
    }
  }

  pauseTimer(): void {
    this.socket.pauseTimer();
  }

  resumeTimer(): void {
    this.socket.resumeTimer();
  }

  forceResolve(): void {
    this.socket.forceResolve();
  }

  startNextRound(): void {
    this.socket.startNextRound();
  }

  ngOnDestroy(): void {
    this.subs.forEach((s) => s.unsubscribe());
    this.socket.disconnect();
  }
}
