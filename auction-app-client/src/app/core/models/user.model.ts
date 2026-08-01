export type Role = 'admin' | 'team_owner';

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  email: string;
  password: string;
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
