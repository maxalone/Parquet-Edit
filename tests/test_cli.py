"""Riga di comando: stessi numeri della finestra, codici di uscita, file controllato mai toccato."""
import json
import os
import subprocess
import sys

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from pqedit import cli, i18n, ui
from tests.test_chatcheck import A, U
from tests.test_ui import app, win  # noqa: F401

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIL = "laura.bianchi@posta-inventata.org"
ROWS = [{"id": 1, "messages": [U("uno"), A("due")], "nota": MAIL}, {"id": 2, "messages": [U("uno"), A("due")], "nota": MAIL},
        {"id": 3, "messages": [U("q"), A("")], "nota": None}]


@pytest.fixture(autouse=True)
def italian():
    yield
    i18n.set_language("it")


def make(tmp_path, kind, rows=ROWS):
    p = str(tmp_path / f"chat.{kind}")
    if kind == "parquet":
        pq.write_table(pa.Table.from_pylist(rows), p)
    else:
        with open(p, "w", encoding="utf-8") as f:
            f.write("".join(json.dumps(r) + "\n" for r in rows))
    return p


def run(*args):
    return subprocess.run([sys.executable, *args], capture_output=True, text=True, encoding="utf-8", cwd=ROOT, timeout=60,
                          env={**os.environ, "PYTHONIOENCODING": "utf-8"})


@pytest.mark.parametrize("kind", ["parquet", "jsonl"])
def test_same_numbers_as_the_window(win, tmp_path, capsys, kind):     # noqa: F811
    p = make(tmp_path, kind)
    there = set(os.listdir(tmp_path))
    before, stat = open(p, "rb").read(), os.stat(p).st_mtime_ns
    assert cli.main([p, "--lang", "it", "--html", str(tmp_path / "r.html"), "--json", str(tmp_path / "r.json")]) == 1
    out = capsys.readouterr().out
    r, page = json.load(open(tmp_path / "r.json", encoding="utf-8")), open(tmp_path / "r.html", encoding="utf-8").read()
    win.open_path(p, ask=False)
    win.a_audit.trigger()
    assert [r["problems"]["total"][k] for k in ("found", "fixed", "deleted", "ignored", "left")] == [int(x.text()) for x in win.issues.tiles.numbers]
    assert r["problems"]["total"]["found"] == 4 and r["changes"] is None and r["before"] is None and "riga di comando" in page
    for piece in ("laura", "posta-inventata", str(tmp_path)):
        assert piece not in page and piece not in json.dumps(r)
    assert "laura" not in out and "la…" not in out and "4" in out
    assert open(p, "rb").read() == before and os.stat(p).st_mtime_ns == stat
    assert set(os.listdir(tmp_path)) == there | {"r.html", "r.json"}


def test_exit_codes(tmp_path, capsys):
    clean = make(tmp_path, "jsonl", [{"a": "x"}, {"a": "y"}])
    assert cli.main([clean]) == 0
    broken = tmp_path / "rotto.jsonl"
    broken.write_text('{"a": 1}\n{rotta\n')
    assert cli.main([str(broken)]) == 1
    fake = tmp_path / "finto.parquet"
    fake.write_text("non sono un parquet")
    capsys.readouterr()
    assert cli.main([str(fake)]) == 2 and cli.main([str(tmp_path / "manca.parquet")]) == 2
    got = capsys.readouterr()
    assert not got.out and len(got.err.splitlines()) >= 2 and "Traceback" not in got.err
    with pytest.raises(SystemExit) as e:
        cli.main([clean, "--htm", "x.html"])
    assert e.value.code == 2


def test_never_overwrites_data(tmp_path, capsys):
    p = make(tmp_path, "json", ROWS[:1])
    other = tmp_path / "altro.json"
    other.write_text("{}")
    before = open(p, "rb").read()
    assert cli.main([p, "--json", p, "--force"]) == 2
    if hasattr(os, "symlink") and os.name != "nt":
        os.symlink(p, tmp_path / "link.json")
        assert cli.main([p, "--json", str(tmp_path / "link.json"), "--force"]) == 2
    assert cli.main([p, "--json", str(other)]) == 2 and other.read_text() == "{}"
    assert cli.main([p, "--html", str(tmp_path / "dati.csv")]) == 2 and cli.main([p, "--json", str(tmp_path / "no" / "r.json")]) == 2
    assert open(p, "rb").read() == before
    assert cli.main([p, "--json", str(other), "--force"]) == 1 and json.loads(other.read_text("utf-8"))["file"] == "chat.json"


def test_file_changed_while_checking(tmp_path, monkeypatch, capsys):
    p = make(tmp_path, "jsonl")
    real = cli.audit.table
    monkeypatch.setattr(cli.audit, "table", lambda *a: (os.utime(p, (1, 1)), real(*a))[1])
    assert cli.main([p, "--json", str(tmp_path / "r.json")]) == 2 and not (tmp_path / "r.json").exists()


def test_as_a_program_and_without_qt(tmp_path):
    p = make(tmp_path, "parquet")
    r = run("run.py", "--check", p, "--lang", "ru")
    assert r.returncode == 1 and "Найдено" in r.stdout or "проблем" in r.stdout.lower(), r.stderr
    r = run("-c", f"import sys; from pqedit import cli; c = cli.main([{p!r}]); assert not any(m.startswith('PySide6') for m in sys.modules); sys.exit(c)")
    assert r.returncode == 1 and not r.stderr
    assert run("-m", "pqedit.cli", "--help").returncode == 0


def test_version_and_languages():
    assert cli.VERSION == ui.APP_VERSION
    assert all(len(v) == 4 and len({x.count("{") for x in v}) == 1 for v in cli.TEXTS.values())
