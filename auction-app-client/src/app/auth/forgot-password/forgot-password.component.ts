import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { ApiService } from '../../core/services/api.service';
import { ToastService } from '../../core/services/toast.service';

@Component({
  selector: 'app-forgot-password',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: './forgot-password.component.html',
})
export class ForgotPasswordComponent {
  email = '';
  errorMessage = '';
  submitting = false;
  submitted = false;

  constructor(private api: ApiService, private toast: ToastService) {}

  submit(): void {
    this.errorMessage = '';
    if (!this.email.trim()) return;
    this.submitting = true;
    this.api.forgotPassword(this.email).subscribe({
      next: () => {
        this.submitting = false;
        this.submitted = true;
        this.toast.success('If that email is registered, a reset link has been sent.');
      },
      error: (err) => {
        this.submitting = false;
        this.errorMessage = err?.error?.detail ?? 'Failed to send reset link';
        this.toast.error(this.errorMessage);
      },
    });
  }
}
