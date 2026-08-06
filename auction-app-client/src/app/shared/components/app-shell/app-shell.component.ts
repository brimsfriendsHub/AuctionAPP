import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../../core/services/auth.service';
import { ToastService } from '../../../core/services/toast.service';

@Component({
  selector: 'app-shell-header',
  standalone: true,
  imports: [CommonModule, RouterLink],
  templateUrl: './app-shell.component.html',
})
export class AppShellComponent {
  constructor(public auth: AuthService, private router: Router, private toast: ToastService) {}

  get initials(): string {
    const role = this.auth.session?.role;
    if (role === 'admin') return 'AD';
    if (role === 'player') return 'PL';
    return 'TM';
  }

  get roleLabel(): string {
    const role = this.auth.session?.role;
    if (role === 'admin') return 'Admin';
    if (role === 'player') return 'Player';
    return 'Team Owner';
  }

  logout(): void {
    this.auth.logout();
    this.toast.info('You have been logged out. See you next time! 👋');
    this.router.navigateByUrl('/login');
  }
}
