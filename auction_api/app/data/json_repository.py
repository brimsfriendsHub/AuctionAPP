"""Generic JSON-file-backed repository.

Each entity type maps to one file. Writes are atomic (write to a temp file,
then os.replace) and guarded by a per-file asyncio.Lock so concurrent admin
edits to the same file can't interleave and corrupt it. Reads/writes to
different files never block each other.
"""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from typing import Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)

_locks: dict[str, asyncio.Lock] = {}


def _lock_for(path: Path) -> asyncio.Lock:
    key = str(path)
    if key not in _locks:
        _locks[key] = asyncio.Lock()
    return _locks[key]


class JsonRepository(Generic[T]):
    def __init__(self, data_dir: Path, filename: str, model: type[T]):
        self._path = data_dir / filename
        self._model = model
        data_dir.mkdir(parents=True, exist_ok=True)
        if not self._path.exists():
            self._path.write_text("[]", encoding="utf-8")

    async def list_all(self) -> list[T]:
        async with _lock_for(self._path):
            return self._read()

    async def get(self, entity_id: str) -> T | None:
        items = await self.list_all()
        return next((i for i in items if i.id == entity_id), None)

    async def add(self, entity: T) -> T:
        async with _lock_for(self._path):
            items = self._read()
            items.append(entity)
            self._write(items)
            return entity

    async def update(self, entity: T) -> T:
        async with _lock_for(self._path):
            items = self._read()
            for idx, existing in enumerate(items):
                if existing.id == entity.id:
                    entity.row_version = existing.row_version + 1
                    items[idx] = entity
                    self._write(items)
                    return entity
            raise ValueError(f"Entity {entity.id} not found in {self._path.name}")

    async def delete(self, entity_id: str) -> None:
        async with _lock_for(self._path):
            items = self._read()
            items = [i for i in items if i.id != entity_id]
            self._write(items)

    def _read(self) -> list[T]:
        raw = json.loads(self._path.read_text(encoding="utf-8") or "[]")
        return [self._model.model_validate(item) for item in raw]

    def _write(self, items: list[T]) -> None:
        payload = json.dumps([item.model_dump(mode="json") for item in items], indent=2)
        tmp_path = self._path.with_suffix(".tmp")
        tmp_path.write_text(payload, encoding="utf-8")
        os.replace(tmp_path, self._path)


class SingleJsonStore(Generic[T]):
    """Same atomic-write/locking guarantees as JsonRepository, but for a
    single object per file (used for the AuctionState snapshot)."""

    def __init__(self, data_dir: Path, filename: str, model: type[T]):
        self._path = data_dir / filename
        self._model = model
        data_dir.mkdir(parents=True, exist_ok=True)

    async def load(self) -> T | None:
        async with _lock_for(self._path):
            if not self._path.exists():
                return None
            raw = json.loads(self._path.read_text(encoding="utf-8"))
            return self._model.model_validate(raw)

    async def save(self, entity: T) -> None:
        async with _lock_for(self._path):
            payload = entity.model_dump_json(indent=2)
            tmp_path = self._path.with_suffix(".tmp")
            tmp_path.write_text(payload, encoding="utf-8")
            os.replace(tmp_path, self._path)
