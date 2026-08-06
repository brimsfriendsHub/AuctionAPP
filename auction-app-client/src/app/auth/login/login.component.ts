import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { AuthService } from '../../core/services/auth.service';
import { ToastService } from '../../core/services/toast.service';

@Component({
  selector: 'app-login',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  templateUrl: './login.component.html',
})
export class LoginComponent {
  email = '';
  password = '';
  showPassword = false;
  errorMessage = '';

  togglePassword(): void {
    this.showPassword = !this.showPassword;
  }

  constructor(private auth: AuthService, private router: Router, private toast: ToastService) {}

  submit(): void {
    this.errorMessage = '';
    this.auth.login({ email: this.email, password: this.password }).subscribe({
      next: (res) => {
        this.toast.success('Login successful! Welcome back 👋');
        if (res.role === 'admin') {
          this.router.navigateByUrl('/admin');
        } else if (res.role === 'player') {
          this.router.navigateByUrl('/tournaments');
        } else if (res.team_id) {
          this.router.navigate(['/team', res.team_id]);
        } else {
          this.router.navigateByUrl('/tournaments');
        }
      },
      error: () => {
        this.errorMessage = 'Invalid email or password';
        this.toast.error('Login failed — invalid email or password');
      },
    });
  }
}
