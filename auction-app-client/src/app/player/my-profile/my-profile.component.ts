import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { ApiService } from '../../core/services/api.service';
import { AuthService } from '../../core/services/auth.service';
import { ToastService } from '../../core/services/toast.service';
import { PLAYER_ROLES, PlayerRole } from '../../core/models/player.model';
import { PlayerRegistrationEntry, UserProfile } from '../../core/models/user.model';

const MIN_PHOTO_BYTES = 250 * 1024;
const MAX_PHOTO_BYTES = 500 * 1024;

@Component({
  selector: 'app-my-profile',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './my-profile.component.html',
})
export class MyProfileComponent implements OnInit {
  readonly roles = PLAYER_ROLES;

  profile: UserProfile | null = null;
  registrations: PlayerRegistrationEntry[] = [];

  fullName = '';
  description = '';
  phoneNumber = '';
  preferredRole: PlayerRole | '' = '';

  saving = false;
  uploadingPhoto = false;
  deleting = false;
  errorMessage = '';

  constructor(
    private api: ApiService,
    private auth: AuthService,
    private router: Router,
    private toast: ToastService
  ) {}

  ngOnInit(): void {
    this.refresh();
    this.api.getMyRegistrations().subscribe((r) => (this.registrations = r));
  }

  refresh(): void {
    this.api.getMyProfile().subscribe((p) => {
      this.profile = p;
      this.fullName = p.full_name ?? '';
      this.description = p.description ?? '';
      this.phoneNumber = p.phone_number ?? '';
      this.preferredRole = p.preferred_role ?? '';
    });
  }

  save(): void {
    this.errorMessage = '';
    if (!this.fullName.trim() || !this.preferredRole) {
      this.errorMessage = 'Full name and player role are required';
      return;
    }
    this.saving = true;
    this.api
      .updateMyProfile({
        full_name: this.fullName.trim(),
        description: this.description.trim() || undefined,
        phone_number: this.phoneNumber.trim() || undefined,
        preferred_role: this.preferredRole as PlayerRole,
      })
      .subscribe({
        next: (p) => {
          this.saving = false;
          this.profile = p;
          this.toast.success('Profile updated.');
        },
        error: (err) => {
          this.saving = false;
          this.errorMessage = err?.error?.detail ?? 'Failed to update profile';
          this.toast.error(this.errorMessage);
        },
      });
  }

  onPhotoFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    if (file.size < MIN_PHOTO_BYTES || file.size > MAX_PHOTO_BYTES) {
      this.toast.error('Photo must be between 250KB and 500KB.');
      return;
    }
    this.uploadingPhoto = true;
    this.api.uploadMyPhoto(file).subscribe({
      next: (p) => {
        this.uploadingPhoto = false;
        this.profile = p;
        this.toast.success('Photo updated.');
      },
      error: (err) => {
        this.uploadingPhoto = false;
        this.toast.error(err?.error?.detail ?? 'Photo upload failed');
      },
    });
  }

  removePhoto(): void {
    this.api.deleteMyPhoto().subscribe({
      next: (p) => {
        this.profile = p;
        this.toast.success('Photo removed.');
      },
      error: (err) => this.toast.error(err?.error?.detail ?? 'Failed to remove photo'),
    });
  }

  deleteAccount(): void {
    if (
      !confirm(
        'Delete your account? This permanently removes your profile and every tournament registration. This cannot be undone.'
      )
    ) {
      return;
    }
    this.deleting = true;
    this.api.deleteMyAccount().subscribe({
      next: () => {
        this.deleting = false;
        this.auth.logout();
        this.toast.success('Your account has been deleted.');
        this.router.navigateByUrl('/login');
      },
      error: (err) => {
        this.deleting = false;
        this.toast.error(err?.error?.detail ?? 'Failed to delete account');
      },
    });
  }
}
