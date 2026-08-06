import { Component, OnDestroy, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { Subscription } from 'rxjs';
import { ApiService } from '../../core/services/api.service';
import { AuctionSocketService } from '../../core/services/auction-socket.service';
import { AuthService } from '../../core/services/auth.service';
import { AuctionState, PresenceUpdatedEvent } from '../../core/models/auction.model';
import { Team, TeamSquadResponse } from '../../core/models/team.model';
import { Player } from '../../core/models/player.model';
import { Category, Tournament } from '../../core/models/tournament.model';
import { cardInOutAnimation } from '../../shared/animations/card.animations';
import { playerBlurb } from '../../shared/utils/player-blurb';
import { PlayerCardDeckComponent } from '../../shared/components/player-card-deck/player-card-deck.component';

@Component({
  selector: 'app-live-auction',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, PlayerCardDeckComponent],
  templateUrl: './live-auction.component.html',
  animations: [cardInOutAnimation],
})
export class LiveAuctionComponent implements OnInit, OnDestroy {
  tournamentId!: string;
  myTeamId: string | null = null;
  tournament: Tournament | null = null;
  state: AuctionState | null = null;
  presence: PresenceUpdatedEvent | null = null;
  teams: Team[] = [];
  players: Player[] = [];
  categories: Category[] = [];
  currentPlayer: Player | null = null;
  myTeamSquad: TeamSquadResponse | null = null;
  rejectionMessage = '';
  secondsRemaining = 0;
  customBidAmount: number | null = null;
  customBidRoundTo: 10000 | 100000 = 10000;
  private timerInterval: ReturnType<typeof setInterval> | null = null;

  private subs: Subscription[] = [];

  constructor(
    private route: ActivatedRoute,
    private api: ApiService,
    public socket: AuctionSocketService,
    private auth: AuthService
  ) { }

  ngOnInit(): void {
    this.tournamentId = this.route.snapshot.paramMap.get('id')!;
    this.myTeamId = this.auth.session?.teamId ?? null;

    this.api.getTournament(this.tournamentId).subscribe((t) => (this.tournament = t));
    this.api.listTeams(this.tournamentId).subscribe((t) => (this.teams = t));
    this.api.listPlayers(this.tournamentId).subscribe((p) => (this.players = p));
    this.api.listCategories(this.tournamentId).subscribe((c) => (this.categories = c));
    this.refreshMySquad();

    this.socket.connectAndJoin(this.tournamentId);

    this.subs.push(
      this.socket.presenceUpdated$.subscribe((p) => (this.presence = p)),
      this.socket.auctionStateSync$.subscribe((s) => {
        this.state = s;
        this.currentPlayer = this.players.find((p) => p.id === s.current_player_id) ?? null;
        this.api.getTournament(this.tournamentId).subscribe((t) => (this.tournament = t));
        this.restartCountdown();
      }),
      this.socket.playerPresented$.subscribe((e) => {
        this.currentPlayer = this.players.find((p) => p.id === e.player_id) ?? null;
        this.rejectionMessage = '';
        this.api.getAuctionState(this.tournamentId).subscribe((s) => {
          this.state = s;
          this.restartCountdown();
        });
      }),
      this.socket.bidUpdated$.subscribe(() => {
        this.api.getAuctionState(this.tournamentId).subscribe((s) => {
          this.state = s;
          this.restartCountdown();
        });
      }),
      this.socket.bidRejected$.subscribe((e) => (this.rejectionMessage = e.reason)),
      this.socket.playerSold$.subscribe(() => this.refreshAll()),
      this.socket.playerUnsold$.subscribe(() => this.refreshAll()),
      this.socket.teamPurseUpdated$.subscribe(() => {
        this.api.listTeams(this.tournamentId).subscribe((t) => (this.teams = t));
        this.refreshMySquad();
      })
    );
  }

  refreshAll(): void {
    this.currentPlayer = null;
    this.rejectionMessage = '';
    this.api.listTeams(this.tournamentId).subscribe((t) => (this.teams = t));
    this.api.listPlayers(this.tournamentId).subscribe((p) => (this.players = p));
    this.refreshMySquad();
    this.api.getAuctionState(this.tournamentId).subscribe((s) => {
      this.state = s;
      this.restartCountdown();
    });
  }

  private refreshMySquad(): void {
    if (!this.myTeamId) return;
    this.api.getSquad(this.myTeamId).subscribe((s) => (this.myTeamSquad = s));
  }

  private restartCountdown(): void {
    if (this.timerInterval) {
      clearInterval(this.timerInterval);
      this.timerInterval = null;
    }
    if (this.state?.status === 'paused') {
      this.secondsRemaining = Math.round(this.state.paused_remaining_seconds ?? 0);
      return;
    }
    if (!this.state?.timer_ends_at_utc) {
      this.secondsRemaining = 0;
      return;
    }
    const deadline = new Date(this.state.timer_ends_at_utc).getTime();
    const tick = () => {
      this.secondsRemaining = Math.max(0, Math.round((deadline - Date.now()) / 1000));
    };
    tick();
    this.timerInterval = setInterval(tick, 250);
  }

  teamName(id: string | null): string {
    if (!id) return '';
    return this.teams.find((t) => t.id === id)?.name ?? id;
  }

