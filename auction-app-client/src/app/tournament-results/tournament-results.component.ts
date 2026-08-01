import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { ApiService } from '../core/services/api.service';
import { Tournament } from '../core/models/tournament.model';
import { TournamentResultsResponse } from '../core/models/results.model';
import { PlayerAvatarComponent } from '../shared/components/player-avatar/player-avatar.component';

@Component({
  selector: 'app-tournament-results',
  standalone: true,
  imports: [CommonModule, RouterLink, PlayerAvatarComponent],
  templateUrl: './tournament-results.component.html',
})
export class TournamentResultsComponent implements OnInit {
  tournamentId!: string;
  tournament: Tournament | null = null;
  results: TournamentResultsResponse | null = null;
  expandedTeamId: string | null = null;

  constructor(private route: ActivatedRoute, private api: ApiService) {}

  ngOnInit(): void {
    this.tournamentId = this.route.snapshot.paramMap.get('id')!;
    this.api.getTournament(this.tournamentId).subscribe((t) => (this.tournament = t));
    this.api.getResults(this.tournamentId).subscribe((r) => (this.results = r));
  }

  toggleExpanded(teamId: string): void {
    this.expandedTeamId = this.expandedTeamId === teamId ? null : teamId;
  }
}
