"""JSON-backed store for books, members and loans."""

import json
import os
import tempfile
from typing import Any, Dict, List, Mapping

from .models import Book, Loan, Member


def _record(item: Any, cls: type, section: str) -> Any:
    """Build a model from one JSON object, raising ``ValueError`` on a bad shape."""
    if not isinstance(item, Mapping):
        raise ValueError("%s entry must be an object" % section)
    try:
        return cls(**item)
    except TypeError as exc:
        raise ValueError("bad %s entry %r: %s" % (section, item, exc))


def _check_counts(item: Any, fields: Dict[str, int]) -> None:
    """Reject non-integer or negative counts, such as copies or fines."""
    for name, minimum in fields.items():
        value = getattr(item, name)
        if isinstance(value, bool) or not isinstance(value, int) or value < minimum:
            raise ValueError("%s must be an integer >= %d, got %r" % (name, minimum, value))


class LibraryStore:
    """Holds books, members and loans and saves them to a JSON file.

    A missing file starts an empty store and is not created until ``save``.
    An invalid or malformed JSON file raises ``ValueError`` and is never overwritten.
    """

    def __init__(self, path: str = "library.json") -> None:
        self.path = path
        self.books: Dict[str, Book] = {}
        self.members: Dict[str, Member] = {}
        self.loans: List[Loan] = []
        self.load()

    def load(self) -> None:
        if not os.path.exists(self.path):
            return
        with open(self.path, "r", encoding="utf-8") as fh:
            try:
                data = json.load(fh)
            except json.JSONDecodeError as exc:
                raise ValueError("invalid library file %s: %s" % (self.path, exc))
        if not isinstance(data, Mapping):
            raise ValueError("library file %s must hold a JSON object" % self.path)

        books: Dict[str, Book] = {}
        members: Dict[str, Member] = {}
        loans: List[Loan] = []
        for item in data.get("books", []):
            book = _record(item, Book, "book")
            _check_counts(book, {"copies": 0})
            books[book.id] = book
        for item in data.get("members", []):
            member = _record(item, Member, "member")
            _check_counts(member, {"max_loans": 0, "unpaid_fine": 0})
            members[member.id] = member
        for item in data.get("loans", []):
            loan = _record(item, Loan, "loan")
            _check_counts(loan, {"fine": 0})
            loans.append(loan)

        self.books = books
        self.members = members
        self.loans = loans

    def save(self) -> None:
        data = {
            "books": [vars(b) for b in self.books.values()],
            "members": [vars(m) for m in self.members.values()],
            "loans": [vars(loan) for loan in self.loans],
        }
        directory = os.path.dirname(os.path.abspath(self.path))
        fd, tmp_path = tempfile.mkstemp(dir=directory, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=2, ensure_ascii=False)
                fh.flush()
                os.fsync(fh.fileno())
            _apply_default_mode(tmp_path)
            os.replace(tmp_path, self.path)
        except BaseException:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
            raise

    def add_book(self, book: Book) -> None:
        if book.id in self.books:
            raise ValueError("book %r already exists" % book.id)
        _check_counts(book, {"copies": 0})
        self.books[book.id] = book

    def add_member(self, member: Member) -> None:
        if member.id in self.members:
            raise ValueError("member %r already exists" % member.id)
        _check_counts(member, {"max_loans": 0, "unpaid_fine": 0})
        self.members[member.id] = member


def _apply_default_mode(path: str) -> None:
    """``mkstemp`` creates 0600 files; give the saved file the normal umask mode."""
    umask = os.umask(0)
    os.umask(umask)
    os.chmod(path, 0o666 & ~umask)
