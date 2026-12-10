from datetime import date

import pytest

from library.clock import FixedClock
from library.policy import Policy
from library.service import LibraryService, NotFound
from library.store import LibraryStore


@pytest.fixture
def svc(tmp_path):
    clock = FixedClock(date(2026, 12, 1))
    service = LibraryService(LibraryStore(str(tmp_path / "lib.json")), clock=clock)
    service.add_book("b1", "Godan", "Premchand", 1, isbn="0-306-40615-2")
    service.add_member("m1", "Asha", email="asha@example.com")
    return service


def test_borrow_return_cycle_saves_and_publishes(svc, tmp_path):
    loan = svc.borrow("m1", "b1")
    assert loan.due_on == "2026-12-15"
    assert svc.availability("b1") == 0
    svc.clock.advance(20)
    returned = svc.return_book("m1", "b1")
    assert returned.fine == 30
    assert svc.get_member("m1").unpaid_fine == 30
    assert svc.pay_fine("m1", 30) == 0
    names = [e.name for e in svc.bus.history]
    assert names == ["book.added", "member.added", "loan.borrowed", "loan.returned", "fine.paid"]
    reloaded = LibraryStore(str(tmp_path / "lib.json"))
    assert reloaded.members["m1"].unpaid_fine == 0
    assert reloaded.loans[0].returned_on == "2026-12-21"


def test_policy_changes_loan_days_and_fines(tmp_path):
    clock = FixedClock(date(2026, 12, 1))
    svc = LibraryService(LibraryStore(str(tmp_path / "x.json")), policy=Policy(loan_days=7, fine_per_day=10, fine_cap=50), clock=clock)
    svc.add_book("b1", "Godan", "Premchand", 1)
    svc.add_member("m1", "Asha")
    assert svc.borrow("m1", "b1").due_on == "2026-12-08"
    clock.advance(30)
    assert svc.return_book("m1", "b1").fine == 50


def test_unknown_ids_raise_not_found(svc):
    with pytest.raises(NotFound):
        svc.borrow("nobody", "b1")
    with pytest.raises(NotFound):
        svc.get_book("nope")


def test_invalid_isbn_and_blank_fields(svc):
    with pytest.raises(ValueError):
        svc.add_book("b2", "X", "Y", 1, isbn="12345")
    with pytest.raises(ValueError):
        svc.add_member("m2", "   ")


def test_member_gets_policy_default_max_loans(tmp_path):
    svc = LibraryService(LibraryStore(str(tmp_path / "x.json")), policy=Policy(default_max_loans=5), clock=FixedClock(date(2026, 1, 1)))
    assert svc.add_member("m9", "Ravi").max_loans == 5
    assert svc.get_member("m9").joined_on == "2026-01-01"
