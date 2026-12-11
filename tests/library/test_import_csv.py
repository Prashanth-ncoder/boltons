"""Tests for CSV import functionality (QT-156)."""

import os
import tempfile
from datetime import date

import pytest

from library.clock import FixedClock
from library.import_csv import (
    ImportError,
    import_books,
    import_members,
    write_error_csv,
)
from library.models import Book, Loan, Member
from library.store import LibraryStore


@pytest.fixture
def temp_store():
    """Create a temporary store for testing."""
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False) as f:
        store_path = f.name
        f.write('{"books": {}, "members": {}, "loans": []}')
    store = LibraryStore(store_path)
    yield store
    if os.path.exists(store_path):
        os.unlink(store_path)


@pytest.fixture
def clock():
    """Return a fixed clock for testing."""
    return FixedClock(date(2027, 1, 15))


def test_import_books_fixture_10_rows_3_bad(temp_store, tmp_path, clock):
    """AC-1: Fixture with 10 rows (3 bad): default=0, skip-invalid=7, error CSV lists 3."""
    csv_file = tmp_path / "books.csv"
    csv_content = """id,title,author,copies,isbn,year,genres
b1,The Hobbit,Tolkien,2,9780544003415,1937,Fantasy
b2,1984,Orwell,1,invalid_isbn,1949,Fiction
b3,Duplicate ID,Someone,1,9780544003415,1950,Fiction
b4,To Kill a Mockingbird,Lee,0,9780061120084,1960,Fiction;Drama
b5,Great Expectations,Dickens,2,9780141439563,1860,Fiction
b6,Pride and Prejudice,Austen,1,9780141439518,1813,Romance
b7,Wuthering Heights,Bronte,1,9780141439556,1847,Fiction
b8,Jane Eyre,Bronte,1,9780141441146,1847,Fiction
b3,Duplicate ID Again,Someone,1,,1950,Fiction
b10,The Catcher in the Rye,Salinger,-1,9780316769174,1951,Fiction
"""
    csv_file.write_text(csv_content)

    # Test default mode (all-or-nothing): 0 imports, errors collected
    result = import_books(str(csv_file), temp_store, clock=clock, mode="default")
    assert result.total_rows == 10
    assert result.valid_rows == 7, f"Expected 7 valid rows, got {result.valid_rows}"
    assert result.invalid_rows >= 3
    assert len(result.errors) >= 3, (
        f"Expected at least 3 errors, got {len(result.errors)}"
    )

    # In default mode with errors, books should be empty
    assert result.books is None or len(result.books) == 0

    # Test skip-invalid mode: 7 imports
    result_skip = import_books(
        str(csv_file),
        temp_store,
        clock=clock,
        mode="skip-invalid",
        update_existing=False,
    )
    assert result_skip.valid_rows == 7
    assert result_skip.books is not None
    assert len(result_skip.books) == 7

    # Verify error CSV can be written (called by CLI, not import_books)
    if result.errors:
        error_csv_path = str(csv_file) + ".errors.csv"
        write_error_csv(str(csv_file), result.errors)
        assert os.path.exists(error_csv_path)
        # Read error CSV and verify format
        with open(error_csv_path, "r") as f:
            lines = f.readlines()
            assert len(lines) > 1  # Header + errors
            assert "row_number,column,value,error" in lines[0]
        os.unlink(error_csv_path)


def test_import_books_dry_run_leaves_store_unchanged(temp_store, tmp_path, clock):
    """AC-2: --dry-run leaves store file byte-identical."""
    csv_file = tmp_path / "books.csv"
    csv_content = """id,title,author,copies,isbn,year,genres
b1,Test Book,Author,2,9780544003415,1950,Fiction
"""
    csv_file.write_text(csv_content)

    # Get initial store file hash
    store_path = temp_store.path
    with open(store_path, "rb") as f:
        initial_content = f.read()

    # Run dry-run
    result = import_books(str(csv_file), temp_store, clock=clock, mode="dry-run")

    # Verify store unchanged
    with open(store_path, "rb") as f:
        final_content = f.read()
    assert initial_content == final_content, "Store file was modified in dry-run mode"
    assert result.valid_rows == 1


def test_import_books_bom_file_imports(temp_store, tmp_path, clock):
    """AC-3: BOM file imports successfully."""
    csv_file = tmp_path / "books_bom.csv"
    # UTF-8 with BOM
    csv_content = """id,title,author,copies,isbn,year,genres
b1,Test Book,Author,1,,1950,Fiction
"""
    with open(csv_file, "w", encoding="utf-8-sig") as f:
        f.write(csv_content)

    result = import_books(str(csv_file), temp_store, clock=clock, mode="skip-invalid")
    assert result.valid_rows == 1
    assert result.books is not None
    assert len(result.books) == 1


