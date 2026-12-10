"""Late-return fines and fine payment (QT-131 Part 3)."""

from datetime import date
from typing import Optional

from .models import Loan
from .policy import DEFAULT_POLICY, Policy
from .store import LibraryStore

FINE_PER_DAY = DEFAULT_POLICY.fine_per_day
FINE_CAP = DEFAULT_POLICY.fine_cap


def days_late(loan: Loan, on: date) -> int:
    """Whole days after the due date, 0 when on time or early."""
    delta = on - date.fromisoformat(loan.due_on)
    return max(delta.days, 0)


def fine_for(late_days: int, policy: Optional[Policy] = None) -> int:
    """Fine in rupees: ``fine_per_day`` per day late, capped at ``fine_cap``
    per loan (Rs 5 and Rs 200 by default)."""
    policy = policy or DEFAULT_POLICY
    return min(policy.fine_per_day * late_days, policy.fine_cap)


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
