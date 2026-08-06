import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { ApiService } from '../../core/services/api.service';
import { AuthService } from '../../core/services/auth.service';
import { ToastService } from '../../core/services/toast.service';

@Component({
  selector: 'app-join',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: './join.component.html',
})
export class JoinComponent implements OnInit {
  joinCode = '';
  email = '';
  password = '';
  showPassword = false;
  errorMessage = '';
  submitting = false;
  linkedTournamentId: string | null = null;
  isAuctionLive = false;

  togglePassword(): void {
    this.showPassword = !this.showPassword;
  }

  constructor(
    private route: ActivatedRoute,
    private api: ApiService,
    public auth: AuthService,
    private router: Router,
    private toast: ToastService
  ) {}

  ngOnInit(): void {
    const code = this.route.snapshot.queryParamMap.get('code');
    if (code) this.joinCode = code.toUpperCase();

    const teamId = this.alreadyLinkedTeamId;
    if (teamId) {
      this.api.getSquad(teamId).subscribe((squad) => {
        this.linkedTournamentId = squad.tournament_id;
        this.api.getTournament(squad.tournament_id).subscribe((t) => {
          this.isAuctionLive = t.status === 'auction_in_progress';
        });
      });
    }
  }

  get canJoinAuthenticated(): boolean {
    const session = this.auth.session;
    return !!session && session.role === 'team_owner' && !session.teamId;
  }

  get isAdminBlocked(): boolean {
    return this.auth.session?.role === 'admin';
  }

  get isPlayerBlocked(): boolean {
    return this.auth.session?.role === 'player';
  }

  get alreadyLinkedTeamId(): string | null {
    const session = this.auth.session;
    return session && session.role === 'team_owner' && session.teamId ? session.teamId : null;
  }

  get showAnonymousForm(): boolean {
    return !this.auth.session;
  }

  submitAuthenticated(): void {
    this.errorMessage = '';
    if (!this.joinCode.trim()) return;
    this.submitting = true;
    this.api.joinTeamAuthenticated(this.joinCode.trim().toUpperCase()).subscribe({
      next: (res) => {
        this.auth.setSession(res);
        this.toast.success('Successfully joined your team! 🎉');
        this.router.navigate(['/team', res.team_id]);
      },
      error: (err) => {
        this.submitting = false;
        this.errorMessage = err?.error?.detail ?? 'Failed to join — check your code and try again';
        this.toast.error(this.errorMessage);
      },
    });
  }

  submitNewAccount(): void {
    this.errorMessage = '';
    if (!this.joinCode.trim() || !this.email.trim() || !this.password.trim()) return;
    this.submitting = true;
    this.api.joinTeam(this.joinCode.trim().toUpperCase(), this.email, this.password).subscribe({
      next: (res) => {
        this.auth.setSession(res);
        this.toast.success('Account created & team joined! 🎉');
        this.router.navigate(['/team', res.team_id]);
      },
      error: (err) => {
        this.submitting = false;
        this.errorMessage = err?.error?.detail ?? 'Failed to join — check your code and try again';
        this.toast.error(this.errorMessage);
      },
    });
  }
}
