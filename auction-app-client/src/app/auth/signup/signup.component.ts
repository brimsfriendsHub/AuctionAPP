import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { ApiService } from '../../core/services/api.service';
import { AuthService } from '../../core/services/auth.service';
import { ToastService } from '../../core/services/toast.service';

@Component({
  selector: 'app-signup',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: './signup.component.html',
})
export class SignupComponent {
  email = '';
  password = '';
  showPassword = false;
  errorMessage = '';
  submitting = false;

  togglePassword(): void {
    this.showPassword = !this.showPassword;
  }

  constructor(private api: ApiService, private auth: AuthService, private router: Router, private toast: ToastService) {}

  submit(): void {
    this.errorMessage = '';
    if (!this.email.trim() || !this.password.trim()) return;
    this.submitting = true;
    this.api.register(this.email, this.password).subscribe({
      next: (res) => {
        this.auth.setSession(res);
        this.toast.success('Account created! Join your team to continue.');
        this.router.navigateByUrl('/join');
      },
      error: (err) => {
        this.submitting = false;
        this.errorMessage = err?.error?.detail ?? 'Failed to create account';
        this.toast.error(this.errorMessage);
      },
    });
  }
}
