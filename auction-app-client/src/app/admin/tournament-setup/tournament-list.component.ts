import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router, RouterModule } from '@angular/router';
import { ApiService } from '../../core/services/api.service';
import { AuthService } from '../../core/services/auth.service';
import { ToastService } from '../../core/services/toast.service';
import { AuctionMode, Tournament } from '../../core/models/tournament.model';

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

  constructor(
    private api: ApiService,
    public auth: AuthService,
    private router: Router,
    private toast: ToastService
  ) {}

  ngOnInit(): void {
    this.refresh();
  }

  refresh(): void {
    this.api.listTournaments().subscribe((t) => (this.tournaments = t));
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
    if (this.auth.session?.role === 'admin') {
      this.router.navigate(['/admin', t.id]);
    } else {
      this.router.navigate(['/join'], { queryParams: { tournament_id: t.id } });
    }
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
