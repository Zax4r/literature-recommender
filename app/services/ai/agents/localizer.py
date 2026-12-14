"""Ленивая локализация карточек каталога: русские названия и авторы.

Каталог собран из англоязычного источника, поэтому названия и авторы в нём
английские, а описания и жанры — уже русские. Русские магазины плохо ищут по
английскому названию, поэтому переводятся только те книги, которые попали в
рекомендацию. Результат кэшируется в `books.title_ru` / `books.author_ru`.
"""

import json
import logging
from typing import Any

from fastapi.concurrency import run_in_threadpool
from sqlalchemy import select, update

from app.core.config import settings
from app.db.session import SessionLocal
from app.models import Book
from app.services.ai import PROJECT_ROOT
from app.services.ai.clients.llm import chat_completion
from app.services.ai.guard import parse_json_llm, wrap_untrusted

logger = logging.getLogger("localizer")

LOCALIZER_PROMPT = (PROJECT_ROOT / "prompts" / "book_localizer_prompt.txt").read_text(
    encoding="utf-8"
)

MAX_TITLE_CHARS = 300
MAX_AUTHOR_CHARS = 200
DESCRIPTION_CHARS = 350


def _load_cached(source_idxs: list[int]) -> dict[int, tuple[str, str | None]]:
    """Читает уже переведённые карточки; сбой БД не должен ломать рекомендации."""
    try:
        with SessionLocal() as db:
            rows = db.execute(
                select(Book.source_idx, Book.title_ru, Book.author_ru).where(
                    Book.source_idx.in_(source_idxs)
                )
            ).all()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Не удалось прочитать переводы из БД: %s", exc)
        return {}
    return {
        row.source_idx: (row.title_ru, row.author_ru)
        for row in rows
        if row.title_ru
    }


def _save(translations: dict[int, tuple[str, str]]) -> None:
    """Кэширует переводы; ошибка записи не отменяет уже полученный ответ."""
    try:
        with SessionLocal() as db:
            for source_idx, (title_ru, author_ru) in translations.items():
                db.execute(
                    update(Book)
                    .where(Book.source_idx == source_idx)
                    .values(title_ru=title_ru, author_ru=author_ru)
                )
            db.commit()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Не удалось сохранить переводы в БД: %s", exc)


def _payload(cards: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "source_idx": card["source_idx"],
            "title": card.get("title", ""),
            "author": card.get("author", ""),
            "genres": (card.get("genres") or [])[:5],
            "description": (card.get("description") or "")[:DESCRIPTION_CHARS],
        }
        for card in cards
    ]


def _as_int(value: Any) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    return None


def _parse(raw: str | None, allowed: set[int]) -> dict[int, tuple[str, str]]:
    parsed = parse_json_llm(raw)
    items = parsed.get("books") if isinstance(parsed, dict) else parsed
    if not isinstance(items, list):
        return {}
    out: dict[int, tuple[str, str]] = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        source_idx = _as_int(item.get("source_idx"))
        if source_idx is None or source_idx not in allowed:
            continue
        title = str(item.get("title_ru") or "").strip()
        author = str(item.get("author_ru") or "").strip()
        if not title or not author:
            continue
        out[source_idx] = (title[:MAX_TITLE_CHARS], author[:MAX_AUTHOR_CHARS])
    return out


async def _translate(cards: list[dict[str, Any]]) -> dict[int, tuple[str, str]]:
    content = wrap_untrusted(
        json.dumps(_payload(cards), ensure_ascii=False), "данные книг для перевода"
    )
    raw = await chat_completion(
        settings.EXTRACTOR_MODEL,
        LOCALIZER_PROMPT,
        content,
        json_mode=True,
        temperature=0.1,
    )
    return _parse(raw, {card["source_idx"] for card in cards})


async def localize_cards(cards: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Добавляет к карточкам `title_ru`/`author_ru`, переводя только недостающие."""
    if not cards:
        return cards

    source_idxs = sorted(
        {
            int(card["source_idx"])
            for card in cards
            if isinstance(card.get("source_idx"), int)
        }
    )
    if not source_idxs:
        return cards

    cached = await run_in_threadpool(_load_cached, source_idxs)
    missing = [
        card
        for card in cards
        if isinstance(card.get("source_idx"), int)
        and card["source_idx"] not in cached
    ]
    if missing:
        try:
            translated = await _translate(missing)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Перевод карточек не удался: %s", exc)
            translated = {}
        if translated:
            await run_in_threadpool(_save, translated)
            cached.update(translated)

    out: list[dict[str, Any]] = []
    for card in cards:
        source_idx = card.get("source_idx")
        title_ru, author_ru = (
            cached.get(source_idx, (None, None))
            if isinstance(source_idx, int)
            else (None, None)
        )
        out.append({**card, "title_ru": title_ru, "author_ru": author_ru})
    return out
