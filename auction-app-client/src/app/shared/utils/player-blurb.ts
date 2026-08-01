import { PlayerStats } from '../../core/models/player.model';

export function playerBlurb(categoryName: string, stats: PlayerStats | undefined): string {
  const parts: string[] = [];
  if (categoryName) parts.push(categoryName);

  if (stats) {
    if (stats.matches_played) parts.push(`${stats.matches_played} matches`);
    if (stats.runs) parts.push(`${stats.runs} runs`);
    if (stats.average) parts.push(`avg ${stats.average}`);
    if (stats.strike_rate) parts.push(`SR ${stats.strike_rate}`);
    if (stats.wickets) parts.push(`${stats.wickets} wkts`);
    if (stats.economy) parts.push(`econ ${stats.economy}`);
  }

  if (parts.length <= 1) parts.push('Stats not available yet');
  return parts.join(' • ');
}
