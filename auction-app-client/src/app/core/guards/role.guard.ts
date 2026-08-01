import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { AuthService } from '../services/auth.service';
import { Role } from '../models/user.model';

export const roleGuard = (...allowedRoles: Role[]): CanActivateFn => {
  return () => {
    const auth = inject(AuthService);
    const router = inject(Router);
    const session = auth.session;
    if (!session) {
      return router.createUrlTree(['/login']);
    }
    if (!allowedRoles.includes(session.role)) {
      return router.createUrlTree(['/login']);
    }
    return true;
  };
};
