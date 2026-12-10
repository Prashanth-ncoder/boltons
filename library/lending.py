"""Lending rules: borrow a book and return it (QT-131 Part 2)."""

from datetime import date, timedelta
from typing import Optional

from .fines import days_late, fine_for
from .models import Loan
from .policy import DEFAULT_POLICY, Policy
from .store import LibraryStore

LOAN_DAYS = DEFAULT_POLICY.loan_days


def _member(store: LibraryStore, member_id: str):
    try:
        return store.members[member_id]
    except KeyError:
        raise ValueError("unknown member %r" % member_id)


def _book(store: LibraryStore, book_id: str):
    try:
        return store.books[book_id]
    except KeyError:
        raise ValueError("unknown book %r" % book_id)


def open_loans(store: LibraryStore, member_id: str):
    return [
        loan for loan in store.loans if loan.is_open and loan.member_id == member_id
    ]


def free_copies(store: LibraryStore, book_id: str) -> int:
    """Total copies minus open loans for the book (assumption A-1)."""
    on_loan = sum(1 for loan in store.loans if loan.is_open and loan.book_id == book_id)
    return _book(store, book_id).copies - on_loan


def borrow(
    store: LibraryStore,
    member_id: str,
    book_id: str,
    today: date,
    policy: Optional[Policy] = None,
) -> Loan:
    """Lend a book to a member, due ``policy.loan_days`` (14) days after ``today``.

    Refused with ``ValueError`` when the member or book is unknown, the member
    has an unpaid fine, the member already holds ``max_loans`` open loans, or
    no copy is free.
    """
    policy = policy or DEFAULT_POLICY
    member = _member(store, member_id)
    _book(store, book_id)
    if policy.block_on_unpaid_fine and member.unpaid_fine > 0:
        raise ValueError("member %r has an unpaid fine" % member_id)
    if len(open_loans(store, member_id)) >= member.max_loans:
        raise ValueError(
            "member %r reached the loan limit of %d" % (member_id, member.max_loans)
        )
    if free_copies(store, book_id) <= 0:
        raise ValueError("no free copy of book %r" % book_id)
    loan = Loan(
        member_id=member_id,
        book_id=book_id,
        borrowed_on=today.isoformat(),
        due_on=(today + timedelta(days=policy.loan_days)).isoformat(),
    )
    store.loans.append(loan)
    return loan


def return_book(
    store: LibraryStore,
    member_id: str,
    book_id: str,
    today: date,
    policy: Optional[Policy] = None,
) -> Loan:
    """Close the member's open loan for the book, give the copy back and
    record the late fine (Rs 5 per day, capped at Rs 200) on the member.

    Raises ``ValueError`` when the member does not hold the book.
    """
    member = _member(store, member_id)
    _book(store, book_id)
    for loan in store.loans:
        if loan.is_open and loan.member_id == member_id and loan.book_id == book_id:
            loan.returned_on = today.isoformat()
            loan.fine = fine_for(days_late(loan, today), policy)
            member.unpaid_fine += loan.fine
            return loan
    raise ValueError("member %r does not hold book %r" % (member_id, book_id))
