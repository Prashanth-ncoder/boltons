# library — book-lending system

A small but complete lending system that lives beside `boltons` in this repo.
It is the target codebase for the QT Jira stories.

## Run it

```bash
python -m library --store demo.json add-book b1 "Godan" "Premchand" --copies 2 --isbn 0306406152
python -m library --store demo.json add-member m1 "Asha" --email asha@example.com
python -m library --store demo.json borrow m1 b1
python -m library --store demo.json --today 2027-01-10 overdue
python -m library --store demo.json serve --port 8080     # JSON HTTP API
python -m pytest tests/library -q
```

## Layout

| Module | Role |
|---|---|
| `models.py` | `Book`, `Member`, `Loan` dataclasses (dates are ISO `YYYY-MM-DD` strings, money is whole rupees) |
| `store.py` | `LibraryStore`: loads/saves everything as one JSON file (atomic write, validated load) |
| `policy.py` | `Policy`: loan days, fine rate, fine cap, default loan limit; loaded from JSON |
| `clock.py` | `SystemClock` / `FixedClock`; rules never call `date.today()` directly |
| `lending.py` | borrow / return rules |
| `fines.py` | late-fine maths and `pay_fine` |
| `report.py` | overdue CSV report (formula-safe cells) |
| `catalog.py` | ISBN-10/13 validation and a linear title/author/ISBN search |
| `events.py` | in-process `EventBus`; the service publishes `book.added`, `member.added`, `loan.borrowed`, `loan.returned`, `fine.paid` |
| `service.py` | `LibraryService`: the single entry point for CLI and API; saves and publishes after every change |
| `api.py` | stdlib JSON HTTP API (`dispatch()` is a pure function, easy to test) |
| `cli.py` | `python -m library ...` |

## Conventions

* Rule violations raise `ValueError`; unknown ids raise `service.NotFound` (a `ValueError`).
  The API maps them to 400 / 404, the CLI to exit code 2.
* All "today" values come from a `Clock`, so tests use `FixedClock`.
* Code must run on Python 3.7+ with the standard library only (the CI matrix goes 3.7 → 3.14 and PyPy).
* Every change ships with pytest tests under `tests/library/`.

## Known limits (tracked as QT stories)

* One JSON file, no locking: two processes can overwrite each other.
* Copies are a count, not individual barcoded items.
* No reservations, renewals, member tiers, notifications, audit log or authentication on the API.
* Search is a linear scan; reports only cover overdue loans.
