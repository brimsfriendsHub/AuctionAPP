import { AuctionMode } from './tournament.model';
import { PlayerRole } from './player.model';

export interface BestXiPlayerEntry {
  player_id: string;
  name: string;
  role: PlayerRole;
  rating: number | null;
  sold_price: number | null;
}

export interface TeamResultEntry {
  team_id: string;
  team_name: string;
  squad_size: number;
  team_score: number;
  rank: number | null;
  disqualified: boolean;
  disqualification_reason: string | null;
  best_xi: BestXiPlayerEntry[];
}

export interface TournamentResultsResponse {
  tournament_id: string;
  auction_mode: AuctionMode;
  main_xi: number;
  is_final: boolean;
  teams: TeamResultEntry[];
}
