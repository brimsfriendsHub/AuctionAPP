import { Component, EventEmitter, Input, OnInit, Output } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/services/api.service';
import { PLAYER_ROLES, Player, PlayerRole } from '../../core/models/player.model';
import { Category, Tournament } from '../../core/models/tournament.model';
import { PlayerAvatarComponent } from '../../shared/components/player-avatar/player-avatar.component';
import { ToastService } from '../../core/services/toast.service';

const MIN_PHOTO_BYTES = 250 * 1024;
const MAX_PHOTO_BYTES = 500 * 1024;
const INDIAN_MOBILE_RE = /^[6-9]\d{9}$/;

function isValidIndianMobile(phoneNumber: string): boolean {
  const normalized = phoneNumber.replace(/[\s-]/g, '').replace(/^(\+91|91|0)/, '');
  return INDIAN_MOBILE_RE.test(normalized);
}

@Component({
  selector: 'app-player-management',
  standalone: true,
  imports: [CommonModule, FormsModule, PlayerAvatarComponent],
  templateUrl: './player-management.component.html',
})
export class PlayerManagementComponent implements OnInit {
  @Input() tournamentId?: string;
  @Input() categories: Category[] = [];
  @Output() added = new EventEmitter<void>();

  readonly roles = PLAYER_ROLES;

  tournaments: Tournament[] = [];
  selectedTournamentId = '';

  players: Player[] = [];
  newName = '';
  newCategoryId = '';
  newRole: PlayerRole | '' = 'BAT';
  newBasePrice = 0;
  newRating: number | null = null;
  newPhoneNumber = '';
  addErrorMessage = '';

  searchTerm = '';
  categoryFilter = 'all';
  roleFilter = 'all';

  selectedFile: File | null = null;
  importResultMessage = '';
  importErrors: { row_number: number; message: string }[] = [];
  importing = false;

  editingId: string | null = null;
  editForm: {
    name: string;
    category_id: string; // '' = not yet chosen — required before saving
    role: PlayerRole;
    base_price: number;
    rating: number | null;
    phone_number: string | null;
  } | null = null;

  photoUploadPlayerId: string | null = null;
  photoUploadMessage = '';

  constructor(private api: ApiService, private toast: ToastService) {}

  ngOnInit(): void {
    if (this.tournamentId) {
      this.selectedTournamentId = this.tournamentId;
    }
    this.api.listTournaments().subscribe((tList) => {
      this.tournaments = tList;
      if (!this.selectedTournamentId && tList.length > 0) {
        this.selectedTournamentId = tList[0].id;
      }
      this.loadSelectedTournament();
    });
  }

  onTournamentChange(): void {
    this.loadSelectedTournament();
  }

  loadSelectedTournament(): void {
    if (!this.selectedTournamentId) return;
    this.api.listCategories(this.selectedTournamentId).subscribe((cats) => {
      this.categories = cats;
      // Reset the selection whenever it's empty OR no longer belongs to this
      // tournament (e.g. a stale category id left over from switching
      // tournaments) — otherwise categoryFloor() silently falls back to 0
      // for an id that doesn't exist in the new category list.
      const stillValid = cats.some((c) => c.id === this.newCategoryId);
      if (!stillValid) {
        this.newCategoryId = cats.length > 0 ? cats[0].id : '';
      }
      this.onNewCategoryChange();
    });
    this.refresh();
  }

  refresh(): void {
    if (!this.selectedTournamentId) return;
    this.api.listPlayers(this.selectedTournamentId).subscribe((p) => (this.players = p));
  }

  get filteredPlayers(): Player[] {
    return this.players.filter((p) => {
      const matchesSearch = !this.searchTerm.trim() || p.name.toLowerCase().includes(this.searchTerm.toLowerCase());
      const matchesCategory = this.categoryFilter === 'all' || p.category_id === this.categoryFilter;
      const matchesRole = this.roleFilter === 'all' || p.role === this.roleFilter;
      return matchesSearch && matchesCategory && matchesRole;
    });
  }

