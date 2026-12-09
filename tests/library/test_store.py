"""Tests for the data store (QT-131 Part 1: AC-1, AC-2, AC-3)."""

import pytest

from library import Book, LibraryStore, Member


def test_book_fields():
    book = Book("b1", "Dune", "Herbert", 2)
    assert (book.id, book.title, book.author, book.copies) == (
        "b1",
        "Dune",
        "Herbert",
        2,
    )


def test_member_default_max_loans():
    member = Member("m1", "Ana")
    assert member.max_loans == 3
    assert Member("m2", "Ben", max_loans=5).max_loans == 5


def test_save_then_load_round_trip(tmp_path):
    path = str(tmp_path / "library.json")
    store = LibraryStore(path)
    store.add_book(Book("b1", "Dune", "Herbert", 2))
    store.add_member(Member("m1", "Ana"))
    store.save()

    loaded = LibraryStore(path)
    assert loaded.books == store.books
    assert loaded.members == store.members
    assert loaded.loans == store.loans


def test_round_trip_keeps_loans(tmp_path):
    from library import Loan

    path = str(tmp_path / "library.json")
    store = LibraryStore(path)
    store.loans.append(Loan("m1", "b1", "2026-12-01", "2026-12-15"))
    store.save()

    assert LibraryStore(path).loans == store.loans


def test_missing_file_starts_empty_and_is_not_created(tmp_path):
    path = tmp_path / "library.json"
    store = LibraryStore(str(path))
    assert store.books == {}
    assert store.members == {}
    assert store.loans == []
    assert not path.exists()


def test_invalid_json_raises_and_keeps_file(tmp_path):
    path = tmp_path / "library.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(ValueError):
        LibraryStore(str(path))
    assert path.read_text(encoding="utf-8") == "{not json"


@pytest.mark.parametrize(
    "content",
    [
        '["not", "an", "object"]',
        '{"books": [{"id": "b1"}]}',
        '{"books": [{"id": "b1", "title": "T", "author": "A", "copies": 1, "extra": 2}]}',
        '{"books": [{"id": "b1", "title": "T", "author": "A", "copies": -1}]}',
        '{"books": [{"id": "b1", "title": "T", "author": "A", "copies": "2"}]}',
        '{"members": [{"id": "m1", "name": "A", "unpaid_fine": -5}]}',
        '{"members": ["m1"]}',
    ],
    ids=["top-level-list", "missing-fields", "unknown-field", "negative-copies",
         "string-copies", "negative-fine", "entry-not-object"],
)
def test_malformed_file_raises_value_error_and_keeps_file(tmp_path, content):
    path = tmp_path / "library.json"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError):
        LibraryStore(str(path))
    assert path.read_text(encoding="utf-8") == content


def test_add_book_rejects_negative_copies(tmp_path):
    store = LibraryStore(str(tmp_path / "library.json"))
    with pytest.raises(ValueError):
        store.add_book(Book("b1", "Dune", "Herbert", -1))
    assert store.books == {}


def test_failed_save_keeps_old_file_and_leaves_no_temp(tmp_path, monkeypatch):
    import json

    path = tmp_path / "library.json"
    store = LibraryStore(str(path))
    store.add_book(Book("b1", "Dune", "Herbert", 2))
    store.save()
    original = path.read_text(encoding="utf-8")

    def boom(*args, **kwargs):
        raise RuntimeError("disk full")

    monkeypatch.setattr(json, "dump", boom)
    store.add_book(Book("b2", "Emma", "Austen", 1))
    with pytest.raises(RuntimeError):
        store.save()
    assert path.read_text(encoding="utf-8") == original
    assert sorted(p.name for p in tmp_path.iterdir()) == ["library.json"]


def test_saved_file_is_not_owner_only(tmp_path):
    import stat

    path = tmp_path / "library.json"
    LibraryStore(str(path)).save()
    mode = stat.S_IMODE(path.stat().st_mode)
    assert mode & 0o044, "saved file should be readable by group and others"


def test_duplicate_book_id_raises(tmp_path):
    store = LibraryStore(str(tmp_path / "library.json"))
    store.add_book(Book("b1", "Dune", "Herbert", 2))
    with pytest.raises(ValueError):
        store.add_book(Book("b1", "Other", "Someone", 1))
    assert list(store.books) == ["b1"]
    assert store.books["b1"].title == "Dune"


def test_duplicate_member_id_raises(tmp_path):
    store = LibraryStore(str(tmp_path / "library.json"))
    store.add_member(Member("m1", "Ana"))
    with pytest.raises(ValueError):
        store.add_member(Member("m1", "Ben"))
    assert list(store.members) == ["m1"]
    assert store.members["m1"].name == "Ana"
