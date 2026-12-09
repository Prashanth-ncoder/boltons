"""Overdue report as CSV text (QT-131 Part 3)."""

import csv
import io
from datetime import date

from .fines import days_late, fine_for
from .store import LibraryStore

HEADER = ["member", "book", "due_date", "days_late", "fine"]


def overdue_report(store: LibraryStore, today: date) -> str:
    """CSV of open loans past their due date, most days late first.

    Ties on ``days_late`` are ordered by due date, then member id (assumption A-9).
    An empty result is the header line only.
    """
    rows = []
    for loan in store.loans:
        if not loan.is_open:
            continue
        late = days_late(loan, today)
        if late <= 0:
            continue
        rows.append((late, loan))
    rows.sort(key=lambda item: (-item[0], item[1].due_on, item[1].member_id))

    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(HEADER)
    for late, loan in rows:
        writer.writerow(
            [
                _safe_cell(loan.member_id),
                _safe_cell(loan.book_id),
                loan.due_on,
                late,
                fine_for(late),
            ]
        )
    return buf.getvalue()


_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _safe_cell(value: str) -> str:
    """Neutralise spreadsheet formulas: a text cell starting with = + - @ is prefixed with '."""
    if value.startswith(_FORMULA_PREFIXES):
        return "'" + value
    return value
