"""Tests for lending rules (QT-131 Part 2: AC-4, AC-5, AC-6)."""

from datetime import date, timedelta

import pytest

from library import Book, Loan, LibraryStore, Member
from library.lending import borrow, free_copies, return_book

TODAY = date(2026, 12, 1)


@pytest.fixture
def store(tmp_path):
    lib = LibraryStore(str(tmp_path / "library.json"))
    lib.add_book(Book("b1", "Dune", "Herbert", 2))
    lib.add_book(Book("b2", "Emma", "Austen", 1))
    lib.add_book(Book("b3", "Ulysses", "Joyce", 5))
    lib.add_book(Book("b4", "Persuasion", "Austen", 5))
    lib.add_book(Book("b5", "Middlemarch", "Eliot", 5))
    lib.add_member(Member("m1", "Ana"))
    lib.add_member(Member("m2", "Ben"))
    return lib


def test_borrow_sets_due_date_14_days_later(store):
    loan = borrow(store, "m1", "b1", TODAY)
    assert loan.borrowed_on == "2026-12-01"
    assert loan.due_on == (TODAY + timedelta(days=14)).isoformat()
    assert loan.is_open


def test_borrow_reduces_free_copies_by_one(store):
    assert free_copies(store, "b1") == 2
    borrow(store, "m1", "b1", TODAY)
    assert free_copies(store, "b1") == 1


def test_borrow_refused_when_no_copy_free(store):
    borrow(store, "m2", "b2", TODAY)
    with pytest.raises(ValueError, match="no free copy"):
        borrow(store, "m1", "b2", TODAY)
    assert free_copies(store, "b2") == 0


def test_loan_limit_boundary(store):
    borrow(store, "m1", "b1", TODAY)
    borrow(store, "m1", "b3", TODAY)
    borrow(store, "m1", "b4", TODAY)
    with pytest.raises(ValueError, match="loan limit"):
        borrow(store, "m1", "b5", TODAY)
    assert sum(1 for loan in store.loans if loan.member_id == "m1") == 3


def test_loan_limit_allows_third_loan(store):
    borrow(store, "m1", "b1", TODAY)
    borrow(store, "m1", "b3", TODAY)
    borrow(store, "m1", "b4", TODAY)
    assert sum(1 for loan in store.loans if loan.member_id == "m1") == 3


def test_borrow_refused_with_unpaid_fine(store):
    store.members["m1"].unpaid_fine = 10
    with pytest.raises(ValueError, match="unpaid fine"):
        borrow(store, "m1", "b1", TODAY)
    assert store.loans == []


def test_borrow_unknown_member_or_book_raises(store):
    with pytest.raises(ValueError):
        borrow(store, "nobody", "b1", TODAY)
    with pytest.raises(ValueError):
        borrow(store, "m1", "nothing", TODAY)


def test_return_closes_loan_and_frees_copy(store):
    borrow(store, "m1", "b1", TODAY)
    loan = return_book(store, "m1", "b1", TODAY + timedelta(days=3))
    assert not loan.is_open
    assert loan.returned_on == "2026-12-04"
    assert free_copies(store, "b1") == 2


def test_return_of_book_not_held_raises(store):
    with pytest.raises(ValueError, match="does not hold"):
        return_book(store, "m1", "b1", TODAY)


def test_return_twice_raises(store):
    borrow(store, "m1", "b1", TODAY)
    return_book(store, "m1", "b1", TODAY)
    with pytest.raises(ValueError, match="does not hold"):
        return_book(store, "m1", "b1", TODAY)


def test_return_before_borrow_date_is_refused(store):
    borrow(store, "m1", "b1", date(2026, 12, 10))
    with pytest.raises(
        ValueError, match="return date 2026-12-01 is before borrow date 2026-12-10"
    ):
        return_book(store, "m1", "b1", date(2026, 12, 1))
    loan = store.loans[0]
    assert loan.is_open
    assert loan.returned_on is None
    assert loan.fine == 0
    assert store.members["m1"].unpaid_fine == 0
    assert free_copies(store, "b1") == 1


def test_return_with_corrupt_borrow_date_raises_value_error(store):
    store.loans.append(Loan("m1", "b1", "not-a-date", "2026-12-24"))
    with pytest.raises(ValueError, match="invalid borrow date"):
        return_book(store, "m1", "b1", TODAY)
    assert store.loans[0].is_open


def test_return_on_borrow_date_is_allowed_with_no_fine(store):
    borrow(store, "m1", "b1", date(2026, 12, 10))
    loan = return_book(store, "m1", "b1", date(2026, 12, 10))
    assert not loan.is_open
    assert loan.returned_on == "2026-12-10"
    assert loan.fine == 0
    assert store.members["m1"].unpaid_fine == 0
