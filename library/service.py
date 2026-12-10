"""LibraryService: the one entry point the CLI and the HTTP API use.

It wires the store, the lending policy, the clock and the event bus
together, saves the store after every successful change, and publishes a
domain event for each change. Business rules stay in ``lending`` and
``fines``; this layer only orchestrates.
"""

from typing import Any, Dict, List, Optional

from . import events as ev
from .catalog import is_valid_isbn, normalize_isbn, search_books
from .clock import Clock, SystemClock
from .events import Event, EventBus
from .fines import pay_fine
from .lending import borrow, free_copies, open_loans, return_book
from .models import Book, Loan, Member
from .policy import DEFAULT_POLICY, Policy
from .report import overdue_report
from .store import LibraryStore


class NotFound(ValueError):
    """Raised when a book or member id does not exist."""


class LibraryService:
    def __init__(
        self,
        store: LibraryStore,
        policy: Optional[Policy] = None,
        clock: Optional[Clock] = None,
        bus: Optional[EventBus] = None,
        autosave: bool = True,
    ) -> None:
        self.store = store
        self.policy = policy or DEFAULT_POLICY
        self.clock = clock or SystemClock()
        self.bus = bus or EventBus()
        self.autosave = autosave

    # -- helpers -----------------------------------------------------------
    def _today_iso(self) -> str:
        return self.clock.today().isoformat()

    def _commit(self, name: str, data: Dict[str, Any]) -> None:
        if self.autosave:
            self.store.save()
        self.bus.publish(Event(name=name, occurred_on=self._today_iso(), data=data))

    # -- catalog -----------------------------------------------------------
    def add_book(
        self,
        book_id: str,
        title: str,
        author: str,
        copies: int,
        isbn: str = "",
        year: Optional[int] = None,
        genres: Optional[List[str]] = None,
    ) -> Book:
        if not book_id or not title.strip() or not author.strip():
            raise ValueError("book id, title and author are required")
        if isbn:
            isbn = normalize_isbn(isbn)
            if not is_valid_isbn(isbn):
                raise ValueError("invalid ISBN %r" % isbn)
        book = Book(
            id=book_id,
            title=title.strip(),
            author=author.strip(),
            copies=copies,
            isbn=isbn,
            year=year,
            genres=list(genres or []),
        )
        self.store.add_book(book)
        self._commit(ev.BOOK_ADDED, {"book_id": book.id})
        return book

    def get_book(self, book_id: str) -> Book:
        try:
            return self.store.books[book_id]
        except KeyError:
            raise NotFound("unknown book %r" % book_id)

    def search(self, query: str = "", author: Optional[str] = None, genre: Optional[str] = None) -> List[Book]:
        return search_books(self.store.books.values(), query, author=author, genre=genre)

    def availability(self, book_id: str) -> int:
        self.get_book(book_id)
        return free_copies(self.store, book_id)

    # -- members -----------------------------------------------------------
    def add_member(self, member_id: str, name: str, email: str = "", max_loans: Optional[int] = None) -> Member:
        if not member_id or not name.strip():
            raise ValueError("member id and name are required")
        member = Member(
            id=member_id,
            name=name.strip(),
            max_loans=self.policy.default_max_loans if max_loans is None else max_loans,
            email=email.strip(),
            joined_on=self._today_iso(),
        )
        self.store.add_member(member)
        self._commit(ev.MEMBER_ADDED, {"member_id": member.id})
        return member

    def get_member(self, member_id: str) -> Member:
        try:
            return self.store.members[member_id]
        except KeyError:
            raise NotFound("unknown member %r" % member_id)

    def member_loans(self, member_id: str) -> List[Loan]:
        self.get_member(member_id)
        return open_loans(self.store, member_id)

    # -- circulation ---------------------------------------------------------
    def borrow(self, member_id: str, book_id: str) -> Loan:
        self.get_member(member_id)
        self.get_book(book_id)
        loan = borrow(self.store, member_id, book_id, self.clock.today(), self.policy)
        self._commit(ev.LOAN_BORROWED, {"member_id": member_id, "book_id": book_id, "due_on": loan.due_on})
        return loan

    def return_book(self, member_id: str, book_id: str) -> Loan:
        self.get_member(member_id)
        self.get_book(book_id)
        loan = return_book(self.store, member_id, book_id, self.clock.today(), self.policy)
        self._commit(ev.LOAN_RETURNED, {"member_id": member_id, "book_id": book_id, "fine": loan.fine})
        return loan

    def pay_fine(self, member_id: str, amount: int) -> int:
        self.get_member(member_id)
        remaining = pay_fine(self.store, member_id, amount)
        self._commit(ev.FINE_PAID, {"member_id": member_id, "amount": amount, "remaining": remaining})
        return remaining

    # -- reports -------------------------------------------------------------
    def overdue_csv(self) -> str:
        return overdue_report(self.store, self.clock.today())