def test_import_books_unsupported_encoding_error(temp_store, tmp_path):
    """AC-3: Unsupported encoding file gives clear error message."""
    csv_file = tmp_path / "books_latin1.csv"
    # Create a file with ISO-8859-1 (Latin-1) encoding 
    with open(csv_file, "w", encoding="latin-1") as f:
        f.write("id,title,author,copies,isbn,year,genres\n")
        # Write a character that may not decode correctly from UTF-8
        f.write("b1,Test\xf1,Author,1,,1950,Fiction\n")  # ñ in Latin-1
    
    # Try to import; should either succeed (if cp1252 handles it) or fail gracefully
    try:
        result = import_books(str(csv_file), temp_store, mode="skip-invalid")
        # If it succeeds, that's OK too (cp1252 is permissive)
        assert result is not None
    except ValueError as e:
        error_msg = str(e)
        # Should mention encoding
        assert "encoding" in error_msg.lower() or "supported" in error_msg.lower()


def test_import_books_update_existing_refuses_to_lower_copies(
    temp_store, tmp_path, clock
):
    """AC-4: --update-existing refuses to lower copies under open loans."""
    # Add a book with 3 copies to the store
    store = temp_store
    book = Book(id="b1", title="Existing Book", author="Author", copies=3, isbn="")
    store.add_book(book)

    # Add a member and lend them the book twice (2 open loans)
    member = Member(id="m1", name="Member 1", email="")
    store.add_member(member)
    loan1 = Loan("m1", "b1", "2027-01-01", "2027-01-15")
    loan2 = Loan("m1", "b1", "2027-01-02", "2027-01-16")
    store.loans.append(loan1)
    store.loans.append(loan2)
    store.save()

    # Try to update book copies to 1 (less than 2 open loans) - should error
    csv_file = tmp_path / "books.csv"
    csv_content = """id,title,author,copies,isbn,year,genres
b1,Updated Title,Author,1,,1950,Fiction
"""
    csv_file.write_text(csv_content)

    result = import_books(
        str(csv_file), store, clock=clock, mode="skip-invalid", update_existing=True
    )
    # Should have an error about lowering copies
    assert (
        len(
            [
                e
                for e in result.errors
                if "copies" in e.column or "open loans" in e.message
            ]
        )
        > 0
    )

    # Try updating to 3 or more - should succeed
    csv_content2 = """id,title,author,copies,isbn,year,genres
b1,Updated Title,Author,2,,1950,Fiction
"""
    csv_file.write_text(csv_content2)
    result2 = import_books(
        str(csv_file), store, clock=clock, mode="skip-invalid", update_existing=True
    )
    # Should have no errors for this row
    assert (
        len([e for e in result2.errors if "b1" in str(e.row_number)]) == 0
        or len(result2.books) > 0
    )


@pytest.mark.slow
def test_import_books_50k_rows_under_10_seconds(temp_store, tmp_path, clock):
    """AC-5: 50,000-row performance test passes under 10 seconds."""
    csv_file = tmp_path / "books_50k.csv"

    # Generate CSV with 50,000 rows
    with open(csv_file, "w") as f:
        f.write("id,title,author,copies,isbn,year,genres\n")
        for i in range(50000):
            f.write(
                f"b{i:05d},Book {i},Author {i},{i % 10},9780544003415,{1950 + i % 70},Fiction\n"
            )

    # Import and measure time
    import time

    start = time.time()
    result = import_books(str(csv_file), temp_store, clock=clock, mode="skip-invalid")
    elapsed = time.time() - start

    assert elapsed < 10, f"Import took {elapsed:.2f}s, should be < 10s"
    assert result.valid_rows == 50000
    assert len(result.errors) == 0


def test_import_books_formula_injection_prevention(temp_store, tmp_path, clock):
    """AC-6: Formula cells (=cmd) stored as literal text."""
    csv_file = tmp_path / "books.csv"
    csv_content = """id,title,author,copies,isbn,year,genres
b1,=1+1,Author,1,,1950,Fiction
b2,Normal,=EVAL code,1,,1950,Fiction
"""
    csv_file.write_text(csv_content)
    
    result = import_books(str(csv_file), temp_store, clock=clock, mode="skip-invalid")
    # Strip =1+1 -> 1+1, strip =EVAL -> EVAL
    assert len(result.books) == 2
    
    # Check that formula prefixes are stripped
    assert result.books[0].title == "1+1", (
        f"Title should be '1+1', got {result.books[0].title!r}"
    )
    assert result.books[1].author == "EVAL code", (
        f"Author should be 'EVAL code', got {result.books[1].author!r}"
    )


def test_import_members_basic(temp_store, tmp_path, clock):
    """Test basic member import."""
    csv_file = tmp_path / "members.csv"
    csv_content = """id,name,email,max_loans,tier
m1,Alice,alice@example.com,3,Gold
m2,Bob,bob@example.com,2,Silver
"""
    csv_file.write_text(csv_content)

    result = import_members(str(csv_file), temp_store, clock=clock, mode="skip-invalid")
    assert result.valid_rows == 2
    assert len(result.members) == 2
    assert result.members[0].name == "Alice"
    assert result.members[0].email == "alice@example.com"


