"""JSON-backed store for books, members and loans."""

import json
import os
import tempfile
from typing import Dict, List

from .models import Book, Loan, Member


class LibraryStore:
    """Holds books, members and loans and saves them to a JSON file.

    A missing file starts an empty store and is not created until ``save``.
    An invalid JSON file raises ``ValueError`` and is never overwritten.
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
        self.books = {}
        self.members = {}
        self.loans = []
        for item in data.get("books", []):
            book = Book(**item)
            self.books[book.id] = book
        for item in data.get("members", []):
            member = Member(**item)
            self.members[member.id] = member
        for item in data.get("loans", []):
            self.loans.append(Loan(**item))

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
            os.replace(tmp_path, self.path)
        except BaseException:
            if os.path.exists(tmp_path):
                os.remove(tmp_path)
            raise

    def add_book(self, book: Book) -> None:
        if book.id in self.books:
            raise ValueError("book %r already exists" % book.id)
        self.books[book.id] = book

    def add_member(self, member: Member) -> None:
        if member.id in self.members:
            raise ValueError("member %r already exists" % member.id)
        self.members[member.id] = member
