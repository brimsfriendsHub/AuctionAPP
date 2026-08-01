"""Server-authoritative roster/budget validation.

Every rule here is re-checked on every bid inside AuctionStateManager under
the per-tournament lock. The Angular client mirrors this math for instant UI
feedback only — it is never trusted as the source of truth.
"""
from __future__ import annotations

from dataclasses import dataclass

from app.models.entities import Category, Player, Team, Tournament


@dataclass
class RuleViolation:
    reason: str


class RosterRulesEngine:
    def has_squad_capacity(self, team: Team, tournament: Tournament) -> RuleViolation | None:
        if len(team.player_ids) >= tournament.squad_size_max:
            return RuleViolation(f"Squad is full ({tournament.squad_size_max} players)")
        return None

    def has_category_capacity(
        self, team: Team, tournament: Tournament, category_id: str, team_players: list[Player]
    ) -> RuleViolation | None:
        max_for_category = tournament.category_max_counts.get(category_id)
        if max_for_category is None:
            return None
        current_count = sum(1 for p in team_players if p.category_id == category_id)
        if current_count >= max_for_category:
            return RuleViolation(f"Category is full ({max_for_category} players max for this role)")
        return None

    def max_affordable_bid(
        self,
        tournament: Tournament,
        purse_remaining: float,
        team_players: list[Player],
        categories: list[Category],
    ) -> float:
        """Reserve-purse rule: must always keep enough purse aside to complete
        every category quota, not just reach squad_size_min. Reserve is the
        sum, over every category with a configured max, of (remaining
        unfilled slots in that category) x (that category's base price) —
        the exact cost of finishing the squad category-by-category, using
        each category's own admin-configured floor price rather than a
        cross-category cheapest-remaining-player guess."""
        category_counts: dict[str, int] = {}
        for p in team_players:
            category_counts[p.category_id] = category_counts.get(p.category_id, 0) + 1

        reserve = 0.0
        for category in categories:
            max_for_category = tournament.category_max_counts.get(category.id)
            if max_for_category is None:
                continue
            current_count = category_counts.get(category.id, 0)
            remaining_slots = max(0, max_for_category - current_count)
            reserve += remaining_slots * category.base_price

        return max(0.0, purse_remaining - reserve)

    def can_afford_bid(
        self,
        tournament: Tournament,
        purse_remaining: float,
        bid_amount: float,
        team_players: list[Player],
        categories: list[Category],
    ) -> RuleViolation | None:
        max_affordable = self.max_affordable_bid(tournament, purse_remaining, team_players, categories)
        if bid_amount > max_affordable:
            return RuleViolation(
                f"Bid of {bid_amount} exceeds max affordable ({max_affordable}) "
                "after reserving purse to complete remaining category quotas"
            )
        return None

    def validate_bid(
        self,
        team: Team,
        tournament: Tournament,
        category_id: str,
        team_players: list[Player],
        purse_remaining: float,
        bid_amount: float,
        categories: list[Category],
    ) -> RuleViolation | None:
        return (
            self.has_squad_capacity(team, tournament)
            or self.has_category_capacity(team, tournament, category_id, team_players)
            or self.can_afford_bid(tournament, purse_remaining, bid_amount, team_players, categories)
        )


roster_rules_engine = RosterRulesEngine()
