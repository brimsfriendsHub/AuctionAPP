import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/services/api.service';
import { ToastService } from '../../core/services/toast.service';
import { PlayerDirectoryEntry } from '../../core/models/user.model';

@Component({
  selector: 'app-player-directory',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './player-directory.component.html',
})
export class PlayerDirectoryComponent implements OnInit {
  players: PlayerDirectoryEntry[] = [];
  searchTerm = '';
  expandedUserId: string | null = null;
  deletingUserId: string | null = null;

  constructor(private api: ApiService, private toast: ToastService) {}

  ngOnInit(): void {
    this.refresh();
  }

  refresh(): void {
    this.api.getPlayerDirectory().subscribe((res) => (this.players = res.players));
  }

  get filteredPlayers(): PlayerDirectoryEntry[] {
    const term = this.searchTerm.trim().toLowerCase();
    if (!term) return this.players;
    return this.players.filter(
      (p) => p.full_name?.toLowerCase().includes(term) || p.email.toLowerCase().includes(term)
    );
  }

  toggleExpanded(userId: string): void {
    this.expandedUserId = this.expandedUserId === userId ? null : userId;
  }

  deletePlayer(p: PlayerDirectoryEntry, event: Event): void {
    event.stopPropagation();
    const label = p.full_name || p.email;
    if (!confirm(`Delete "${label}"? This permanently removes their account and every tournament registration. This cannot be undone.`)) {
      return;
    }
    this.deletingUserId = p.user_id;
    this.api.deletePlayerAccount(p.user_id).subscribe({
      next: () => {
        this.deletingUserId = null;
        this.toast.success(`"${label}" deleted.`);
        this.players = this.players.filter((x) => x.user_id !== p.user_id);
        if (this.expandedUserId === p.user_id) this.expandedUserId = null;
      },
      error: (err) => {
        this.deletingUserId = null;
        this.toast.error(err?.error?.detail ?? 'Failed to delete player');
      },
    });
  }
}
