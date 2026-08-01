import { Component, Input } from '@angular/core';
import { CommonModule } from '@angular/common';

@Component({
  selector: 'app-player-avatar',
  standalone: true,
  imports: [CommonModule],
  template: `
    <img
      *ngIf="photoUrl; else fallback"
      [src]="photoUrl"
      [alt]="name"
      class="avatar"
      [class.avatar--lg]="large"
    />
    <ng-template #fallback>
      <span class="avatar-fallback" [class.avatar-fallback--lg]="large">{{ initials }}</span>
    </ng-template>
  `,
})
export class PlayerAvatarComponent {
  @Input() photoUrl: string | null = null;
  @Input() name = '';
  @Input() large = false;

  get initials(): string {
    return this.name
      .trim()
      .split(/\s+/)
      .slice(0, 2)
      .map((part) => part[0]?.toUpperCase() ?? '')
      .join('');
  }
}
