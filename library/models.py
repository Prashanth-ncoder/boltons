"""Data classes for the library book-lending system."""

from dataclasses import dataclass, field
from typing import List, Optional

DEFAULT_MAX_LOANS = 3


@dataclass
class Book:
    """A title in the library. ``copies`` is the total number of copies owned."""

    id: str
    title: str
    author: str
    copies: int
    isbn: str = ""
    year: Optional[int] = None
    genres: List[str] = field(default_factory=list)


@dataclass
class Member:
    """A library member. ``max_loans`` caps the number of open loans."""

    id: str
    name: str
    max_loans: int = DEFAULT_MAX_LOANS
    unpaid_fine: int = 0
    email: str = ""
    joined_on: str = ""
    tier: str = ""


@dataclass
class Loan:
    """A book lent to a member. ``returned_on`` is None while the loan is open."""

    member_id: str
    book_id: str
    borrowed_on: str
    due_on: str
    returned_on: Optional[str] = None
    fine: int = 0

    @property
    def is_open(self) -> bool:
        return self.returned_on is None
