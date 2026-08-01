import { Component, Input } from '@angular/core';
import { CommonModule } from '@angular/common';
import { Player } from '../../../core/models/player.model';
import { PlayerAvatarComponent } from '../player-avatar/player-avatar.component';

@Component({
  selector: 'app-player-card-deck',
  standalone: true,
  imports: [CommonModule, PlayerAvatarComponent],
  templateUrl: './player-card-deck.component.html',
  styleUrls: ['./player-card-deck.component.scss'],
})
export class PlayerCardDeckComponent {
  @Input() player: Player | null = null;
  @Input() nextPlayers: Player[] = [];
  @Input() tournamentName = 'IPL 2026';
  @Input() currentHighestBid = 0;
  @Input() highestBidderTeamName = '';
  @Input() status: 'in_auction' | 'sold' | 'unsold' = 'in_auction';
  @Input() soldPrice: number | null = null;
  @Input() soldToTeamName: string | null = null;
  @Input() isAnimatingNext = false;

  get roleTagline(): string {
    if (!this.player) return 'AUCTION STAR';
    switch (this.player.role) {
      case 'BAT':
        return 'POWER HITTER';
      case 'BOWL':
        return 'DEATH OVERS ACE';
      case 'AR':
        return 'ALL-ROUND DYNAMO';
      case 'WK':
        return 'WICKETKEEPER ACE';
      default:
        return 'AUCTION STAR';
    }
  }
}
