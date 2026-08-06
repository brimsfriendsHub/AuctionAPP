import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router, RouterModule } from '@angular/router';
import { ApiService } from '../../core/services/api.service';
import { AuthService } from '../../core/services/auth.service';
import { ToastService } from '../../core/services/toast.service';
import { AuctionMode, Tournament } from '../../core/models/tournament.model';
import { PlayerRegistrationEntry } from '../../core/models/user.model';

const MAX_ACTIVE_REGISTRATIONS = 2;

@Component({
  selector: 'app-tournament-list',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterModule],
  templateUrl: './tournament-list.component.html',
})
export class TournamentListComponent implements OnInit {
  tournaments: Tournament[] = [];
  newName = '';
  newPurse = 100000000;
  newAuctionMode: AuctionMode = 'mega';
  nameError = false;

  searchTerm = '';
  statusFilter = 'all';
  modeFilter = 'all';

  // Player-only state: this screen doubles as the player homepage — the
  // player's only actions here are Register / Unregister per tournament.
  registrations: PlayerRegistrationEntry[] = [];
  registeringTournamentId: string | null = null;

  constructor(
    private api: ApiService,
    public auth: AuthService,
    private router: Router,
    private toast: ToastService
  ) {}

  ngOnInit(): void {
    this.refresh();
    if (this.auth.session?.role === 'player') {
      this.refreshRegistrations();
    }
  }

  refresh(): void {
    this.api.listTournaments().subscribe((t) => (this.tournaments = t));
  }

  refreshRegistrations(): void {
    this.api.getMyRegistrations().subscribe((r) => (this.registrations = r));
  }

  registrationFor(t: Tournament): PlayerRegistrationEntry | undefined {
    return this.registrations.find((r) => r.tournament_id === t.id);
  }

  get activeRegistrationCount(): number {
    return this.registrations.filter((r) => r.active).length;
  }

  canRegister(t: Tournament): boolean {
    return (
      !this.registrationFor(t) &&
      (t.status === 'draft' || t.status === 'teams_locked') &&
      this.activeRegistrationCount < MAX_ACTIVE_REGISTRATIONS
    );
  }

  registerButtonTitle(t: Tournament): string {
    if (this.registrationFor(t)) return '';
    if (t.status !== 'draft' && t.status !== 'teams_locked') {
      return 'Registration is closed once the auction has started';
    }
    if (this.activeRegistrationCount >= MAX_ACTIVE_REGISTRATIONS) {
      return `You already have ${MAX_ACTIVE_REGISTRATIONS} active tournament registrations`;
    }
    return '';
  }

  registerForTournament(t: Tournament, event: Event): void {
    event.stopPropagation();
    this.registeringTournamentId = t.id;
    this.api.registerForTournament(t.id).subscribe({
      next: () => {
        this.registeringTournamentId = null;
        this.toast.success(`Registered for "${t.name}" — an admin will assign your category before the auction.`);
        this.refreshRegistrations();
      },
      error: (err) => {
        this.registeringTournamentId = null;
        this.toast.error(err?.error?.detail ?? 'Failed to register');
      },
    });
  }

  unregisterFromTournament(t: Tournament, event: Event): void {
    event.stopPropagation();
    if (!confirm(`Unregister from "${t.name}"?`)) return;
    this.registeringTournamentId = t.id;
    this.api.unregisterFromTournament(t.id).subscribe({
      next: () => {
        this.registeringTournamentId = null;
        this.toast.success(`Unregistered from "${t.name}".`);
        this.refreshRegistrations();
      },
      error: (err) => {
        this.registeringTournamentId = null;
        this.toast.error(err?.error?.detail ?? 'Failed to unregister');
      },
    });
  }

  get filteredTournaments(): Tournament[] {
    return this.tournaments.filter((t) => {
      const matchesSearch = !this.searchTerm.trim() || t.name.toLowerCase().includes(this.searchTerm.toLowerCase());
      const matchesStatus = this.statusFilter === 'all' || t.status === this.statusFilter;
      const matchesMode = this.modeFilter === 'all' || t.auction_mode === this.modeFilter;
      return matchesSearch && matchesStatus && matchesMode;
    });
  }

  createTournament(): void {
    if (!this.newName.trim()) {
      this.nameError = true;
      return;
    }
    this.nameError = false;
    this.api
      .createTournament({ name: this.newName, purse_per_team: this.newPurse, auction_mode: this.newAuctionMode })
      .subscribe((t) => {
        this.newName = '';
        this.newPurse = 100000000;
        this.newAuctionMode = 'mega';
        this.refresh();
        this.router.navigate(['/admin', t.id]);
      });
  }

  open(t: Tournament): void {
    const role = this.auth.session?.role;
    if (role === 'admin') {
      this.router.navigate(['/admin', t.id]);
    } else if (role === 'team_owner') {
      this.router.navigate(['/join'], { queryParams: { tournament_id: t.id } });
    }
    // role === 'player': no row-navigation — they act via the Register/Unregister
    // buttons only, never a management or join screen.
  }

  canDelete(t: Tournament): boolean {
    return t.status === 'draft' || t.status === 'teams_locked' || t.status === 'completed';
  }

  deleteTournament(t: Tournament, event: Event): void {
    event.stopPropagation();
    if (!this.canDelete(t)) return;
    if (!confirm(`Are you sure you want to delete tournament "${t.name}"? This cannot be undone.`)) return;
    this.api.deleteTournament(t.id).subscribe({
      next: () => {
        this.toast.success(`Tournament "${t.name}" deleted.`);
        this.refresh();
      },
      error: (err) => {
        this.toast.error(err?.error?.detail ?? 'Failed to delete tournament');
      },
    });
  }
}
