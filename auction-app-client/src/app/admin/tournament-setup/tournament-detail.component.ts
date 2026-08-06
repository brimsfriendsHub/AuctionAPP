import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { ApiService } from '../../core/services/api.service';
import { ToastService } from '../../core/services/toast.service';
import { Tournament, Category, BidIncrementRule } from '../../core/models/tournament.model';
import { PLAYER_ROLES, Player } from '../../core/models/player.model';
import { TeamManagementComponent } from '../team-management/team-management.component';

const MIN_CATEGORIES = 3;
const MAX_CATEGORIES = 5;

interface DraftCategoryRow {
  tempId: string;
  name: string;
  base_price: number | null;
}

@Component({
  selector: 'app-tournament-detail',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, TeamManagementComponent],
  templateUrl: './tournament-detail.component.html',
})
export class TournamentDetailComponent implements OnInit {
  tournamentId!: string;
  tournament: Tournament | null = null;
  availablePlayers: Player[] = [];
  queuePlayerIds = new Set<string>();

  readonly roles = PLAYER_ROLES;
  readonly minCategories = MIN_CATEGORIES;
  readonly maxCategories = MAX_CATEGORIES;

  // ---- categories: existing (persisted, always-editable) + draft (unsaved, committed
  // on Save Rules) ----
  categories: Category[] = [];
  private originalCategories: Record<string, { name: string; base_price: number }> = {};
  draftRows: DraftCategoryRow[] = [];
  draftMaxCounts: Record<string, number> = {};

  savingRules = false;

  rulesForm: {
    purse_per_team: number;
    squad_size_max: number;
    squad_size_min: number;
    main_xi: number;
    substitutes: number;
    timer_seconds: number;
    anti_snipe_seconds: number;
    increment_ladder: BidIncrementRule[];
    min_role_counts: Record<string, number>;
    category_max_counts: Record<string, number>;
  } | null = null;

  rulesMessage = '';

  constructor(
    private route: ActivatedRoute,
    private api: ApiService,
    private router: Router,
    private toast: ToastService
  ) {}

  ngOnInit(): void {
    this.tournamentId = this.route.snapshot.paramMap.get('id')!;
    this.refresh();
  }

  refresh(): void {
    this.api.getTournament(this.tournamentId).subscribe((t) => {
      this.tournament = t;
      this.rulesForm = {
        purse_per_team: t.purse_per_team,
        squad_size_max: t.squad_size_max,
        squad_size_min: t.squad_size_min,
        main_xi: t.main_xi,
        substitutes: t.substitutes,
        timer_seconds: t.timer_seconds,
        anti_snipe_seconds: t.anti_snipe_seconds,
        increment_ladder: t.increment_ladder,
        min_role_counts: this.roles.reduce(
          (acc, r) => ({ ...acc, [r]: t.min_role_counts[r] ?? 0 }),
          {} as Record<string, number>
        ),
        category_max_counts: { ...t.category_max_counts },
      };
    });
    this.refreshCategories();
    this.refreshAvailablePlayers();
    this.refreshQueueSelection();
  }

  refreshCategories(): void {
    this.api.listCategories(this.tournamentId).subscribe((c) => {
      this.categories = c;
      this.originalCategories = Object.fromEntries(
        c.map((cat) => [cat.id, { name: cat.name, base_price: cat.base_price }])
      );
    });
  }

  pendingCategoryCount = 0;

  refreshAvailablePlayers(): void {
    this.api.listPlayers(this.tournamentId, 'available').subscribe((p) => {
      // Self-registered players start with no category assigned — the server
      // rejects queuing them (PUT /auction/queue), so keep them out of the
      // queue-builder pool entirely rather than letting the checkbox
      // selection fail on save. Assign their category from Player Management
      // first, and they'll show up here on the next refresh.
      this.availablePlayers = p.filter((player) => player.category_id != null);
      this.pendingCategoryCount = p.length - this.availablePlayers.length;
    });
  }

  refreshQueueSelection(): void {
    this.api.getAuctionState(this.tournamentId).subscribe((s) => {
      this.queuePlayerIds = new Set(s.player_queue);
    });
  }

