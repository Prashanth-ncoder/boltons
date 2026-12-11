"""CSV import for books and members with row-level validation and error reporting."""

import csv
import os
from dataclasses import dataclass
from datetime import date
from typing import Any, Dict, List, Optional, Tuple

from .catalog import is_valid_isbn, normalize_isbn
from .clock import Clock, SystemClock
from .lending import open_loans
from .models import Book, Member
from .store import LibraryStore


@dataclass
class ImportError:
    """A validation error for a row."""

    row_number: int
    column: str
    value: Any
    message: str


@dataclass
class ImportResult:
    """Result of an import attempt."""

    total_rows: int
    valid_rows: int
    invalid_rows: int
    errors: List[ImportError]
    books: Optional[List[Book]] = None
    members: Optional[List[Member]] = None


def _decode_file(file_path: str) -> Tuple[str, str]:
    """Read file with encoding detection: UTF-8 (with BOM) or cp1252.
    
    Returns (content, encoding).
    Raises ValueError with line number if neither encoding works.
    """
    # Try UTF-8 with BOM first
    try:
        with open(file_path, "r", encoding="utf-8-sig") as f:
            return f.read(), "utf-8-sig"
    except UnicodeDecodeError:
        pass
    
    # Try cp1252
    try:
        with open(file_path, "r", encoding="cp1252") as f:
            return f.read(), "cp1252"
    except UnicodeDecodeError:
        pass
    
    # Fallback: try to detect line number from UTF-8 error
    line_num = 1
    try:
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                try:
                    chunk.decode("utf-8")
                except UnicodeDecodeError as e:
                    # Count newlines up to error position to estimate line number
                    up_to_error = chunk[:e.start]
                    line_num += up_to_error.count(b"\n")
                    raise ValueError(
                        f"Line {line_num}: unsupported encoding. "
                        "Supported: UTF-8 (with or without BOM), cp1252."
                    )
    except ValueError as e:
        raise e
    
    raise ValueError("unsupported encoding. Supported: UTF-8, cp1252.")


def _strip_formula_prefix(value: str) -> str:
    """Strip leading '=' from cells to prevent formula injection."""
    if isinstance(value, str) and value.startswith("="):
        return value[1:]
    return value


def _parse_header(
    header_row: List[str], required_cols: List[str]
) -> Tuple[Dict[str, int], List[str]]:
    """Parse header row and return (column_index_map, warnings).

    Matches columns case-insensitively.
    Raises ValueError if any required column is missing.
    Returns warnings for unknown columns.
    """
    header_lower = [col.strip().lower() for col in header_row]
    required_lower = [col.lower() for col in required_cols]

    # Check for missing required columns
    missing = [col for col in required_lower if col not in header_lower]
    if missing:
        raise ValueError(
            f"Missing required column(s): {', '.join(missing)}. "
            f"Required: {', '.join(required_cols)}."
        )

    # Map column names to indices
    col_map = {col: header_lower.index(col.lower()) for col in required_cols}

    # Warn about unknown columns
    known_lower = set(required_lower)
    unknown = [
        col
        for col, col_lower in zip(header_row, header_lower)
        if col_lower not in known_lower
    ]
    warnings = [f"Warning: unknown column {col!r}, will be ignored" for col in unknown]

    return col_map, warnings


