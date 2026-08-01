export type AuctionStatus = 'not_started' | 'player_on_block' | 'paused' | 'completed';

export interface AuctionState {
  tournament_id: string;
  round_number: number;
  status: AuctionStatus;
  current_player_id: string | null;
  current_highest_bid: number;
  current_highest_team_id: string | null;
  timer_ends_at_utc: string | null;
  paused_remaining_seconds: number | null;
  player_queue: string[];
  unsold_pool: string[];
  sold_player_ids: string[];
  current_player_bid_history: { id: string; player_id: string; team_id: string; amount: number; timestamp: string }[];
}

export interface PlayerPresentedEvent {
  player_id: string;
  name: string;
  category_id: string;
  base_price: number;
  timer_seconds: number;
  timer_ends_at_utc: string;
}

export interface BidUpdatedEvent {
  team_id: string;
  amount: number;
  timer_ends_at_utc: string | null;
}

export interface PlayerSoldEvent {
  player_id: string;
  team_id: string;
  amount: number;
}

export interface PlayerUnsoldEvent {
  player_id: string;
}

export interface TeamPurseUpdatedEvent {
  team_id: string;
  purse_remaining: number;
}

export interface BidRejectedEvent {
  reason: string;
}

export interface PresenceUpdatedEvent {
  connected_team_ids: string[];
  admin_connected: boolean;
}
