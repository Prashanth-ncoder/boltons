"""Minimal JSON HTTP API on the standard library (no framework).

Routes
------
GET  /health                       -> {"status": "ok"}
GET  /books?q=&author=&genre=      -> list of books with "available"
GET  /books/<id>                   -> one book
POST /books                        -> add a book   (JSON body)
GET  /members/<id>                 -> one member with open loans
POST /members                      -> add a member (JSON body)
POST /loans                        -> borrow  {"member_id", "book_id"}
POST /returns                      -> return  {"member_id", "book_id"}
POST /members/<id>/payments        -> pay fine {"amount"}
GET  /reports/overdue              -> CSV text

Errors are JSON ``{"error": "..."}`` with 400 (rule broken / bad input),
404 (unknown id or route) or 500. There is no authentication yet: do not
expose this server outside a trusted network.
"""

import json
import re
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import parse_qs, urlsplit

from .service import LibraryService, NotFound

MAX_BODY = 64 * 1024

Handler = Callable[["LibraryService", Dict[str, str], Dict[str, List[str]], Any], Tuple[int, Any]]


def _book_json(service: LibraryService, book) -> Dict[str, Any]:
    data = asdict(book)
    data["available"] = service.availability(book.id)
    return data


def _get_books(service, params, query, body):
    books = service.search(
        query.get("q", [""])[0],
        author=query.get("author", [None])[0],
        genre=query.get("genre", [None])[0],
    )
    return 200, [_book_json(service, b) for b in books]


def _get_book(service, params, query, body):
    return 200, _book_json(service, service.get_book(params["id"]))


def _require(body: Any, *names: str) -> None:
    if not isinstance(body, dict):
        raise ValueError("request body must be a JSON object")
    missing = [n for n in names if n not in body]
    if missing:
        raise ValueError("missing field(s): %s" % ", ".join(missing))


def _post_book(service, params, query, body):
    _require(body, "id", "title", "author", "copies")
    book = service.add_book(
        body["id"], body["title"], body["author"], body["copies"],
        isbn=body.get("isbn", ""), year=body.get("year"), genres=body.get("genres"),
    )
    return 201, _book_json(service, book)


def _get_member(service, params, query, body):
    member = service.get_member(params["id"])
    data = asdict(member)
    data["open_loans"] = [asdict(loan) for loan in service.member_loans(member.id)]
    return 200, data


def _post_member(service, params, query, body):
    _require(body, "id", "name")
    member = service.add_member(body["id"], body["name"], email=body.get("email", ""), max_loans=body.get("max_loans"))
    return 201, asdict(member)


def _post_loan(service, params, query, body):
    _require(body, "member_id", "book_id")
    return 201, asdict(service.borrow(body["member_id"], body["book_id"]))


def _post_return(service, params, query, body):
    _require(body, "member_id", "book_id")
    return 200, asdict(service.return_book(body["member_id"], body["book_id"]))


def _post_payment(service, params, query, body):
    _require(body, "amount")
    return 200, {"member_id": params["id"], "unpaid_fine": service.pay_fine(params["id"], body["amount"])}


def _get_overdue(service, params, query, body):
    return 200, service.overdue_csv()


ROUTES: List[Tuple[str, "re.Pattern[str]", Handler]] = [
    ("GET", re.compile(r"^/health$"), lambda s, p, q, b: (200, {"status": "ok"})),
    ("GET", re.compile(r"^/books$"), _get_books),
    ("GET", re.compile(r"^/books/(?P<id>[^/]+)$"), _get_book),
    ("POST", re.compile(r"^/books$"), _post_book),
    ("GET", re.compile(r"^/members/(?P<id>[^/]+)$"), _get_member),
    ("POST", re.compile(r"^/members$"), _post_member),
    ("POST", re.compile(r"^/loans$"), _post_loan),
    ("POST", re.compile(r"^/returns$"), _post_return),
    ("POST", re.compile(r"^/members/(?P<id>[^/]+)/payments$"), _post_payment),
    ("GET", re.compile(r"^/reports/overdue$"), _get_overdue),
]


def dispatch(service: LibraryService, method: str, path: str, raw_body: bytes = b"") -> Tuple[int, Any]:
    """Route one request. Pure function of its inputs, so it is easy to test."""
    url = urlsplit(path)
    query = parse_qs(url.query)
    path_matched = False
    for route_method, pattern, handler in ROUTES:
        match = pattern.match(url.path)
        if not match:
            continue
        path_matched = True
        if route_method != method:
            continue
        try:
            body = json.loads(raw_body.decode("utf-8")) if raw_body else None
        except (ValueError, UnicodeDecodeError):
            return 400, {"error": "request body is not valid JSON"}
        try:
            return handler(service, match.groupdict(), query, body)
        except NotFound as exc:
            return 404, {"error": str(exc)}
        except ValueError as exc:
            return 400, {"error": str(exc)}
    if path_matched:
        return 405, {"error": "method not allowed"}
    return 404, {"error": "no route for %s %s" % (method, url.path)}


def make_handler(service: LibraryService) -> type:
    class LibraryHandler(BaseHTTPRequestHandler):
        server_version = "LibraryAPI/0.1"

        def _handle(self, method: str) -> None:
            length = int(self.headers.get("Content-Length") or 0)
            if length > MAX_BODY:
                status, payload = 413, {"error": "request body too large"}
            else:
                raw = self.rfile.read(length) if length else b""
                try:
                    status, payload = dispatch(service, method, self.path, raw)
                except Exception:  # noqa: BLE001 - never leak a traceback
                    status, payload = 500, {"error": "internal error"}
            if isinstance(payload, str):
                body = payload.encode("utf-8")
                ctype = "text/csv; charset=utf-8"
            else:
                body = json.dumps(payload).encode("utf-8")
                ctype = "application/json"
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802
            self._handle("GET")

        def do_POST(self) -> None:  # noqa: N802
            self._handle("POST")

        def log_message(self, fmt: str, *args: Any) -> None:  # keep test output quiet
            pass

    return LibraryHandler


def serve(service: LibraryService, host: str = "127.0.0.1", port: int = 8080) -> ThreadingHTTPServer:
    """Create (but do not start) the server. Call ``serve_forever()`` on it."""
    return ThreadingHTTPServer((host, port), make_handler(service))