  // ---- category grid: derived state ----

  get totalCategoryCount(): number {
    return this.categories.length + this.draftRows.length;
  }

  get atCategoryLimit(): boolean {
    return this.totalCategoryCount >= MAX_CATEGORIES;
  }

  /** Existing-row delete floor: mirrors the server, which only knows about persisted
   * categories — pending unsaved draft rows never count toward the floor since they
   * might be abandoned. */
  get belowCategoryMinimum(): boolean {
    return this.categories.length <= MIN_CATEGORIES;
  }

  get categoryMaxSum(): number {
    const existingSum = Object.values(this.rulesForm?.category_max_counts ?? {}).reduce(
      (sum, n) => sum + (n || 0),
      0
    );
    const draftSum = this.draftRows.reduce((sum, r) => sum + (this.draftMaxCounts[r.tempId] || 0), 0);
    return existingSum + draftSum;
  }

  get categoryMaxSumMismatch(): boolean {
    return !!this.rulesForm && this.totalCategoryCount > 0 && this.categoryMaxSum !== this.rulesForm.squad_size_max;
  }

  roundExistingMaxCount(value: number, categoryId: string): void {
    if (!this.rulesForm) return;
    this.rulesForm.category_max_counts[categoryId] = Math.max(0, Math.trunc(value || 0));
  }

  roundDraftMaxCount(value: number, tempId: string): void {
    this.draftMaxCounts[tempId] = Math.max(0, Math.trunc(value || 0));
  }

  trackByTempId(_index: number, row: DraftCategoryRow): string {
    return row.tempId;
  }

  // ---- draft rows (new, unsaved categories) ----

