import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { ApiService } from '../../core/services/api.service';
import { ToastService } from '../../core/services/toast.service';

@Component({
  selector: 'app-reset-password',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: './reset-password.component.html',
})
export class ResetPasswordComponent implements OnInit {
  token = '';
  newPassword = '';
  confirmPassword = '';
  showPassword = false;
  errorMessage = '';
  submitting = false;
  submitted = false;

  constructor(
    private route: ActivatedRoute,
    private router: Router,
    private api: ApiService,
    private toast: ToastService
  ) {}

  ngOnInit(): void {
    this.token = this.route.snapshot.queryParamMap.get('token') ?? '';
    if (!this.token) {
      this.errorMessage = 'This reset link is missing or invalid. Please request a new one.';
    }
  }

  togglePassword(): void {
    this.showPassword = !this.showPassword;
  }

  submit(): void {
    this.errorMessage = '';
    if (!this.token) {
      this.errorMessage = 'This reset link is missing or invalid. Please request a new one.';
      return;
    }
    if (!this.newPassword.trim()) return;
    if (this.newPassword !== this.confirmPassword) {
      this.errorMessage = 'Passwords do not match';
      return;
    }
    this.submitting = true;
    this.api.resetPassword(this.token, this.newPassword).subscribe({
      next: () => {
        this.submitting = false;
        this.submitted = true;
        this.toast.success('Password reset successfully. You can now log in.');
        this.router.navigateByUrl('/login');
      },
      error: (err) => {
        this.submitting = false;
        this.errorMessage = err?.error?.detail ?? 'Failed to reset password';
        this.toast.error(this.errorMessage);
      },
    });
  }
}
