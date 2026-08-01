export interface Team {
  id: string;
  tournament_id: string;
  name: string;
  owner_user_id: string | null;
  join_code: string;
  purse_total: number;
  player_ids: string[];
  row_version: number;
}

export interface TeamSquadPlayer {
  id: string;
  name: string;
  category_id: string;
  role: string;
  photo_url: string | null;
  rating: number | null;
  base_price: number;
  sold_price: number | null;
  stats: Record<string, unknown>;
}

export interface TeamSquadResponse {
  team_id: string;
  team_name: string;
  tournament_id: string;
  purse_total: number;
  purse_spent: number;
  purse_remaining: number;
  player_count: number;
  players: TeamSquadPlayer[];
}

export interface MaxBidResponse {
  team_id: string;
  max_affordable_bid: number;
  purse_remaining: number;
  squad_count: number;
}
