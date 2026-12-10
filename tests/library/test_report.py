"""Tests for the overdue CSV report (QT-131 Part 3: AC-8)."""

from datetime import date, timedelta

import pytest

from library import Book, LibraryStore, Member
from library.lending import borrow, return_book
from library.report import overdue_report

TODAY = date(2026, 12, 1)
HEADER = "member,book,due_date,days_late,fine\n"


@pytest.fixture
def store(tmp_path):
    lib = LibraryStore(str(tmp_path / "library.json"))
    lib.add_book(Book("b1", "Dune", "Herbert", 5))
    lib.add_book(Book("b2", "Emma", "Austen", 5))
    lib.add_member(Member("m1", "Ana"))
    lib.add_member(Member("m2", "Ben"))
    return lib


def test_empty_report_is_header_only(store):
    assert overdue_report(store, TODAY) == HEADER


def test_loans_not_yet_due_are_left_out(store):
    borrow(store, "m1", "b1", TODAY)
    assert overdue_report(store, TODAY + timedelta(days=14)) == HEADER


def test_rows_sorted_by_days_late_descending(store):
    borrow(store, "m1", "b1", TODAY)
    borrow(store, "m2", "b2", TODAY)
    report = overdue_report(store, TODAY + timedelta(days=14 + 7))
    # Equal days_late and due date: tie broken by member id (assumption A-9).
    assert report == (HEADER + "m1,b1,2026-12-15,7,70\n" + "m2,b2,2026-12-15,7,70\n")


def test_days_late_order_and_values(store):
    borrow(store, "m1", "b1", TODAY)
    borrow(store, "m2", "b2", TODAY + timedelta(days=5))
    report = overdue_report(store, TODAY + timedelta(days=14 + 9))
    assert report == (HEADER + "m1,b1,2026-12-15,9,90\n" + "m2,b2,2026-12-20,4,40\n")


def test_fine_in_report_is_capped(store):
    borrow(store, "m1", "b1", TODAY)
    report = overdue_report(store, TODAY + timedelta(days=14 + 60))
    assert report.splitlines()[1] == "m1,b1,2026-12-15,60,200"


def test_formula_like_ids_are_neutralised_in_csv(tmp_path):
    lib = LibraryStore(str(tmp_path / "library.json"))
    lib.add_book(Book("=HYPERLINK", "Dune", "Herbert", 1))
    lib.add_member(Member("+cmd", "Ana"))
    borrow(lib, "+cmd", "=HYPERLINK", TODAY)
    report = overdue_report(lib, TODAY + timedelta(days=20))
    assert report.splitlines()[1] == "'+cmd,'=HYPERLINK,2026-12-15,6,60"


def test_returned_loans_are_left_out(store):
    borrow(store, "m1", "b1", TODAY)
    return_book(store, "m1", "b1", TODAY + timedelta(days=30))
    assert overdue_report(store, TODAY + timedelta(days=40)) == HEADER
