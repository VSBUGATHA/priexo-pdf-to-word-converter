"""Tests for page-range parsing."""

from __future__ import annotations

import pytest

from priexo_converter.models import parse_page_range


def test_parse_all_and_empty():
    assert parse_page_range("All", 4) == [0, 1, 2, 3]
    assert parse_page_range("all", 3) == [0, 1, 2]
    assert parse_page_range("", 2) == [0, 1]


def test_parse_ranges_and_singles_preserves_order_and_dedups():
    assert parse_page_range("1-3, 5", 6) == [0, 1, 2, 4]
    assert parse_page_range("3, 1-3, 2", 5) == [2, 0, 1]


@pytest.mark.parametrize(
    "bad_range",
    ["0", "5", "2-1", "1-6", "abc", "1--3", "1-"],
)
def test_parse_invalid_ranges(bad_range: str):
    with pytest.raises(ValueError):
        parse_page_range(bad_range, 4)
