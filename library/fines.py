"""Late-return fines and fine payment (QT-131 Part 3)."""

from datetime import date

from .models import Loan
from .store import LibraryStore

FINE_PER_DAY = 10
FINE_CAP = 200


def days_late(loan: Loan, on: date) -> int:
    """Whole days after the due date, 0 when on time or early."""
    delta = on - date.fromisoformat(loan.due_on)
    return max(delta.days, 0)


def fine_for(late_days: int) -> int:
    """Fine in rupees: Rs 10 per day late, capped at Rs 200 per loan."""
    return min(FINE_PER_DAY * late_days, FINE_CAP)


def pay_fine(store: LibraryStore, member_id: str, amount: int) -> int:
    """Reduce the member's unpaid fine by ``amount``, never below zero.

    Returns the fine still unpaid after the payment.
    """
    if isinstance(amount, bool) or not isinstance(amount, int) or amount < 0:
        raise ValueError("payment must be a whole number of rupees >= 0")
    try:
        member = store.members[member_id]
    except KeyError:
        raise ValueError("unknown member %r" % member_id)
    member.unpaid_fine = max(member.unpaid_fine - amount, 0)
    return member.unpaid_fine
