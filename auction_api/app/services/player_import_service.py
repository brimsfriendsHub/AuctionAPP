"""Bulk player import from CSV, JSON, or Excel — all normalized to a common
PlayerImportRow shape before being committed via PlayerService."""
from __future__ import annotations

import io
import json

import pandas as pd
from pydantic import ValidationError

from app.data.repositories import category_repo, player_repo
from app.models.dtos import BulkImportResult, ImportRowError, PlayerImportRow
from app.models.entities import Player, PlayerRole, PlayerStats
from app.services.player_service import is_valid_indian_mobile

ROLE_ALIASES: dict[str, PlayerRole] = {
    "wk": PlayerRole.WK,
    "wicketkeeper": PlayerRole.WK,
    "keeper": PlayerRole.WK,
    "bat": PlayerRole.BAT,
    "batsman": PlayerRole.BAT,
    "batter": PlayerRole.BAT,
    "bowl": PlayerRole.BOWL,
    "bowler": PlayerRole.BOWL,
    "ar": PlayerRole.AR,
    "allrounder": PlayerRole.AR,
    "allrounders": PlayerRole.AR,
}


def _normalize_role(raw: str) -> PlayerRole | None:
    key = raw.strip().lower().replace("-", "").replace(" ", "")
    return ROLE_ALIASES.get(key)


class PlayerImportService:
    async def import_file(self, tournament_id: str, filename: str, content: bytes) -> BulkImportResult:
        rows = self._parse_rows(filename, content)

        categories = await category_repo.list_all()
        category_by_name = {c.name.lower(): c for c in categories if c.tournament_id == tournament_id}

        errors: list[ImportRowError] = []
        players_to_add: list[Player] = []

        for row_number, raw_row in enumerate(rows, start=1):
            try:
                row = PlayerImportRow.model_validate(raw_row)
            except ValidationError as exc:
                errors.append(ImportRowError(row_number=row_number, message=str(exc)))
                continue

            if not row.name or not row.name.strip():
                errors.append(ImportRowError(row_number=row_number, message="Player name is mandatory"))
                continue

            if not row.category_name or not row.category_name.strip():
                errors.append(ImportRowError(row_number=row_number, message="Category name is mandatory"))
                continue

            if not row.role or not str(row.role).strip():
                errors.append(ImportRowError(row_number=row_number, message="Role is mandatory"))
                continue

            if row.base_price is None or row.base_price <= 0:
                errors.append(ImportRowError(row_number=row_number, message="Valid base price (> 0) is mandatory"))
                continue

            if row.phone_number and not is_valid_indian_mobile(row.phone_number):
                errors.append(
                    ImportRowError(
                        row_number=row_number,
                        message=f"Phone number '{row.phone_number}' is not a valid 10-digit Indian mobile number",
                    )
                )
                continue

            category = category_by_name.get(row.category_name.lower().strip())
            if category is None:
                errors.append(
                    ImportRowError(
                        row_number=row_number,
                        message=f"Unknown category '{row.category_name}' — create it first",
                    )
                )
                continue

            if row.base_price < category.base_price:
                errors.append(
                    ImportRowError(
                        row_number=row_number,
                        message=(
                            f"Base price {row.base_price} is below the '{category.name}' "
                            f"category floor ({category.base_price})"
                        ),
                    )
                )
                continue

            role = _normalize_role(row.role)
            if role is None:
                errors.append(
                    ImportRowError(
                        row_number=row_number,
                        message=f"Unknown role '{row.role}' — expected WK, BAT, BOWL, or AR (or a common alias)",
                    )
                )
                continue

            players_to_add.append(
                Player(
                    tournament_id=tournament_id,
                    name=row.name,
                    category_id=category.id,
                    role=role,
                    base_price=row.base_price,
                    rating=row.rating,
                    phone_number=row.phone_number,
                    photo_url=row.photo_url,
                    stats=PlayerStats(
                        matches_played=row.matches_played,
                        runs=row.runs,
                        wickets=row.wickets,
                        average=row.average,
                        strike_rate=row.strike_rate,
                        economy=row.economy,
                        fantasy_points_total=row.fantasy_points_total,
                        fantasy_points_avg=row.fantasy_points_avg,
                    ),
                )
            )

        for player in players_to_add:
            await player_repo.add(player)

        return BulkImportResult(imported_count=len(players_to_add), errors=errors)

    def _parse_rows(self, filename: str, content: bytes) -> list[dict]:
        lower = filename.lower()
        if lower.endswith(".json"):
            data = json.loads(content.decode("utf-8"))
            if isinstance(data, dict):
                data = data.get("players", [])
            return data
        if lower.endswith(".csv"):
            df = pd.read_csv(io.BytesIO(content))
        elif lower.endswith(".xlsx") or lower.endswith(".xls"):
            df = pd.read_excel(io.BytesIO(content))
        else:
            raise ValueError(f"Unsupported file type: {filename} (expected .csv, .json, .xlsx)")
        df = df.rename(columns=lambda c: str(c).strip().lower().replace(" ", "_"))
        numeric_cols = df.select_dtypes(include="number").columns
        df[numeric_cols] = df[numeric_cols].fillna(0)
        return df.to_dict(orient="records")


player_import_service = PlayerImportService()
