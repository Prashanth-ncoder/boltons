"""Catalog helpers: ISBN validation and a simple book search."""

import re
from typing import Iterable, List, Optional

from .models import Book

_ISBN_CLEAN = re.compile(r"[\s-]")


def normalize_isbn(raw: str) -> str:
    """Strip spaces and hyphens and upper-case a trailing ``x``."""
    return _ISBN_CLEAN.sub("", raw or "").upper()


def is_valid_isbn10(isbn: str) -> bool:
    isbn = normalize_isbn(isbn)
    if not re.fullmatch(r"\d{9}[\dX]", isbn):
        return False
    total = sum((10 - i) * (10 if c == "X" else int(c)) for i, c in enumerate(isbn))
    return total % 11 == 0


def is_valid_isbn13(isbn: str) -> bool:
    isbn = normalize_isbn(isbn)
    if not re.fullmatch(r"\d{13}", isbn):
        return False
    total = sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(isbn))
    return total % 10 == 0


def is_valid_isbn(isbn: str) -> bool:
    return is_valid_isbn10(isbn) or is_valid_isbn13(isbn)


def isbn10_to_isbn13(isbn10: str) -> str:
    isbn10 = normalize_isbn(isbn10)
    if not is_valid_isbn10(isbn10):
        raise ValueError("not a valid ISBN-10: %r" % isbn10)
    core = "978" + isbn10[:9]
    total = sum(int(c) * (1 if i % 2 == 0 else 3) for i, c in enumerate(core))
    return core + str((10 - total % 10) % 10)


def search_books(
    books: Iterable[Book],
    query: str = "",
    author: Optional[str] = None,
    genre: Optional[str] = None,
) -> List[Book]:
    """Case-insensitive substring search on title, author and ISBN.

    Results are sorted by title, then id. This is a linear scan: fine for a
    few thousand books, not for a large catalog.
    """
    q = (query or "").strip().lower()
    result = []
    for book in books:
        haystack = " ".join([book.title, book.author, normalize_isbn(book.isbn)]).lower()
        if q and q not in haystack:
            continue
        if author and author.lower() not in book.author.lower():
            continue
        if genre and genre.lower() not in [g.lower() for g in book.genres]:
            continue
        result.append(book)
    result.sort(key=lambda b: (b.title.lower(), b.id))
    return result
