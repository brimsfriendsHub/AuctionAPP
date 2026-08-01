import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { BehaviorSubject, Observable, tap } from 'rxjs';
import { LoginRequest, LoginResponse, UserSession } from '../models/user.model';

const STORAGE_KEY = 'auction_app_session';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private sessionSubject = new BehaviorSubject<UserSession | null>(this.loadFromStorage());
  readonly session$ = this.sessionSubject.asObservable();

  constructor(private http: HttpClient) {}

  get session(): UserSession | null {
    return this.sessionSubject.value;
  }

  login(req: LoginRequest): Observable<LoginResponse> {
    return this.http.post<LoginResponse>('/api/auth/login', req).pipe(tap((res) => this.setSession(res)));
  }

  setSession(res: LoginResponse): void {
    const session: UserSession = {
      token: res.access_token,
      role: res.role,
      userId: res.user_id,
      teamId: res.team_id,
    };
    sessionStorage.setItem(STORAGE_KEY, JSON.stringify(session));
    this.sessionSubject.next(session);
  }

  logout(): void {
    sessionStorage.removeItem(STORAGE_KEY);
    this.sessionSubject.next(null);
  }

  private loadFromStorage(): UserSession | null {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    return raw ? (JSON.parse(raw) as UserSession) : null;
  }
}