  myTeam(): Team | null {
    return this.teams.find((t) => t.id === this.myTeamId) ?? null;
  }

  categoryName(id: string | null): string {
    return this.categories.find((c) => c.id === id)?.name ?? '';
  }

  isTeamOnline(teamId: string): boolean {
    return this.presence?.connected_team_ids.includes(teamId) ?? false;
  }

  teamCategoryCount(teamId: string, categoryId: string): number {
    return this.players.filter((p) => p.sold_to_team_id === teamId && p.category_id === categoryId).length;
  }

  get nextBidAmount(): number {
    if (!this.currentPlayer || !this.state) return 0;
    const current = this.state.current_highest_bid;
    if (current <= 0) return this.currentPlayer.base_price ?? 0;
    const ladder = this.tournament?.increment_ladder?.length
      ? this.tournament.increment_ladder
      : [
        { up_to_amount: 20000, increment: 5000 },
        { up_to_amount: 50000, increment: 10000 },
        { up_to_amount: 100000, increment: 25000 },
        { up_to_amount: 1000000000000, increment: 50000 },
      ];
    const sorted = [...ladder].sort((a, b) => a.up_to_amount - b.up_to_amount);
    const rule = sorted.find((r) => current < r.up_to_amount);
    const inc = rule ? rule.increment : sorted[sorted.length - 1]?.increment || 10000;
    return current + inc;
  }

  /** Mirrors the server's reserve rule: sum, over every category with a
   * configured max, of (remaining unfilled slots in that category) x (that
   * category's base price) — the exact cost of completing every category
   * quota, not a cross-category cheapest-remaining-player guess. */
  get maxAffordableBid(): number {
    if (!this.myTeamSquad || !this.tournament || !this.myTeamId) return 0;
    const purseRemaining = this.myTeamSquad.purse_remaining;
    let reserve = 0;
    for (const c of this.categories) {
      const maxForCategory = this.tournament.category_max_counts[c.id];
      if (maxForCategory === undefined || maxForCategory === null) continue;
      const currentCount = this.teamCategoryCount(this.myTeamId, c.id);
      const remainingSlots = Math.max(0, maxForCategory - currentCount);
      reserve += remainingSlots * c.base_price;
    }
    return Math.max(0, purseRemaining - reserve);
  }

  get canAffordNextBid(): boolean {
    return this.nextBidAmount <= this.maxAffordableBid;
  }

  /** Max players my team may still hold in the current player's category, per the
   * tournament's category_max_counts rule set in Tournament Manage → Rules. undefined
   * means no cap was configured for that category (unlimited), mirroring the server's
   * RosterRulesEngine.has_category_capacity semantics exactly. */
  get categoryMaxForCurrentPlayer(): number | undefined {
    if (!this.currentPlayer?.category_id || !this.tournament) return undefined;
    return this.tournament.category_max_counts[this.currentPlayer.category_id];
  }

  /** True once my team has already filled its cap for the current player's category —
   * bidding must be blocked regardless of purse, mirroring the server-side rule. */
  get categoryFullForMyTeam(): boolean {
    if (!this.currentPlayer?.category_id || !this.myTeamId) return false;
    const maxForCategory = this.categoryMaxForCurrentPlayer;
    if (maxForCategory === undefined || maxForCategory === null) return false;
    return this.teamCategoryCount(this.myTeamId, this.currentPlayer.category_id) >= maxForCategory;
  }

  /** True once my team has already filled its overall squad size max (Tournament Manage
   * → Rules → Squad size max) — mirrors the server-side RosterRulesEngine.has_squad_capacity. */
  get squadFullForMyTeam(): boolean {
    if (!this.myTeamSquad || !this.tournament) return false;
    return this.myTeamSquad.player_count >= this.tournament.squad_size_max;
  }

  /** currentBidAmount rounds the raise-amount input down/up to a whole multiple of the chosen step. */
  get roundedCustomRaise(): number {
    if (!this.customBidAmount) return 0;
    return Math.round(this.customBidAmount / this.customBidRoundTo) * this.customBidRoundTo;
  }

  /** The absolute bid that gets placed: current highest bid (or base price) + the custom raise. */
  get customBidTarget(): number {
    if (!this.currentPlayer || !this.state) return 0;
    const base = this.state.current_highest_bid > 0 ? this.state.current_highest_bid : this.currentPlayer.base_price ?? 0;
    return base + this.roundedCustomRaise;
  }

  get customBidValid(): boolean {
    if (this.roundedCustomRaise <= 0) return false;
    if (this.categoryFullForMyTeam || this.squadFullForMyTeam) return false;
    const amount = this.customBidTarget;
    return amount >= this.nextBidAmount && amount <= this.maxAffordableBid;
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

  placeBid(): void {
    this.rejectionMessage = '';
    this.socket.placeBid();
  }

  placeCustomBid(): void {
    if (!this.customBidValid) return;
    this.rejectionMessage = '';
    this.socket.placeBid(this.customBidTarget, this.customBidRoundTo);
    this.customBidAmount = null;
  }

  ngOnDestroy(): void {
    this.subs.forEach((s) => s.unsubscribe());
    if (this.timerInterval) clearInterval(this.timerInterval);
    this.socket.disconnect();
  }
}
