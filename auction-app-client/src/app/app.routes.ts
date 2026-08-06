import { Routes } from '@angular/router';
import { authGuard } from './core/guards/auth.guard';
import { roleGuard } from './core/guards/role.guard';

export const routes: Routes = [
  { path: '', pathMatch: 'full', redirectTo: 'login' },
  {
    path: 'login',
    loadComponent: () => import('./auth/login/login.component').then((m) => m.LoginComponent),
  },
  {
    path: 'join',
    loadComponent: () => import('./auth/join/join.component').then((m) => m.JoinComponent),
  },
  {
    path: 'signup',
    loadComponent: () => import('./auth/signup/signup.component').then((m) => m.SignupComponent),
  },
  {
    path: 'forgot-password',
    loadComponent: () =>
      import('./auth/forgot-password/forgot-password.component').then((m) => m.ForgotPasswordComponent),
  },
  {
    path: 'reset-password',
    loadComponent: () =>
      import('./auth/reset-password/reset-password.component').then((m) => m.ResetPasswordComponent),
  },
  {
    path: 'tournaments',
    canActivate: [authGuard],
    loadComponent: () =>
      import('./admin/tournament-setup/tournament-list.component').then((m) => m.TournamentListComponent),
  },
  {
    path: 'admin',
    canActivate: [roleGuard('admin')],
    loadComponent: () =>
      import('./admin/tournament-setup/tournament-list.component').then((m) => m.TournamentListComponent),
  },
  {
    path: 'admin/players',
    canActivate: [roleGuard('admin')],
    loadComponent: () =>
      import('./admin/player-management/player-management.component').then((m) => m.PlayerManagementComponent),
  },
  {
    path: 'admin/player-directory',
    canActivate: [roleGuard('admin')],
    loadComponent: () =>
      import('./admin/player-directory/player-directory.component').then((m) => m.PlayerDirectoryComponent),
  },
  {
    path: 'admin/:id',
    canActivate: [roleGuard('admin')],
    loadComponent: () =>
      import('./admin/tournament-setup/tournament-detail.component').then((m) => m.TournamentDetailComponent),
  },
  {
    path: 'admin/:id/control',
    canActivate: [roleGuard('admin')],
    loadComponent: () =>
      import('./admin/auction-control/auction-control.component').then((m) => m.AuctionControlComponent),
  },
  {
    path: 'auction/:id',
    canActivate: [authGuard],
    loadComponent: () =>
      import('./auction-room/live-auction/live-auction.component').then((m) => m.LiveAuctionComponent),
  },
  {
    path: 'team/:id',
    canActivate: [authGuard],
    loadComponent: () => import('./team-dashboard/my-squad/my-squad.component').then((m) => m.MySquadComponent),
  },
  {
    path: 'results/:id',
    canActivate: [authGuard],
    loadComponent: () =>
      import('./tournament-results/tournament-results.component').then((m) => m.TournamentResultsComponent),
  },
  {
    path: 'profile/photo',
    canActivate: [roleGuard('player')],
    loadComponent: () => import('./player/photo-step/photo-step.component').then((m) => m.PhotoStepComponent),
  },
  {
    path: 'my-profile',
    canActivate: [roleGuard('player')],
    loadComponent: () => import('./player/my-profile/my-profile.component').then((m) => m.MyProfileComponent),
  },
];
