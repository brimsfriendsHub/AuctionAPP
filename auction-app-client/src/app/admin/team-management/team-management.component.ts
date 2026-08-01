import { Component, Input, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/services/api.service';
import { Team } from '../../core/models/team.model';

@Component({
  selector: 'app-team-management',
  standalone: true,
  imports: [CommonModule, FormsModule],
  templateUrl: './team-management.component.html',
})
export class TeamManagementComponent implements OnInit {
  @Input({ required: true }) tournamentId!: string;
  teams: Team[] = [];
  newName = '';
  newOwnerEmail = '';
  newOwnerPassword = '';
  errorMessage = '';
  invitationSentMessage = '';
  lastCreatedTeam: Team | null = null;
  copiedTeamId: string | null = null;

  constructor(private api: ApiService) {}

  ngOnInit(): void {
    this.refresh();
  }

  refresh(): void {
    this.api.listTeams(this.tournamentId).subscribe((t) => (this.teams = t));
  }

  addTeam(): void {
    this.errorMessage = '';
    this.invitationSentMessage = '';
    if (!this.newName.trim() || !this.newOwnerEmail.trim()) {
      this.errorMessage = 'Team name and Owner Email are required.';
      return;
    }
    this.api.createTeam(this.tournamentId, this.newName, this.newOwnerEmail, this.newOwnerPassword || undefined).subscribe({
      next: (createdTeam) => {
        const inviteUrl = this.joinLink(createdTeam);
        this.invitationSentMessage = `📧 Invitation email dispatched to ${this.newOwnerEmail}! Join Code: ${createdTeam.join_code} — Link: ${inviteUrl}`;
        this.lastCreatedTeam = createdTeam;
        this.newName = '';
        this.newOwnerEmail = '';
        this.newOwnerPassword = '';
        this.refresh();
      },
      error: (err) => {
        this.errorMessage = err?.error?.detail ?? 'Failed to create team';
      },
    });
  }

  joinLink(team: Team): string {
    return `${window.location.origin}/join?code=${team.join_code}`;
  }

  copyJoinLink(team: Team): void {
    navigator.clipboard.writeText(this.joinLink(team)).then(() => {
      this.copiedTeamId = team.id;
      setTimeout(() => {
        if (this.copiedTeamId === team.id) this.copiedTeamId = null;
      }, 2000);
    });
  }
}
