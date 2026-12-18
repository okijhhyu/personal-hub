from datetime import date

import pytest

from app.services.tarot import (
    CARDS,
    POSITIONS,
    SLOTS,
    daily_card,
    daily_reading,
    describe,
    layout,
)


def test_deck_contains_22_unique_cards():
    assert len(CARDS) == 22
    assert len({card["id"] for card in CARDS}) == 22


def test_spread_contains_seven_unique_cards():
    result = layout(123, date(2026, 12, 17))

    assert len(result) == SLOTS
    assert len({card_id for card_id, _ in result}) == SLOTS


def test_layout_is_deterministic():
    day = date(2026, 12, 17)

    assert layout(123, day) == layout(123, day)


def test_different_users_have_independent_layouts():
    day = date(2026, 12, 17)

    assert layout(123, day) != layout(456, day)


def test_daily_reading_contains_seven_cards():
    result = daily_reading(123, date(2026, 12, 17), "ru")

    assert len(result["cards"]) == 7
    assert result["language"] == "ru"


def test_daily_reading_has_all_positions():
    result = daily_reading(123, date(2026, 12, 17), "ru")

    assert [card["position_id"] for card in result["cards"]] == list(range(7))


def test_russian_and_english_localization():
    ru = describe(17, False, "ru")
    en = describe(17, False, "en")

    assert ru["name"] == "Звезда"
    assert en["name"] == "The Star"
    assert ru["meaning"]
    assert en["meaning"]


def test_reversed_card_has_different_meaning():
    upright = describe(17, False, "ru")
    reversed_card = describe(17, True, "ru")

    assert upright["meaning"] != reversed_card["meaning"]


def test_invalid_card_id():
    with pytest.raises(ValueError):
        describe(22, False, "ru")


def test_unknown_language_falls_back_to_english():
    # describe() and daily_reading() share one rule: only "ru" and "en" exist, anything else is English
    assert describe(17, False, "de") == describe(17, False, "en")


def test_invalid_position():
    with pytest.raises(ValueError):
        describe(17, False, "ru", slot=7)


def test_positions_count():
    assert len(POSITIONS) == 7