  categoryName(id: string | null): string {
    if (!id) return 'No category yet';
    return this.categories.find((c) => c.id === id)?.name ?? id;
  }

  categoryFloor(id: string): number {
    return this.categories.find((c) => c.id === id)?.base_price ?? 0;
  }

  onNewCategoryChange(): void {
    if (this.newCategoryId) {
      this.newBasePrice = this.categoryFloor(this.newCategoryId);
    }
  }

  addPlayer(): void {
    this.addErrorMessage = '';
    if (!this.selectedTournamentId) {
      this.addErrorMessage = 'Please select a tournament first';
      return;
    }
    if (!this.newName.trim()) {
      this.addErrorMessage = 'Player name is mandatory';
      return;
    }
    if (!this.newCategoryId) {
      this.addErrorMessage = 'Category is mandatory';
      return;
    }
    if (!this.newRole) {
      this.addErrorMessage = 'Role is mandatory';
      return;
    }
    if (!this.newBasePrice || this.newBasePrice <= 0) {
      this.addErrorMessage = 'Valid base price is mandatory';
      return;
    }
    const floor = this.categoryFloor(this.newCategoryId);
    if (this.newBasePrice < floor) {
      this.addErrorMessage = `Base price must be at least ${floor} for "${this.categoryName(this.newCategoryId)}"`;
      return;
    }
    if (this.newPhoneNumber.trim() && !isValidIndianMobile(this.newPhoneNumber.trim())) {
      this.addErrorMessage = 'Phone number must be a valid 10-digit Indian mobile number';
      return;
    }

    this.api
      .createPlayer(this.selectedTournamentId, {
        name: this.newName.trim(),
        category_id: this.newCategoryId,
        role: this.newRole,
        base_price: this.newBasePrice,
        rating: this.newRating,
        phone_number: this.newPhoneNumber.trim() || null,
      })
      .subscribe({
        next: (p) => {
          this.toast.success(`Player "${p.name}" added successfully!`);
          this.newName = '';
          this.newBasePrice = this.newCategoryId ? this.categoryFloor(this.newCategoryId) : 0;
          this.newRating = null;
          this.newPhoneNumber = '';
          this.addErrorMessage = '';
          this.refresh();
          this.added.emit();
        },
        error: (err) => {
          this.addErrorMessage = err?.error?.detail ?? 'Failed to add player';
          this.toast.error(this.addErrorMessage);
        },
      });
  }

  onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    this.selectedFile = input.files?.[0] ?? null;
  }

  importFile(): void {
    if (!this.selectedTournamentId || !this.selectedFile) return;
    this.importing = true;
    this.importResultMessage = 'Uploading & importing...';
    this.importErrors = [];
    this.api.bulkImportPlayers(this.selectedTournamentId, this.selectedFile).subscribe({
      next: (res) => {
        this.importing = false;
        this.selectedFile = null;
        this.importErrors = res.errors ?? [];
        if (res.imported_count > 0 && this.importErrors.length === 0) {
          this.importResultMessage = `✅ Successfully imported ${res.imported_count} player(s).`;
          this.toast.success(`Bulk import complete — ${res.imported_count} players added!`);
        } else if (res.imported_count > 0 && this.importErrors.length > 0) {
          this.importResultMessage = `⚠️ Imported ${res.imported_count} player(s) with ${this.importErrors.length} row error(s). Fix and re-upload.`;
          this.toast.warning(`${res.imported_count} imported, ${this.importErrors.length} row(s) had errors — see details below.`);
        } else {
          this.importResultMessage = `❌ Import failed — ${this.importErrors.length} row error(s). No players added.`;
          this.toast.error(`Bulk import failed — ${this.importErrors.length} row error(s). No players added.`);
        }
        this.refresh();
        this.added.emit();
      },
      error: (err) => {
        this.importing = false;
        this.importErrors = [];
        this.importResultMessage = `❌ ${err?.error?.detail ?? 'Bulk import failed'}`;
        this.toast.error(err?.error?.detail ?? 'Bulk import failed');
      },
    });
  }

  downloadTemplate(): void {
    const header = 'name,category_name,role,base_price,rating,phone_number,matches_played,runs,wickets,average,strike_rate,economy';
    const sample = 'Jasprit Bumrah,Overseas,BOWL,2000000,92,9876543210,120,400,200,18.5,110.2,6.3';
    const csv = `${header}\n${sample}\n`;
    const blob = new Blob([csv], { type: 'text/csv' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'bulk_import_template.csv';
    a.click();
    URL.revokeObjectURL(url);
  }

  startEdit(p: Player): void {
    this.editingId = p.id;
    this.editForm = {
      name: p.name,
      // A self-registered player arrives with no category yet — leave the
      // dropdown unselected (not defaulted) so choosing one is the deliberate
      // act of assigning their category, same as it always has been on create.
      category_id: p.category_id ?? '',
      role: p.role,
      base_price: p.base_price ?? 0,
      rating: p.rating,
      phone_number: p.phone_number,
    };
  }

  cancelEdit(): void {
    this.editingId = null;
    this.editForm = null;
  }

  saveEdit(p: Player): void {
    if (!this.editForm || !this.editForm.name.trim() || !this.editForm.role) return;
    if (!this.editForm.category_id) {
      this.toast.error('Choose a category before saving — this assigns the player to the auction');
      return;
    }
    if (!this.editForm.base_price) return;
    const floor = this.categoryFloor(this.editForm.category_id);
    if (this.editForm.base_price < floor) {
      this.toast.error(`Base price must be at least ${floor} for "${this.categoryName(this.editForm.category_id)}"`);
      return;
    }
    const editPhone = this.editForm.phone_number?.trim() || null;
    if (editPhone && !isValidIndianMobile(editPhone)) {
      this.toast.error('Phone number must be a valid 10-digit Indian mobile number');
      return;
    }
    this.api
      .updatePlayer(p.id, {
        name: this.editForm.name.trim(),
        category_id: this.editForm.category_id,
        role: this.editForm.role,
        base_price: this.editForm.base_price,
        rating: this.editForm.rating,
        phone_number: editPhone,
        stats: p.stats,
      })
      .subscribe({
        next: (updated) => {
          this.toast.success(`Player "${updated.name}" updated successfully.`);
          this.refresh();
          this.cancelEdit();
          this.added.emit();
        },
        error: (err) => {
          this.toast.error(err?.error?.detail ?? 'Failed to save player changes');
        },
      });
  }

  deletePlayer(p: Player): void {
    if (!confirm(`Are you sure you want to delete player "${p.name}"?`)) return;
    this.api.deletePlayer(p.id).subscribe({
      next: () => {
        this.toast.success(`Player "${p.name}" deleted.`);
        this.refresh();
        this.added.emit();
      },
      error: (err) => {
        this.toast.error(err?.error?.detail ?? 'Failed to delete player');
      },
    });
  }

  onPhotoFileSelected(playerId: string, event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    if (file.size < MIN_PHOTO_BYTES || file.size > MAX_PHOTO_BYTES) {
      this.toast.error('Photo must be between 250KB and 500KB.');
      return;
    }
    this.photoUploadPlayerId = playerId;
    this.photoUploadMessage = '';
    this.api.uploadPlayerPhoto(playerId, file).subscribe({
      next: (p) => {
        this.photoUploadPlayerId = null;
        this.toast.success(`Photo uploaded for "${p.name}".`);
        this.refresh();
      },
      error: (err) => {
        this.photoUploadPlayerId = null;
        this.photoUploadMessage = err?.error?.detail ?? 'Photo upload failed';
        this.toast.error(this.photoUploadMessage);
      },
    });
  }
}