  addDraftRow(): void {
    if (this.atCategoryLimit) return;
    const tempId = `draft-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    this.draftRows = [...this.draftRows, { tempId, name: '', base_price: null }];
  }

  removeDraftRow(tempId: string): void {
    this.draftRows = this.draftRows.filter((r) => r.tempId !== tempId);
    delete this.draftMaxCounts[tempId];
  }

  // ---- existing category delete: unchanged behavior/constraints. Name/base price/max
  // are now always-editable inline and only persisted when Save Rules is clicked. ----

  deleteCategory(c: Category): void {
    if (this.belowCategoryMinimum) {
      this.toast.error(`A tournament must have at least ${MIN_CATEGORIES} categories`);
      return;
    }
    if (!confirm(`Are you sure you want to delete category "${c.name}"?`)) return;
    this.api.deleteCategory(c.id).subscribe({
      next: () => {
        this.toast.success(`Category "${c.name}" deleted.`);
        delete this.rulesForm?.category_max_counts[c.id];
        this.refreshCategories();
      },
      error: (err) => {
        this.toast.error(err?.error?.detail ?? 'Failed to delete category');
      },
    });
  }

  // ---- save: rules + all category records (new + edited), as one combined action ----

  async saveRules(): Promise<void> {
    if (!this.rulesForm) return;
    this.rulesMessage = '';

    if (this.totalCategoryCount < MIN_CATEGORIES) {
      this.rulesMessage = `At least ${MIN_CATEGORIES} categories are required (currently ${this.totalCategoryCount})`;
      return;
    }
    if (this.totalCategoryCount > MAX_CATEGORIES) {
      this.rulesMessage = `A tournament may have at most ${MAX_CATEGORIES} categories`;
      return;
    }
    for (const c of this.categories) {
      if (!c.name.trim()) {
        this.rulesMessage = 'Every category needs a name';
        return;
      }
      if (!c.base_price || c.base_price <= 0) {
        this.rulesMessage = `Category "${c.name}" needs a base price greater than 0`;
        return;
      }
      if (!this.rulesForm.category_max_counts[c.id] || this.rulesForm.category_max_counts[c.id] <= 0) {
        this.rulesMessage = `Category "${c.name}" needs a Max in Squad greater than 0`;
        return;
      }
    }
    for (const row of this.draftRows) {
      if (!row.name.trim()) {
        this.rulesMessage = 'Every new category needs a name before saving';
        return;
      }
      if (!row.base_price || row.base_price <= 0) {
        this.rulesMessage = `Category "${row.name.trim()}" needs a base price greater than 0`;
        return;
      }
      if (!this.draftMaxCounts[row.tempId] || this.draftMaxCounts[row.tempId] <= 0) {
        this.rulesMessage = `Category "${row.name.trim()}" needs a Max in Squad greater than 0`;
        return;
      }
    }
    if (this.categoryMaxSumMismatch) {
      this.rulesMessage = `Sum of Max in Squad (${this.categoryMaxSum}) must equal squad size max (${this.rulesForm.squad_size_max})`;
      return;
    }

    this.savingRules = true;

    // Phase 1: push edits to existing categories — only the ones actually changed, so an
    // untouched category (e.g. already mapped to players) never gets a spurious update
    // that the server would reject.
    for (const c of this.categories) {
      const original = this.originalCategories[c.id];
      const changed = !original || original.name !== c.name.trim() || original.base_price !== c.base_price;
      if (!changed) continue;
      try {
        await firstValueFrom(this.api.updateCategory(c.id, c.name.trim(), c.display_order, c.base_price));
      } catch (err: any) {
        this.savingRules = false;
        this.rulesMessage = (err?.error?.detail ?? `Failed to update category "${c.name}"`) + ' — rules were not saved';
        this.refreshCategories();
        return;
      }
    }

    // Phase 2: create draft categories one at a time (not in parallel) so that if one
    // fails, we know exactly which rows already succeeded — those are removed from the
    // draft list and merged into the rules payload; the failed + not-yet-attempted rows
    // stay in the grid so nothing already typed is lost.
    const stillPending: DraftCategoryRow[] = [];
    let failure: string | null = null;

    for (let i = 0; i < this.draftRows.length; i++) {
      const row = this.draftRows[i];
      if (failure) {
        stillPending.push(row);
        continue;
      }
      try {
        const created = await firstValueFrom(
          this.api.addCategory(this.tournamentId, row.name.trim(), this.categories.length + i, row.base_price!)
        );
        const maxVal = this.draftMaxCounts[row.tempId];
        if (maxVal && this.rulesForm) {
          this.rulesForm.category_max_counts[created.id] = maxVal;
        }
        delete this.draftMaxCounts[row.tempId];
      } catch (err: any) {
        failure = err?.error?.detail ?? `Failed to save category "${row.name.trim()}"`;
        stillPending.push(row);
      }
    }
    this.draftRows = stillPending;
    this.refreshCategories();

    if (failure) {
      this.savingRules = false;
      this.rulesMessage = `${failure} — rules were not saved either; fix and try again`;
      return;
    }

    try {
      await firstValueFrom(this.api.updateRules(this.tournamentId, this.rulesForm));
      this.savingRules = false;
      this.rulesMessage = 'Rules and categories saved';
      this.refresh();
    } catch (err: any) {
      this.savingRules = false;
      this.rulesMessage = err?.error?.detail ?? 'Categories saved, but failed to save rules';
    }
  }

  toggleQueuePlayer(playerId: string, checked: boolean): void {
    if (checked) {
      this.queuePlayerIds.add(playerId);
    } else {
      this.queuePlayerIds.delete(playerId);
    }
  }

  isAllQueueSelected(): boolean {
    if (!this.availablePlayers.length) return false;
    return this.availablePlayers.every((p) => this.queuePlayerIds.has(p.id));
  }

  toggleSelectAllQueue(checked: boolean): void {
    if (checked) {
      this.availablePlayers.forEach((p) => this.queuePlayerIds.add(p.id));
    } else {
      this.availablePlayers.forEach((p) => this.queuePlayerIds.delete(p.id));
    }
  }

  isPlayerQueued(playerId: string): boolean {
    return this.queuePlayerIds.has(playerId);
  }

  saveQueueAndGoToLobby(): void {
    const ids = Array.from(this.queuePlayerIds);
    this.api.setQueue(this.tournamentId, ids).subscribe(() => {
      this.router.navigate(['/admin', this.tournamentId, 'control']);
    });
  }
}
