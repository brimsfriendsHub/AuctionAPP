import { animate, style, transition, trigger } from '@angular/animations';

export const cardInOutAnimation = trigger('cardInOut', [
  transition(':enter', [
    style({ opacity: 0, transform: 'scale(0.6) translateY(120px) rotate(-3deg)' }),
    animate('650ms cubic-bezier(.22,1.6,.36,1)', style({ opacity: 1, transform: 'scale(1) translateY(0) rotate(0)' })),
  ]),
  transition(':leave', [
    animate(
      '450ms cubic-bezier(.55,0,.85,.35)',
      style({ opacity: 0, transform: 'scale(0.75) translateY(-90px) rotate(3deg)' })
    ),
  ]),
]);

export const bidPulseAnimation = trigger('bidPulse', [
  transition('* => *', [
    style({ transform: 'scale(1.12)', color: 'var(--color-accent)' }),
    animate('320ms ease-out', style({ transform: 'scale(1)', color: '*' })),
  ]),
]);
