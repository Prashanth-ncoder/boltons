import json
import threading
import urllib.request
from datetime import date

import pytest

from library.api import dispatch, serve
from library.clock import FixedClock
from library.service import LibraryService
from library.store import LibraryStore


@pytest.fixture
def svc(tmp_path):
    service = LibraryService(LibraryStore(str(tmp_path / "lib.json")), clock=FixedClock(date(2026, 12, 1)))
    service.add_book("b1", "Godan", "Premchand", 2)
    service.add_member("m1", "Asha")
    return service


def call(svc, method, path, body=None):
    raw = json.dumps(body).encode() if body is not None else b""
    return dispatch(svc, method, path, raw)


def test_health_and_books(svc):
    assert call(svc, "GET", "/health") == (200, {"status": "ok"})
    status, books = call(svc, "GET", "/books?q=god")
    assert status == 200 and books[0]["id"] == "b1" and books[0]["available"] == 2


def test_borrow_return_and_member(svc):
    status, loan = call(svc, "POST", "/loans", {"member_id": "m1", "book_id": "b1"})
    assert status == 201 and loan["due_on"] == "2026-12-15"
    status, member = call(svc, "GET", "/members/m1")
    assert status == 200 and len(member["open_loans"]) == 1
    status, loan = call(svc, "POST", "/returns", {"member_id": "m1", "book_id": "b1"})
    assert status == 200 and loan["returned_on"] == "2026-12-01"


def test_errors(svc):
    assert call(svc, "GET", "/books/zzz")[0] == 404
    assert call(svc, "GET", "/nope")[0] == 404
    assert call(svc, "DELETE", "/books")[0] == 405
    assert call(svc, "POST", "/loans", {"member_id": "m1"})[0] == 400
    assert dispatch(svc, "POST", "/loans", b"{bad")[0] == 400
    assert call(svc, "POST", "/members", {"id": "m1", "name": "Dup"})[0] == 400


def test_overdue_csv(svc):
    status, text = call(svc, "GET", "/reports/overdue")
    assert status == 200 and text.startswith("member,book")


def test_real_server_round_trip(svc):
    server = serve(svc, "127.0.0.1", 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        port = server.server_address[1]
        with urllib.request.urlopen("http://127.0.0.1:%d/books/b1" % port) as resp:
            assert resp.status == 200
            assert json.loads(resp.read())["title"] == "Godan"
    finally:
        server.shutdown()
        server.server_close()
