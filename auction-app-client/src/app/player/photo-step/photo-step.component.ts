import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { Router } from '@angular/router';
import { ApiService } from '../../core/services/api.service';
import { ToastService } from '../../core/services/toast.service';

const MIN_PHOTO_BYTES = 250 * 1024;
const MAX_PHOTO_BYTES = 500 * 1024;

@Component({
  selector: 'app-photo-step',
  standalone: true,
  imports: [CommonModule],
  templateUrl: './photo-step.component.html',
})
export class PhotoStepComponent {
  uploading = false;
  errorMessage = '';
  photoUrl: string | null = null;

  constructor(private api: ApiService, private router: Router, private toast: ToastService) {}

  onFileSelected(event: Event): void {
    const input = event.target as HTMLInputElement;
    const file = input.files?.[0];
    input.value = '';
    if (!file) return;
    if (file.size < MIN_PHOTO_BYTES || file.size > MAX_PHOTO_BYTES) {
      this.errorMessage = 'Photo must be between 250KB and 500KB.';
      return;
    }
    this.errorMessage = '';
    this.uploading = true;
    this.api.uploadMyPhoto(file).subscribe({
      next: (profile) => {
        this.uploading = false;
        this.photoUrl = profile.photo_url;
        this.toast.success('Photo uploaded!');
      },
      error: (err) => {
        this.uploading = false;
        this.errorMessage = err?.error?.detail ?? 'Photo upload failed';
        this.toast.error(this.errorMessage);
      },
    });
  }

  continue(): void {
    this.router.navigateByUrl('/tournaments');
  }
}
