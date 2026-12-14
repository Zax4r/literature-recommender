"""Maintenance commands: `python -m app.cli sync-tags` и `localize-books`."""

import asyncio
import sys
from typing import Any

from sqlalchemy import select

from app.db.session import SessionLocal
from app.models import Book
from app.services.ai.agents import localizer
from app.services.tag_sync import sync_book_tags

BATCH_SIZE = 40


async def _localize_missing(limit: int | None = None) -> tuple[int, int]:
    """Переводит названия и авторов всех книг, у которых ещё нет русского кэша."""
    query = (
        select(Book.source_idx, Book.title, Book.author, Book.description, Book.genres)
        .where(Book.title_ru.is_(None))
        .order_by(Book.source_idx)
    )
    if limit is not None:
        query = query.limit(limit)
    with SessionLocal() as db:
        rows = db.execute(query).all()

    books: list[dict[str, Any]] = [
        {
            "source_idx": row.source_idx,
            "title": row.title,
            "author": row.author,
            "description": row.description,
            "genres": list(row.genres or []),
        }
        for row in rows
    ]
    translated_total = 0
    for start in range(0, len(books), BATCH_SIZE):
        batch = books[start : start + BATCH_SIZE]
        try:
            translated = await localizer._translate(batch)
        except Exception as exc:  # noqa: BLE001
            print(f"localize-books: batch failed: {exc}", file=sys.stderr, flush=True)
            continue
        if translated:
            localizer._save(translated)
            translated_total += len(translated)
        print(
            f"localize-books: {translated_total}/{len(books)} translated",
            flush=True,
        )
    return len(books), translated_total


def main() -> int:
    args = sys.argv[1:]
    if args == ["sync-tags"]:
        with SessionLocal() as db:
            tags, links = sync_book_tags(db)
        print(f"sync-tags: {tags} new tags, {links} new book-tag links")
        return 0
    if args and args[0] == "localize-books":
        limit: int | None = None
        if len(args) == 3 and args[1] == "--limit" and args[2].isdigit():
            limit = int(args[2])
        elif len(args) != 1:
            print("usage: python -m app.cli localize-books [--limit N]", file=sys.stderr)
            return 2
        pending, translated = asyncio.run(_localize_missing(limit))
        print(
            f"localize-books: {translated} translated, {pending - translated} left",
            flush=True,
        )
        return 0
    print(
        "usage: python -m app.cli [sync-tags | localize-books [--limit N]]",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
