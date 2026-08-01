"""Post-auction Best-XI scoring and Mini-mode disqualification.

Computed on-demand from already-persisted state (sold players + team
rosters) rather than stored separately — there is nothing to keep in sync."""
from __future__ import annotations

from collections import Counter

from app.data.repositories import player_repo, team_repo
from app.models.dtos import BestXiPlayerEntry, TeamResultEntry, TournamentResultsResponse
from app.models.entities import PlayerRole, PlayerStatus, TournamentStatus
from app.services.tournament_service import tournament_service


class ResultsService:
    async def compute_results(self, tournament_id: str) -> TournamentResultsResponse:
        tournament = await tournament_service.get(tournament_id)
        teams = await team_repo.list_all()
        teams = [t for t in teams if t.tournament_id == tournament_id]

        all_players = await player_repo.list_all()
        sold_players = [
            p for p in all_players if p.tournament_id == tournament_id and p.status == PlayerStatus.SOLD
        ]

        entries: list[TeamResultEntry] = []
        for team in teams:
            squad = [p for p in sold_players if p.sold_to_team_id == team.id]
            squad.sort(key=lambda p: p.rating or 0, reverse=True)
            best_xi_players = squad[: tournament.main_xi]
            team_score = float(sum(p.rating or 0 for p in best_xi_players))

            disqualified = False
            disqualification_reason: str | None = None
            if tournament.auction_mode.value == "mini" and tournament.min_role_counts:
                role_counts = Counter(p.role for p in squad)
                for role_code, min_count in tournament.min_role_counts.items():
                    try:
                        role = PlayerRole(role_code)
                    except ValueError:
                        continue
                    have = role_counts.get(role, 0)
                    if have < min_count:
                        disqualified = True
                        disqualification_reason = (
                            f"Needs at least {min_count} {role.value} player(s), squad has {have}"
                        )
                        break

            entries.append(
                TeamResultEntry(
                    team_id=team.id,
                    team_name=team.name,
                    squad_size=len(squad),
                    team_score=team_score,
                    rank=None,
                    disqualified=disqualified,
                    disqualification_reason=disqualification_reason,
                    best_xi=[
                        BestXiPlayerEntry(
                            player_id=p.id,
                            name=p.name,
                            role=p.role,
                            rating=p.rating,
                            sold_price=p.sold_price,
                        )
                        for p in best_xi_players
                    ],
                )
            )

        qualified = sorted(
            (e for e in entries if not e.disqualified), key=lambda e: (-e.team_score, e.team_name)
        )
        disqualified_entries = sorted(
            (e for e in entries if e.disqualified), key=lambda e: e.team_name
        )
        for rank, entry in enumerate(qualified, start=1):
            entry.rank = rank

        return TournamentResultsResponse(
            tournament_id=tournament_id,
            auction_mode=tournament.auction_mode,
            main_xi=tournament.main_xi,
            is_final=tournament.status == TournamentStatus.COMPLETED,
            teams=[*qualified, *disqualified_entries],
        )


results_service = ResultsService()