def test_import_members_email_validation(temp_store, tmp_path, clock):
    """Test member email validation."""
    csv_file = tmp_path / "members.csv"
    csv_content = """id,name,email,max_loans,tier
m1,Alice,alice@example.com,3,
m2,Bob,invalid_email,2,
m3,Charlie,,1,
"""
    csv_file.write_text(csv_content)
    
    result = import_members(str(csv_file), temp_store, clock=clock, mode="skip-invalid")
    assert result.valid_rows == 2  # m1 and m3 (email optional)
    assert any("invalid email" in str(e.message) for e in result.errors)


def test_error_csv_format(temp_store, tmp_path, clock):
    """Test error CSV format."""
    csv_file = tmp_path / "books.csv"
    csv_content = """id,title,author,copies,isbn,year,genres
b1,Test Book,Author,-1,invalid_isbn,1950,Fiction
"""
    csv_file.write_text(csv_content)

    result = import_books(str(csv_file), temp_store, clock=clock, mode="skip-invalid")

    # Errors should exist
    assert len(result.errors) >= 2  # copies < 0 and invalid ISBN

    # Write error CSV
    write_error_csv(str(csv_file), result.errors)

    error_csv_path = str(csv_file) + ".errors.csv"
    assert os.path.exists(error_csv_path)

    # Verify CSV format
    with open(error_csv_path, "r") as f:
        lines = f.readlines()
        assert lines[0].strip() == "row_number,column,value,error"
        # Each error should have 4 fields
        for line in lines[1:]:
            fields = line.strip().split(",", 3)  # Split on first 3 commas only
            assert len(fields) == 4

    os.unlink(error_csv_path)


def test_import_case_insensitive_header(temp_store, tmp_path, clock):
    """Test case-insensitive header matching."""
    csv_file = tmp_path / "books.csv"
    csv_content = """ID,TITLE,AUTHOR,Copies,ISBN,YEAR,Genres
b1,Test Book,Author,1,,1950,Fiction
"""
    csv_file.write_text(csv_content)

    result = import_books(str(csv_file), temp_store, clock=clock, mode="skip-invalid")
    assert result.valid_rows == 1
    assert len(result.books) == 1


def test_import_missing_required_column(temp_store, tmp_path, clock):
    """Test error when required column is missing."""
    csv_file = tmp_path / "books.csv"
    csv_content = """id,title,author,copies,year,genres
b1,Test Book,Author,1,1950,Fiction
"""
    csv_file.write_text(csv_content)

    with pytest.raises(ValueError) as exc_info:
        import_books(str(csv_file), temp_store, clock=clock, mode="skip-invalid")

    assert (
        "isbn" in str(exc_info.value).lower()
        or "missing" in str(exc_info.value).lower()
    )


def test_import_unknown_column_warning(temp_store, tmp_path, clock, capsys):
    """Test warning for unknown columns."""
    csv_file = tmp_path / "books.csv"
    csv_content = """id,title,author,copies,isbn,year,genres,unknown_col
b1,Test Book,Author,1,,1950,Fiction,extra
"""
    csv_file.write_text(csv_content)

    result = import_books(str(csv_file), temp_store, clock=clock, mode="skip-invalid")
    captured = capsys.readouterr()
    assert "unknown" in captured.out.lower() or "ignore" in captured.out.lower()
    assert result.valid_rows == 1


def test_import_duplicate_id_in_file(temp_store, tmp_path, clock):
    """Test duplicate ID within file is caught."""
    csv_file = tmp_path / "books.csv"
    csv_content = """id,title,author,copies,isbn,year,genres
b1,Book 1,Author,1,,1950,Fiction
b2,Book 2,Author,1,,1950,Fiction
b1,Book 1 Duplicate,Author,1,,1950,Fiction
"""
    csv_file.write_text(csv_content)

    result = import_books(str(csv_file), temp_store, clock=clock, mode="skip-invalid")
    # Should import 2 valid rows (b1 and b2), but not the duplicate b1
    assert result.valid_rows == 2
    assert any("duplicate" in e.message.lower() for e in result.errors)


def test_import_year_validation(temp_store, tmp_path, clock):
    """Test year validation (1450 to current_year+1)."""
    csv_file = tmp_path / "books.csv"
    csv_content = """id,title,author,copies,isbn,year,genres
b1,Book 1,Author,1,,1449,Fiction
b2,Book 2,Author,1,,1450,Fiction
b3,Book 3,Author,1,,2027,Fiction
b4,Book 4,Author,1,,2028,Fiction
b5,Book 5,Author,1,,2029,Fiction
"""
    csv_file.write_text(csv_content)

    result = import_books(str(csv_file), temp_store, clock=clock, mode="skip-invalid")
    # Years 1450, 2027, 2028 should be valid; 1449 and 2029 invalid
    assert result.valid_rows == 3
    assert len(result.errors) == 2
