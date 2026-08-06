import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { ApiService } from '../../core/services/api.service';
import { AuthService } from '../../core/services/auth.service';
import { ToastService } from '../../core/services/toast.service';
import { PLAYER_ROLES, PlayerRole } from '../../core/models/player.model';
import { Role } from '../../core/models/user.model';

@Component({
  selector: 'app-signup',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: './signup.component.html',
})
export class SignupComponent {
  accountType: Extract<Role, 'team_owner' | 'player'> = 'team_owner';
  playerRoles = PLAYER_ROLES;

  email = '';
  password = '';
  showPassword = false;

  // Player-only fields
  fullName = '';
  description = '';
  phoneNumber = '';
  preferredRole: PlayerRole | '' = '';

  errorMessage = '';
  submitting = false;

  togglePassword(): void {
    this.showPassword = !this.showPassword;
  }

  constructor(private api: ApiService, private auth: AuthService, private router: Router, private toast: ToastService) {}

  submit(): void {
    this.errorMessage = '';
    if (!this.email.trim() || !this.password.trim()) return;
    if (this.accountType === 'player' && (!this.fullName.trim() || !this.preferredRole)) {
      this.errorMessage = 'Full name and player role are required';
      return;
    }

    this.submitting = true;
    this.api
      .register({
        email: this.email,
        password: this.password,
        role: this.accountType,
        ...(this.accountType === 'player'
          ? {
              full_name: this.fullName.trim(),
              description: this.description.trim() || undefined,
              phone_number: this.phoneNumber.trim() || undefined,
              preferred_role: this.preferredRole as PlayerRole,
            }
          : {}),
      })
      .subscribe({
        next: (res) => {
          this.auth.setSession(res);
          if (this.accountType === 'player') {
            this.toast.success('Account created! Add a profile photo to finish up.');
            this.router.navigateByUrl('/profile/photo');
          } else {
            this.toast.success('Account created! Join your team to continue.');
            this.router.navigateByUrl('/join');
          }
        },
        error: (err) => {
          this.submitting = false;
          this.errorMessage = err?.error?.detail ?? 'Failed to create account';
          this.toast.error(this.errorMessage);
        },
      });
  }
}
