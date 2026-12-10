import pytest

from library.catalog import (is_valid_isbn, is_valid_isbn10, is_valid_isbn13,
                             isbn10_to_isbn13, normalize_isbn, search_books)
from library.models import Book


def test_isbn_checks():
    assert is_valid_isbn10("0-306-40615-2")
    assert is_valid_isbn10("080442957X")
    assert not is_valid_isbn10("0306406153")
    assert is_valid_isbn13("978-0-306-40615-7")
    assert not is_valid_isbn13("9780306406158")
    assert is_valid_isbn("9780306406157")
    assert not is_valid_isbn("")
    assert normalize_isbn(" 0-8044-2957-x ") == "080442957X"


def test_isbn10_to_13():
    assert isbn10_to_isbn13("0306406152") == "9780306406157"
    with pytest.raises(ValueError):
        isbn10_to_isbn13("123")


BOOKS = [
    Book("b2", "Wings of Fire", "A. P. J. Abdul Kalam", 2, isbn="9788173711466", genres=["Biography"]),
    Book("b1", "Godan", "Premchand", 1, genres=["Fiction"]),
    Book("b3", "The Guide", "R. K. Narayan", 3, genres=["fiction"]),
]


def test_search_by_text_author_genre():
    assert [b.id for b in search_books(BOOKS, "the")] == ["b3"]
    assert [b.id for b in search_books(BOOKS, "", author="premchand")] == ["b1"]
    assert [b.id for b in search_books(BOOKS, genre="FICTION")] == ["b1", "b3"]
    assert [b.id for b in search_books(BOOKS, "9788173711466")] == ["b2"]
    assert [b.id for b in search_books(BOOKS)] == ["b1", "b3", "b2"]
