export type PlayerStatus = 'available' | 'in_auction' | 'sold' | 'unsold';
export type PlayerRole = 'WK' | 'BAT' | 'BOWL' | 'AR';

export const PLAYER_ROLES: PlayerRole[] = ['WK', 'BAT', 'BOWL', 'AR'];

export interface PlayerStats {
  matches_played: number;
  runs: number;
  wickets: number;
  average: number;
  strike_rate: number;
  economy: number;
  fantasy_points_total: number;
  fantasy_points_avg: number;
  recent_form: { match_label: string; runs: number; wickets: number; fantasy_points: number }[];
}

export interface Player {
  id: string;
  tournament_id: string;
  name: string;
  category_id: string;
  role: PlayerRole;
  base_price: number;
  status: PlayerStatus;
  sold_to_team_id: string | null;
  sold_price: number | null;
  photo_url: string | null;
  rating: number | null;
  phone_number: string | null;
  stats: PlayerStats;
  row_version: number;
}

export interface BulkImportResult {
  imported_count: number;
  errors: { row_number: number; message: string }[];
}
