"""Command line interface: ``python -m library <command> ...``.

Global options: ``--store`` (JSON data file, default library.json),
``--policy`` (policy JSON file) and ``--today`` (YYYY-MM-DD, for testing
and back-dated entry). Exit code 0 on success, 2 on a refused action or
bad input.
"""

import argparse
import json
import sys
from dataclasses import asdict
from datetime import date
from typing import List, Optional

from . import events as ev
from .clock import FixedClock, SystemClock
from .events import Event
from .import_csv import import_books as csv_import_books
from .import_csv import import_members as csv_import_members
from .import_csv import write_error_csv
from .policy import load_policy
from .service import LibraryService
from .store import LibraryStore


def _parse_date(text: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError("dates must be YYYY-MM-DD, got %r" % text)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="library", description="Library book-lending system")
    p.add_argument("--store", default="library.json", help="data file (default: library.json)")
    p.add_argument("--policy", default=None, help="policy JSON file")
    p.add_argument("--today", type=_parse_date, default=None, help="override today's date")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("add-book", help="add a title to the catalog")
    s.add_argument("id")
    s.add_argument("title")
    s.add_argument("author")
    s.add_argument("--copies", type=int, default=1)
    s.add_argument("--isbn", default="")
    s.add_argument("--year", type=int, default=None)
    s.add_argument("--genre", action="append", default=[])

    s = sub.add_parser("add-member", help="register a member")
    s.add_argument("id")
    s.add_argument("name")
    s.add_argument("--email", default="")
    s.add_argument("--max-loans", type=int, default=None)

    s = sub.add_parser("search", help="search the catalog")
    s.add_argument("query", nargs="?", default="")
    s.add_argument("--author", default=None)
    s.add_argument("--genre", default=None)

    s = sub.add_parser("borrow", help="lend a book to a member")
    s.add_argument("member_id")
    s.add_argument("book_id")

    s = sub.add_parser("return", help="take a book back")
    s.add_argument("member_id")
    s.add_argument("book_id")

    s = sub.add_parser("pay", help="pay part or all of a member's fine")
    s.add_argument("member_id")
    s.add_argument("amount", type=int)

    s = sub.add_parser("member", help="show a member and their open loans")
    s.add_argument("member_id")

    sub.add_parser("overdue", help="print the overdue report as CSV")

    s = sub.add_parser("import-books", help="bulk import books from CSV")
    s.add_argument("file", help="CSV file (columns: id,title,author,copies,isbn,year,genres)")
    s.add_argument("--dry-run", action="store_true", help="validate only, do not modify store")
    s.add_argument("--skip-invalid", action="store_true", help="import valid rows only")
    s.add_argument("--update-existing", action="store_true", help="update existing books instead of failing")

    s = sub.add_parser("import-members", help="bulk import members from CSV")
    s.add_argument("file", help="CSV file (columns: id,name,email,max_loans,tier)")
    s.add_argument("--dry-run", action="store_true", help="validate only, do not modify store")
    s.add_argument("--skip-invalid", action="store_true", help="import valid rows only")
    s.add_argument("--update-existing", action="store_true", help="update existing members instead of failing")

    s = sub.add_parser("serve", help="run the HTTP API")
    s.add_argument("--host", default="127.0.0.1")
    s.add_argument("--port", type=int, default=8080)
    return p


def main(argv: Optional[List[str]] = None, out=None) -> int:
    out = out or sys.stdout
    args = build_parser().parse_args(argv)
    try:
        service = LibraryService(
            LibraryStore(args.store),
            policy=load_policy(args.policy),
            clock=FixedClock(args.today) if args.today else SystemClock(),
        )
        return _run(service, args, out)
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2


def _run(service: LibraryService, args: argparse.Namespace, out) -> int:
    cmd = args.command
    if cmd == "add-book":
        book = service.add_book(args.id, args.title, args.author, args.copies,
                                isbn=args.isbn, year=args.year, genres=args.genre)
        print("added book %s" % book.id, file=out)
    elif cmd == "add-member":
        member = service.add_member(args.id, args.name, email=args.email, max_loans=args.max_loans)
        print("added member %s" % member.id, file=out)
    elif cmd == "search":
        for book in service.search(args.query, author=args.author, genre=args.genre):
            print("%s\t%s\t%s\t%d free" % (book.id, book.title, book.author, service.availability(book.id)), file=out)
    elif cmd == "borrow":
        loan = service.borrow(args.member_id, args.book_id)
        print("lent %s to %s, due %s" % (loan.book_id, loan.member_id, loan.due_on), file=out)
    elif cmd == "return":
        loan = service.return_book(args.member_id, args.book_id)
        print("returned %s, fine Rs %d" % (loan.book_id, loan.fine), file=out)
    elif cmd == "pay":
        print("unpaid fine now Rs %d" % service.pay_fine(args.member_id, args.amount), file=out)
    elif cmd == "member":
        member = service.get_member(args.member_id)
        data = asdict(member)
        data["open_loans"] = [asdict(loan) for loan in service.member_loans(member.id)]
        print(json.dumps(data, indent=2), file=out)
    elif cmd == "overdue":
        out.write(service.overdue_csv())
    elif cmd == "import-books":
        mode = "dry-run" if args.dry_run else ("skip-invalid" if args.skip_invalid else "default")
        result = csv_import_books(
            args.file,
            service.store,
            clock=service.clock,
            mode=mode,
            update_existing=args.update_existing,
        )
        
        # Write error CSV if there are errors
        if result.errors:
            write_error_csv(args.file, result.errors)
        
        # Print summary
        print(f"rows={result.total_rows} ok={result.valid_rows} errors={result.invalid_rows}", file=out)
        
        # Import or not based on mode
        if args.dry_run:
            # Dry-run: do nothing
            pass
        elif args.skip_invalid or not result.errors:
            # Skip invalid or no errors: add books and save once
            if result.books:
                for book in result.books:
                    service.store.add_book(book)
                service.store.save()
                # Publish events
                for book in result.books:
                    service.bus.publish(
                        Event(name=ev.BOOK_ADDED, occurred_on=service._today_iso(), data={"book_id": book.id})
                    )
        else:
            # Default mode with errors: do not import
            pass
    elif cmd == "import-members":
        mode = "dry-run" if args.dry_run else ("skip-invalid" if args.skip_invalid else "default")
        result = csv_import_members(
            args.file,
            service.store,
            clock=service.clock,
            mode=mode,
            update_existing=args.update_existing,
        )
        
        # Write error CSV if there are errors
        if result.errors:
            write_error_csv(args.file, result.errors)
        
        # Print summary
        print(f"rows={result.total_rows} ok={result.valid_rows} errors={result.invalid_rows}", file=out)
        
        # Import or not based on mode
        if args.dry_run:
            # Dry-run: do nothing
            pass
        elif args.skip_invalid or not result.errors:
            # Skip invalid or no errors: add members and save once
            if result.members:
                for member in result.members:
                    service.store.add_member(member)
                service.store.save()
                # Publish events
                for member in result.members:
                    service.bus.publish(
                        Event(name=ev.MEMBER_ADDED, occurred_on=service._today_iso(), data={"member_id": member.id})
                    )
        else:
            # Default mode with errors: do not import
            pass
    elif cmd == "serve":
        from .api import serve

        server = serve(service, args.host, args.port)
        print("serving on http://%s:%d" % (args.host, args.port), file=out)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.server_close()
    return 0