def import_books(
    file_path: str,
    store: LibraryStore,
    clock: Optional[Clock] = None,
    mode: str = "default",
    update_existing: bool = False,
) -> ImportResult:
    """Import books from CSV.

    Args:
        file_path: Path to CSV file
        store: LibraryStore instance
        clock: Clock for date validation; defaults to SystemClock
        mode: One of 'default' (all-or-nothing), 'dry-run', 'skip-invalid'
        update_existing: If True, update existing books instead of failing on duplicate

    Returns:
        ImportResult with validation errors and imported books.

    Raises:
        ValueError: If file cannot be read or headers are missing.
    """
    clock = clock or SystemClock()
    today = clock.today()

    # Read file with encoding detection
    try:
        content, encoding = _decode_file(file_path)
    except ValueError as e:
        raise ValueError(str(e))

    # Parse CSV
    lines = content.splitlines()
    if not lines:
        raise ValueError("Empty CSV file")

    reader = csv.reader(lines)
    header_row = next(reader)

    required_cols = ["id", "title", "author", "copies", "isbn", "year", "genres"]
    try:
        col_map, warnings = _parse_header(header_row, required_cols)
    except ValueError as e:
        raise ValueError(str(e))

    # Import warnings (not critical, just informational)
    for warning in warnings:
        print(warning)

    # Validate rows
    errors: List[ImportError] = []
    books: List[Book] = []
    seen_ids = set()
    row_number = 2  # 1-indexed, header is row 1

    for row in reader:
        if not row or all(not cell.strip() for cell in row):
            # Skip empty rows
            row_number += 1
            continue

        # Extract fields
        try:
            book_id = row[col_map["id"]].strip()
            title = row[col_map["title"]].strip()
            author = row[col_map["author"]].strip()
            copies_str = row[col_map["copies"]].strip()
            isbn_str = row[col_map["isbn"]].strip()
            year_str = row[col_map["year"]].strip()
            genres_str = row[col_map["genres"]].strip()
        except IndexError:
            errors.append(
                ImportError(row_number, "row", row, "row has fewer columns than header")
            )
            row_number += 1
            continue

        row_errors = []

        # Validate id
        if not book_id:
            row_errors.append(("id", book_id, "book id is required"))
        elif book_id in seen_ids:
            row_errors.append(
                (
                    "id",
                    book_id,
                    f"duplicate id within file (first occurrence on row {len([e for e in errors if e.column == 'id' and e.message.startswith('duplicate')])} + 2)",
                )
            )
        elif update_existing and book_id in store.books:
            # OK; will update
            pass
        elif not update_existing and book_id in store.books:
            row_errors.append(("id", book_id, "duplicate id already in store"))
        else:
            seen_ids.add(book_id)

        # Validate title and author
        if not title:
            row_errors.append(("title", title, "title is required"))
        if not author:
            row_errors.append(("author", author, "author is required"))

        # Validate copies
        try:
            copies = int(copies_str)
            if copies < 0:
                row_errors.append(("copies", copies_str, "copies must be >= 0"))
            elif update_existing and book_id in store.books:
                # Check if lowering copies below open loans
                existing_book = store.books[book_id]
                if copies < existing_book.copies:
                    # Lowering; check open loans
                    num_open = len(open_loans(store, book_id))  # Use open_loans for members; for books we need to count
                    books_on_loan = sum(1 for loan in store.loans if loan.is_open and loan.book_id == book_id)
                    if copies < books_on_loan:
                        row_errors.append(
                            ("copies", copies_str, f"cannot lower copies to {copies} with {books_on_loan} open loans")
                        )
        except ValueError:
            row_errors.append(
                ("copies", copies_str, f"copies must be an integer, got {copies_str!r}")
            )
            copies = None

        # Validate ISBN
        if isbn_str:
            isbn_str = normalize_isbn(isbn_str)
            if not is_valid_isbn(isbn_str):
                row_errors.append(("isbn", isbn_str, f"invalid ISBN {isbn_str!r}"))

        # Validate year
        if year_str:
            try:
                year = int(year_str)
                current_year = today.year
                if year < 1450 or year > current_year + 1:
                    row_errors.append(
                        (
                            "year",
                            year_str,
                            f"year must be between 1450 and {current_year + 1}, got {year}",
                        )
                    )
            except ValueError:
                row_errors.append(
                    ("year", year_str, f"year must be an integer, got {year_str!r}")
                )

        # Validate genres (semicolon-separated list)
        genres = []
        if genres_str:
            genres = [g.strip() for g in genres_str.split(";") if g.strip()]

        # Strip formula prefixes
        title = _strip_formula_prefix(title)
        author = _strip_formula_prefix(author)
        isbn_str = _strip_formula_prefix(isbn_str) if isbn_str else ""
        for i, g in enumerate(genres):
            genres[i] = _strip_formula_prefix(g)

        # Collect errors for this row
        for col, val, msg in row_errors:
            errors.append(ImportError(row_number, col, val, msg))

        # If this row is valid, add to books list
        if not row_errors:
            year = None
            if year_str:
                try:
                    year = int(year_str)
                except ValueError:
                    pass
            books.append(
                Book(
                    id=book_id,
                    title=title,
                    author=author,
                    copies=copies if copies is not None else 0,
                    isbn=isbn_str,
                    year=year,
                    genres=genres,
                )
            )

        row_number += 1

    # Determine which books have errors (by id)
    error_ids = set(
        e.column if e.column == "id" else None for e in errors if e.column == "id"
    )
    invalid_row_count = len(set(e.row_number for e in errors))

    result = ImportResult(
        total_rows=row_number - 2,  # Excluding header
        valid_rows=len(books),
        invalid_rows=invalid_row_count,
        errors=errors,
        books=books if not errors or mode == "skip-invalid" else [],
    )

    return result


