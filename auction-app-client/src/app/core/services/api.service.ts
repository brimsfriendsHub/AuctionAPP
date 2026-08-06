import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable } from 'rxjs';
import { Category, Tournament } from '../models/tournament.model';
import { MaxBidResponse, Team, TeamSquadResponse } from '../models/team.model';
import { BulkImportResult, Player } from '../models/player.model';
import { AuctionState } from '../models/auction.model';
import {
  LoginResponse,
  MessageResponse,
  PlayerDirectoryEntry,
  PlayerRegistrationEntry,
  RegisterRequest,
  UserProfile,
  UserProfileUpdateRequest,
} from '../models/user.model';
import { TournamentResultsResponse } from '../models/results.model';

@Injectable({ providedIn: 'root' })
export class ApiService {
  constructor(private http: HttpClient) {}

  // ---- auth --------------------------------------------------------------
  register(req: RegisterRequest): Observable<LoginResponse> {
    return this.http.post<LoginResponse>('/api/auth/register', req);
  }

  forgotPassword(email: string): Observable<MessageResponse> {
    return this.http.post<MessageResponse>('/api/auth/forgot-password', { email });
  }

  resetPassword(token: string, newPassword: string): Observable<MessageResponse> {
    return this.http.post<MessageResponse>('/api/auth/reset-password', {
      token,
      new_password: newPassword,
    });
  }

  // ---- tournaments -------------------------------------------------
  createTournament(payload: Partial<Tournament>): Observable<Tournament> {
    return this.http.post<Tournament>('/api/tournaments', payload);
  }

  listTournaments(): Observable<Tournament[]> {
    return this.http.get<Tournament[]>('/api/tournaments');
  }

  getTournament(id: string): Observable<Tournament> {
    return this.http.get<Tournament>(`/api/tournaments/${id}`);
  }

  updateRules(id: string, payload: Partial<Tournament>): Observable<Tournament> {
    return this.http.put<Tournament>(`/api/tournaments/${id}/rules`, payload);
  }

  deleteTournament(id: string): Observable<void> {
    return this.http.delete<void>(`/api/tournaments/${id}`);
  }

  // ---- categories ----------------------------------------------------
  addCategory(tournamentId: string, name: string, displayOrder: number, basePrice: number): Observable<Category> {
    return this.http.post<Category>(`/api/tournaments/${tournamentId}/categories`, {
      name,
      display_order: displayOrder,
      base_price: basePrice,
    });
  }

  listCategories(tournamentId: string): Observable<Category[]> {
    return this.http.get<Category[]>(`/api/tournaments/${tournamentId}/categories`);
  }

  updateCategory(categoryId: string, name: string, displayOrder: number, basePrice: number): Observable<Category> {
    return this.http.put<Category>(`/api/tournaments/categories/${categoryId}`, {
      name,
      display_order: displayOrder,
      base_price: basePrice,
    });
  }

  deleteCategory(categoryId: string): Observable<void> {
    return this.http.delete<void>(`/api/tournaments/categories/${categoryId}`);
  }

  // ---- teams -----------------------------------------------------------
  createTeam(
    tournamentId: string,
    name: string,
    ownerEmail?: string,
    ownerPassword?: string
  ): Observable<Team> {
    const payload: Record<string, string> = { name };
    if (ownerEmail && ownerPassword) {
      payload['owner_email'] = ownerEmail;
      payload['owner_password'] = ownerPassword;
    }
    return this.http.post<Team>(`/api/tournaments/${tournamentId}/teams`, payload);
  }

  listTeams(tournamentId: string): Observable<Team[]> {
    return this.http.get<Team[]>(`/api/tournaments/${tournamentId}/teams`);
  }

  joinTeam(joinCode: string, email: string, password: string): Observable<LoginResponse> {
    return this.http.post<LoginResponse>('/api/teams/join', { join_code: joinCode, email, password });
  }

  joinTeamAuthenticated(joinCode: string): Observable<LoginResponse> {
    return this.http.post<LoginResponse>('/api/teams/join-authenticated', { join_code: joinCode });
  }

  getSquad(teamId: string): Observable<TeamSquadResponse> {
    return this.http.get<TeamSquadResponse>(`/api/teams/${teamId}/squad`);
  }

