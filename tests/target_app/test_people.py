from __future__ import annotations

from fastapi.testclient import TestClient

from target_app.app import app
from target_app.people import AN_UNPRICED_TITLE, pay_grades_and_bands

"""What a job title is worth, in an HR system's shape.

The regression net for an endpoint whose whole job is to be believed by a
vendor's SDK: levels carry their titles, the band is three figures and a
currency, and nothing anywhere is a person. Renaming any of that here would
break the adapter and nothing in this repo.

One of these is about what the fixture is *for* rather than what it says: one
title has to be missing, or the consumer's "no band for this title" path is
never walked outside a unit test.
"""


def test_every_level_carries_a_band_and_a_currency() -> None:
    # The three figures and the currency are what a consumer reads. A level
    # that answered a midpoint alone would let a cost be published as though it
    # were measured to the dollar.
    for level in _levels():
        assert level["min"] <= level["mid"] <= level["max"]
        assert level["currencyCode"] == "USD"
        assert level["compensationType"] == "Salary"


def test_titles_hang_off_levels_rather_than_levels_off_titles() -> None:
    # The direction the real endpoint answers in. Inverting it here would let
    # an adapter be written that a real account then breaks.
    for level in _levels():
        assert level["jobTitles"], "a level with no titles prices nothing"

        for title in level["jobTitles"]:
            assert set(title) == {"id", "jobTitle"}


def test_one_title_the_shop_employs_is_deliberately_unpriced() -> None:
    # The absent-figure path, kept alive by the fixture rather than by a
    # comment promising somebody will remember to test it.
    assert AN_UNPRICED_TITLE not in _priced_titles()


def test_a_band_stated_by_its_figures_has_no_percentage_range() -> None:
    # BambooHR's own rule, and the shape it says it in: an object beside three
    # plain numbers, its value null for a band stated by them.
    for level in _levels():
        assert level["percentageRange"] == {"value": None, "errors": [], "warnings": []}


def test_the_bands_are_served_where_bamboohr_publishes_them() -> None:
    answer = TestClient(app).get("/bamboohr/api/v1/pay-grades-and-bands")

    assert answer.status_code == 200
    assert answer.json() == pay_grades_and_bands()


def _levels() -> list[dict]:
    return [
        level
        for group in pay_grades_and_bands()["groups"]
        for level in group["levels"]
    ]


def _priced_titles() -> set[str]:
    return {
        title["jobTitle"]
        for level in _levels()
        for title in level["jobTitles"]
    }
