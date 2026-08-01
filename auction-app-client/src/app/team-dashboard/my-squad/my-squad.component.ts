import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { ActivatedRoute } from '@angular/router';
import { ApiService } from '../../core/services/api.service';
import { AuthService } from '../../core/services/auth.service';
import { TeamSquadResponse } from '../../core/models/team.model';
import { PlayerAvatarComponent } from '../../shared/components/player-avatar/player-avatar.component';

@Component({
  selector: 'app-my-squad',
  standalone: true,
  imports: [CommonModule, PlayerAvatarComponent],
  templateUrl: './my-squad.component.html',
})
export class MySquadComponent implements OnInit {
  squad: TeamSquadResponse | null = null;
  isOwnTeam = false;

  constructor(private route: ActivatedRoute, private api: ApiService, private auth: AuthService) {}

  ngOnInit(): void {
    const teamId = this.route.snapshot.paramMap.get('id')!;
    this.isOwnTeam = this.auth.session?.teamId === teamId;
    this.api.getSquad(teamId).subscribe((s) => (this.squad = s));
  }
}