  getMaxBid(teamId: string, tournamentId: string): Observable<MaxBidResponse> {
    return this.http.get<MaxBidResponse>(`/api/teams/${teamId}/max-bid`, {
      params: { tournament_id: tournamentId },
    });
  }

  // ---- players -----------------------------------------------------------
  createPlayer(tournamentId: string, payload: Partial<Player>): Observable<Player> {
    return this.http.post<Player>(`/api/tournaments/${tournamentId}/players`, payload);
  }

  updatePlayer(playerId: string, payload: Partial<Player>): Observable<Player> {
    return this.http.put<Player>(`/api/players/${playerId}`, payload);
  }

  listPlayers(tournamentId: string, status?: string): Observable<Player[]> {
    const params: Record<string, string> = status ? { status_filter: status } : {};
    return this.http.get<Player[]>(`/api/tournaments/${tournamentId}/players`, { params });
  }

  bulkImportPlayers(tournamentId: string, file: File): Observable<BulkImportResult> {
    const formData = new FormData();
    formData.append('file', file);
    return this.http.post<BulkImportResult>(
      `/api/tournaments/${tournamentId}/players/bulk-import`,
      formData
    );
  }

  uploadPlayerPhoto(playerId: string, file: File): Observable<Player> {
    const formData = new FormData();
    formData.append('file', file);
    return this.http.post<Player>(`/api/players/${playerId}/photo`, formData);
  }

  deletePlayerPhoto(playerId: string): Observable<Player> {
    return this.http.delete<Player>(`/api/players/${playerId}/photo`);
  }

  deletePlayer(playerId: string): Observable<void> {
    return this.http.delete<void>(`/api/players/${playerId}`);
  }

  // ---- player self-service (role: player) --------------------------------
  registerForTournament(tournamentId: string): Observable<Player> {
    return this.http.post<Player>(`/api/tournaments/${tournamentId}/players/register-self`, {});
  }

  unregisterFromTournament(tournamentId: string): Observable<void> {
    return this.http.delete<void>(`/api/tournaments/${tournamentId}/players/register-self`);
  }

  getMyProfile(): Observable<UserProfile> {
    return this.http.get<UserProfile>('/api/users/me');
  }

  updateMyProfile(req: UserProfileUpdateRequest): Observable<UserProfile> {
    return this.http.put<UserProfile>('/api/users/me', req);
  }

  uploadMyPhoto(file: File): Observable<UserProfile> {
    const formData = new FormData();
    formData.append('file', file);
    return this.http.post<UserProfile>('/api/users/me/photo', formData);
  }

  deleteMyPhoto(): Observable<UserProfile> {
    return this.http.delete<UserProfile>('/api/users/me/photo');
  }

  getMyRegistrations(): Observable<PlayerRegistrationEntry[]> {
    return this.http.get<PlayerRegistrationEntry[]>('/api/users/me/registrations');
  }

  deleteMyAccount(): Observable<void> {
    return this.http.delete<void>('/api/users/me');
  }

  // ---- admin: global player directory -------------------------------------
  getPlayerDirectory(): Observable<{ players: PlayerDirectoryEntry[] }> {
    return this.http.get<{ players: PlayerDirectoryEntry[] }>('/api/players/directory');
  }

  deletePlayerAccount(userId: string): Observable<void> {
    return this.http.delete<void>(`/api/players/directory/${userId}`);
  }

  // ---- results -------------------------------------------------------
  getResults(tournamentId: string): Observable<TournamentResultsResponse> {
    return this.http.get<TournamentResultsResponse>(`/api/tournaments/${tournamentId}/results`);
  }

  // ---- auction (REST parts) ---------------------------------------------
  getAuctionState(tournamentId: string): Observable<AuctionState> {
    return this.http.get<AuctionState>(`/api/tournaments/${tournamentId}/auction/state`);
  }

  setQueue(tournamentId: string, playerIds: string[]): Observable<AuctionState> {
    return this.http.put<AuctionState>(`/api/tournaments/${tournamentId}/auction/queue`, {
      player_ids: playerIds,
    });
  }

  startAuction(tournamentId: string): Observable<AuctionState> {
    return this.http.post<AuctionState>(`/api/tournaments/${tournamentId}/auction/start`, {});
  }
}
