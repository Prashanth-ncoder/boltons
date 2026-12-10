import io
import json

from library.cli import main


def run(tmp_path, *args):
    out = io.StringIO()
    code = main(["--store", str(tmp_path / "lib.json"), "--today", "2026-12-01"] + list(args), out=out)
    return code, out.getvalue()


def test_full_flow(tmp_path):
    assert run(tmp_path, "add-book", "b1", "Godan", "Premchand", "--copies", "1")[0] == 0
    assert run(tmp_path, "add-member", "m1", "Asha")[0] == 0
    code, text = run(tmp_path, "borrow", "m1", "b1")
    assert code == 0 and "due 2026-12-15" in text
    code, text = run(tmp_path, "search", "god")
    assert "0 free" in text
    code, text = run(tmp_path, "member", "m1")
    assert json.loads(text)["open_loans"][0]["book_id"] == "b1"
    out = io.StringIO()
    main(["--store", str(tmp_path / "lib.json"), "--today", "2026-12-25", "overdue"], out=out)
    assert "m1,b1,2026-12-15,10,50" in out.getvalue()


def test_refused_action_exit_code(tmp_path, capsys):
    code, _ = run(tmp_path, "borrow", "m1", "b1")
    assert code == 2
    assert "unknown member" in capsys.readouterr().err