def import_members(
    file_path: str,
    store: LibraryStore,
    clock: Optional[Clock] = None,
    mode: str = "default",
    update_existing: bool = False,
) -> ImportResult:
    """Import members from CSV.

    Args:
        file_path: Path to CSV file
        store: LibraryStore instance
        clock: Clock for date validation; defaults to SystemClock
        mode: One of 'default' (all-or-nothing), 'dry-run', 'skip-invalid'
        update_existing: If True, update existing members instead of failing on duplicate

    Returns:
        ImportResult with validation errors and imported members.

    Raises:
        ValueError: If file cannot be read or headers are missing.
    """
    clock = clock or SystemClock()
    today = clock.today()

    # Read file with encoding detection
    try:
        content, encoding = _decode_file(file_path)
    except ValueError as e:
        raise ValueError(str(e))

    # Parse CSV
    lines = content.splitlines()
    if not lines:
        raise ValueError("Empty CSV file")

    reader = csv.reader(lines)
    header_row = next(reader)

    required_cols = ["id", "name", "email", "max_loans", "tier"]
    try:
        col_map, warnings = _parse_header(header_row, required_cols)
    except ValueError as e:
        raise ValueError(str(e))

    # Import warnings
    for warning in warnings:
        print(warning)

    # Validate rows
    errors: List[ImportError] = []
    members: List[Member] = []
    seen_ids = set()
    row_number = 2  # 1-indexed, header is row 1

    for row in reader:
        if not row or all(not cell.strip() for cell in row):
            # Skip empty rows
            row_number += 1
            continue

        # Extract fields
        try:
            member_id = row[col_map["id"]].strip()
            name = row[col_map["name"]].strip()
            email = row[col_map["email"]].strip()
            max_loans_str = row[col_map["max_loans"]].strip()
            tier = row[col_map["tier"]].strip()
        except IndexError:
            errors.append(
                ImportError(row_number, "row", row, "row has fewer columns than header")
            )
            row_number += 1
            continue

        row_errors = []

        # Validate id
        if not member_id:
            row_errors.append(("id", member_id, "member id is required"))
        elif member_id in seen_ids:
            row_errors.append(("id", member_id, "duplicate id within file"))
        elif update_existing and member_id in store.members:
            # OK; will update
            pass
        elif not update_existing and member_id in store.members:
            row_errors.append(("id", member_id, "duplicate id already in store"))
        else:
            seen_ids.add(member_id)

        # Validate name
        if not name:
            row_errors.append(("name", name, "name is required"))

        # Validate email (basic format)
        if email:
            if "@" not in email or "." not in email.split("@")[-1]:
                row_errors.append(("email", email, "invalid email format"))

        # Validate max_loans
        max_loans = None
        if max_loans_str:
            try:
                max_loans = int(max_loans_str)
                if max_loans < 0:
                    row_errors.append(
                        ("max_loans", max_loans_str, "max_loans must be >= 0")
                    )
            except ValueError:
                row_errors.append(
                    (
                        "max_loans",
                        max_loans_str,
                        f"max_loans must be an integer, got {max_loans_str!r}",
                    )
                )

        # Strip formula prefixes
        name = _strip_formula_prefix(name)
        email = _strip_formula_prefix(email)
        tier = _strip_formula_prefix(tier)

        # Collect errors for this row
        for col, val, msg in row_errors:
            errors.append(ImportError(row_number, col, val, msg))

        # If this row is valid, add to members list
        if not row_errors:
            from .models import DEFAULT_MAX_LOANS
            members.append(
                Member(
                    id=member_id,
                    name=name,
                    email=email,
                    max_loans=max_loans if max_loans is not None else DEFAULT_MAX_LOANS,
                    tier=tier,
                    joined_on=today.isoformat(),
                )
            )

        row_number += 1

    invalid_row_count = len(set(e.row_number for e in errors))

    result = ImportResult(
        total_rows=row_number - 2,  # Excluding header
        valid_rows=len(members),
        invalid_rows=invalid_row_count,
        errors=errors,
        members=members if not errors or mode == "skip-invalid" else [],
    )

    return result


def write_error_csv(file_path: str, errors: List[ImportError]) -> None:
    """Write error report CSV."""
    if not errors:
        return

    output_path = f"{file_path}.errors.csv"
    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["row_number", "column", "value", "error"])
        for error in errors:
            writer.writerow(
                [error.row_number, error.column, error.value, error.message]
            )
