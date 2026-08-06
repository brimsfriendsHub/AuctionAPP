import { PlayerRole } from './player.model';

export type Role = 'admin' | 'team_owner' | 'player';

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
  role?: Role; // defaults server-side to 'team_owner'; only 'team_owner' | 'player' are ever accepted
  full_name?: string;
  description?: string;
  phone_number?: string;
  preferred_role?: PlayerRole;
}

export interface LoginResponse {
  access_token: string;
  role: Role;
  user_id: string;
  team_id: string | null;
}

export interface UserSession {
  token: string;
  role: Role;
  userId: string;
  teamId: string | null;
}

export interface MessageResponse {
  message: string;
}

export interface UserProfile {
  user_id: string;
  email: string;
  role: Role;
  full_name: string | null;
  description: string | null;
  phone_number: string | null;
  preferred_role: PlayerRole | null;
  photo_url: string | null;
}

export interface UserProfileUpdateRequest {
  full_name: string;
  description?: string;
  phone_number?: string;
  preferred_role: PlayerRole;
}

export interface PlayerRegistrationEntry {
  tournament_id: string;
  tournament_name: string;
  tournament_status: string;
  player_id: string;
  player_status: string;
  category_id: string | null;
  active: boolean;
}

export interface PlayerDirectoryRegistration {
  tournament_id: string;
  tournament_name: string;
  tournament_status: string;
  player_id: string;
  player_status: string;
  category_id: string | null;
}

export interface PlayerDirectoryEntry {
  user_id: string;
  email: string;
  full_name: string | null;
  phone_number: string | null;
  preferred_role: PlayerRole | null;
  photo_url: string | null;
  active_registration_count: number;
  registrations: PlayerDirectoryRegistration[];
}
