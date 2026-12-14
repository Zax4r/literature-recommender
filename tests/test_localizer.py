"""Локализация карточек: кэш русских названий и безопасный разбор ответа LLM."""

from typing import Any

import pytest

from app.services.ai.agents import localizer


def test_shop_search_uses_only_russian_names() -> None:
    from app.services.ai.agents.book_shop_agent import _search_terms

    book = {
        "title": "Владыка драконов",
        "author": "Анжела Найт",
        "title_original": "Master of Dragons",
        "author_original": "Angela Knight",
    }
    assert _search_terms(book) == "Владыка драконов Анжела Найт"


def test_store_templates_split_languages_and_add_goodreads() -> None:
    from urllib.parse import unquote

    from app.services.ai.agents.book_shop_agent import _template_stores

    stores = _template_stores(
        {
            "title": "Владыка драконов",
            "author": "Анжела Найт",
            "title_original": "Master of Dragons",
            "author_original": "Angela Knight",
        }
    )
    ru = [s for s in stores if s["region"] == "ru"]
    intl = [s for s in stores if s["region"] == "intl"]
    catalog = [s for s in stores if s["region"] == "catalog"]

    assert ru and intl
    assert all("Master of Dragons" not in unquote(s["url"]) for s in ru)
    assert all("Владыка драконов" not in unquote(s["url"]) for s in intl)
    assert len(catalog) == 1
    assert catalog[0]["name"] == "Goodreads"
    assert "Master of Dragons" in unquote(catalog[0]["url"])


def test_parse_accepts_only_known_source_idxs() -> None:
    raw = (
        '{"books": ['
        '{"source_idx": 1, "title_ru": "Дюна", "author_ru": "Фрэнк Герберт"},'
        '{"source_idx": 99, "title_ru": "Выдумка", "author_ru": "Кто-то"},'
        '{"source_idx": 2, "title_ru": "", "author_ru": "Пусто"}'
        "]}"
    )
    assert localizer._parse(raw, {1, 2}) == {1: ("Дюна", "Фрэнк Герберт")}


@pytest.mark.anyio
async def test_localize_cards_uses_cache(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        localizer, "_load_cached", lambda _: {1: ("Дюна", "Фрэнк Герберт")}
    )

    async def no_translation(_: list[dict[str, Any]]) -> dict[int, tuple[str, str]]:
        raise AssertionError("перевод не должен вызываться: всё уже в кэше")

    monkeypatch.setattr(localizer, "_translate", no_translation)
    cards = [{"source_idx": 1, "title": "Dune", "author": "Frank Herbert"}]
    out = await localizer.localize_cards(cards)
    assert out[0]["title_ru"] == "Дюна"
    assert out[0]["author_ru"] == "Фрэнк Герберт"
    assert out[0]["title"] == "Dune"


@pytest.mark.anyio
async def test_localize_cards_saves_new_translations(monkeypatch: pytest.MonkeyPatch) -> None:
    saved: dict[int, tuple[str, str]] = {}
    monkeypatch.setattr(localizer, "_load_cached", lambda _: {})
    monkeypatch.setattr(localizer, "_save", lambda values: saved.update(values))

    async def translate(cards: list[dict[str, Any]]) -> dict[int, tuple[str, str]]:
        assert [c["source_idx"] for c in cards] == [2]
        return {2: ("Галаад", "Мэрилин Робинсон")}

    monkeypatch.setattr(localizer, "_translate", translate)
    cards = [{"source_idx": 2, "title": "Gilead", "author": "Marilynne Robinson"}]
    out = await localizer.localize_cards(cards)
    assert out[0]["title_ru"] == "Галаад"
    assert saved == {2: ("Галаад", "Мэрилин Робинсон")}
