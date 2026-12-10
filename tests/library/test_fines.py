"""Tests for fines and payment (QT-131 Part 3: AC-7)."""

from datetime import date, timedelta

import pytest

from library import Book, LibraryStore, Member
from library.fines import fine_for, pay_fine
from library.lending import borrow, return_book

TODAY = date(2026, 12, 1)


@pytest.fixture
def store(tmp_path):
    lib = LibraryStore(str(tmp_path / "library.json"))
    lib.add_book(Book("b1", "Dune", "Herbert", 5))
    lib.add_member(Member("m1", "Ana"))
    return lib


@pytest.mark.parametrize(
    "late, expected",
    [(0, 0), (1, 10), (19, 190), (20, 200), (21, 200), (100, 200)],
    ids=["on-time", "one-day", "19-days", "cap-at-20", "21-days", "far-over-cap"],
)
def test_fine_for_rate_and_cap(late, expected):
    assert fine_for(late) == expected


def test_late_return_records_fine_and_adds_to_member(store):
    borrow(store, "m1", "b1", TODAY)
    due = TODAY + timedelta(days=14)
    loan = return_book(store, "m1", "b1", due + timedelta(days=3))
    assert loan.fine == 30
    assert store.members["m1"].unpaid_fine == 30


def test_on_time_return_has_no_fine(store):
    borrow(store, "m1", "b1", TODAY)
    loan = return_book(store, "m1", "b1", TODAY + timedelta(days=14))
    assert loan.fine == 0
    assert store.members["m1"].unpaid_fine == 0


def test_return_fine_is_capped_at_200(store):
    borrow(store, "m1", "b1", TODAY)
    loan = return_book(store, "m1", "b1", TODAY + timedelta(days=14 + 41))
    assert loan.fine == 200


def test_pay_fine_reduces_fine(store):
    store.members["m1"].unpaid_fine = 50
    assert pay_fine(store, "m1", 20) == 30
    assert store.members["m1"].unpaid_fine == 30


def test_pay_fine_never_below_zero(store):
    store.members["m1"].unpaid_fine = 30
    assert pay_fine(store, "m1", 100) == 0
    assert store.members["m1"].unpaid_fine == 0


@pytest.mark.parametrize("amount", [-1, 20.5, True], ids=["negative", "float", "bool"])
def test_pay_fine_rejects_bad_amount(store, amount):
    store.members["m1"].unpaid_fine = 50
    with pytest.raises(ValueError):
        pay_fine(store, "m1", amount)
    assert store.members["m1"].unpaid_fine == 50
