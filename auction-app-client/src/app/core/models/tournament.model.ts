export interface BidIncrementRule {
  up_to_amount: number;
  increment: number;
}

export type TournamentStatus = 'draft' | 'teams_locked' | 'auction_in_progress' | 'completed';
export type AuctionMode = 'mega' | 'mini';

export interface Tournament {
  id: string;
  name: string;
  status: TournamentStatus;
  purse_per_team: number;
  squad_size_max: number;
  squad_size_min: number;
  main_xi: number;
  substitutes: number;
  category_min_counts: Record<string, number>;
  category_max_counts: Record<string, number>;
  increment_ladder: BidIncrementRule[];
  timer_seconds: number;
  anti_snipe_seconds: number;
  auction_mode: AuctionMode;
  min_role_counts: Record<string, number>;
  team_ids: string[];
  category_ids: string[];
  created_at: string;
  row_version: number;
}

export interface Category {
  id: string;
  tournament_id: string;
  name: string;
  display_order: number;
  base_price: number;
  row_version: number;
}
