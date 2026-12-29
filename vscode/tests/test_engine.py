"""Prove del motore. Uso: python vscode/build.py, poi python -m pytest vscode/tests."""
import json
import os
import pathlib
import shutil
import subprocess
import sys

import pyarrow.parquet as pq
import pytest

ENGINE = pathlib.Path(__file__).parents[1] / "engine"
sys.path.insert(0, str(ENGINE))
import docs                         # noqa: E402
from pqedit import i18n             # noqa: E402

DATA = pathlib.Path(__file__).parent / "data"


@pytest.fixture(autouse=True)
def lang():
    i18n.set_language("it")


@pytest.fixture
def parquet(tmp_path):
    return shutil.copy(DATA / "prova-parquet-edit.parquet", tmp_path / "a.parquet")


def same(a, b):
    """Confronto per testo: NaN non e' uguale a se stesso."""
    return a.type == b.type and repr(a) == repr(b)


def pick(doc, code):
    return next(i for i in doc.issues() if i.code == code)


def fix(doc, code):
    i = pick(doc, code)
    draft = [{"raw": m["raw"]} for m in doc.conversation(i.row_id, i.col_key, i.code, i.detail, i.find, i.message)["messages"]]
    p = doc.propose(i.col_key, draft, i.code, i.detail, i.find, i.message)
    return doc.apply(i.row_id, i.col_key, draft=[{"raw": m["raw"]} for m in p["messages"]])


def test_expected_issues(parquet):
    d = docs.open_doc(str(parquet))
    assert [i.row_id for i in d.issues()] == [*range(1, 27), 41]
    d.compare(str(DATA / "test-di-confronto.parquet"))
    assert len(d.issues()) == 29


def test_every_issue_has_a_view(parquet):
    d = docs.open_doc(str(parquet))
    for lang in ("it", "en"):
        i18n.set_language(lang)
        for i in d.issues():
            c = d.conversation(i.row_id, i.col_key, i.code, i.detail, i.find, i.message)
            assert "messages" in c or "raw" in c or "vector" in c
            json.dumps(c)


def test_fix_save_changes_only_that_cell(parquet):
    before = pq.read_table(parquet)
    d = docs.open_doc(str(parquet))
    fix(d, "unknown_role")
    assert len(d.issues()) == 26
    d.undo()
    assert len(d.issues()) == 27
    d.redo()
    d.save()
    after = pq.read_table(parquet)
    assert after.schema.equals(before.schema, check_metadata=True)
    for n in before.column_names:
        diff = [r for r in range(before.num_rows) if not same(before[n][r], after[n][r])]
        assert diff == ([1] if n == "messages" else []), n
    assert after["messages"][1].as_py()[1]["role"] == "assistant"
    assert pathlib.Path(str(parquet) + ".bak").read_bytes() == (DATA / "prova-parquet-edit.parquet").read_bytes()


def test_delete_and_undo(parquet):
    d = docs.open_doc(str(parquet))
    d.delete(24)
    assert len(d.issues()) == 26 and len(d.order()) == 299
    d.undo()
    assert len(d.issues()) == 27 and len(d.order()) == 300


@pytest.mark.parametrize("save_first", [False, True])
def test_backup(parquet, save_first):
    d = docs.open_doc(str(parquet))
    if save_first:
        d.delete(5)
        d.save()
    fix(d, "unknown_role")
    d.delete(24)
    b = json.loads(json.dumps(d.snapshot()), parse_int=lambda x: int(float(x)))      # i numeri come li rende JavaScript
    e = docs.open_doc(str(parquet), b)
    x, y = e.store.to_table(), d.store.to_table()
    assert x.schema == y.schema and len(x) == len(y)
    assert all(same(a, b) for n in x.column_names for a, b in zip(x[n], y[n]))
    os.utime(parquet, (1, 1))
    with pytest.raises(docs.EngineError) as x:
        docs.open_doc(str(parquet), b)
    assert x.value.code == "stale"


def test_backup_after_undoing_a_saved_delete(parquet, tmp_path):
    d = docs.open_doc(str(parquet))
    d.delete(5)
    d.save()
    d.undo()
    assert d.snapshot() is None
    d.save_as(str(tmp_path / "copia.parquet"))
    e = docs.open_doc(str(parquet), {"copy": str(tmp_path / "copia.parquet"), "stamp": d.state()["stamp"]})
    assert len(e.order()) == 300 and e.snapshot() is None
    e.save()
    assert pq.read_table(parquet).num_rows == 300


@pytest.mark.parametrize("name", ["prova-parquet-edit.parquet", "conversazioni.jsonl"])
def test_external_change_is_not_overwritten(tmp_path, name):
    p = shutil.copy(DATA / name, tmp_path / name)
    d = docs.open_doc(str(p))
    d.delete(d.issues()[0].row_id)
    os.utime(p, (1, 1))
    old = p.read_bytes()
    with pytest.raises(docs.EngineError) as x:
        d.save()
    assert x.value.code == "changed" and p.read_bytes() == old
    d.save(overwrite=True)
    assert pathlib.Path(str(p) + ".external.bak").read_bytes() == old


def test_delta_is_read_only():
    d = docs.open_doc(str(DATA / "tabella-delta" / "part-00000-prova.snappy.parquet"))
    assert d.state()["read_only"]
    with pytest.raises(docs.EngineError):
        d.delete(0)


def test_memory_guard(parquet, monkeypatch):
    monkeypatch.setattr(docs, "memory_left", lambda: 1000)
    with pytest.raises(docs.EngineError) as x:
        docs.open_doc(str(parquet))
    assert x.value.code == "large"
    docs.open_doc(str(parquet), allow_large=True)


ODD = (b'\xef\xbb\xbf{"id":1,"n":1.50,"big":12345678901234567890.123,"messages":[{"role":"user","content":"ci\\u00e0o"},'
       b'{"role":"assistente","content":"s\\u00ec"}]}\r\n'
       b'\r\n'
       b'  {"messages" : [{"role": "user", "content": "caff\xc3\xa8"}], "x": [1e-5, 2], "x": 3}\r\n'
       b'{"messages": [{"role": "user", "content": "tronca\r\n'
       b'\xff\xfe\r\n'
       b'{"id": 9}\r\n'
       b'{"messages": [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}]}')


def test_jsonl_touches_only_the_field(tmp_path):
    p = tmp_path / "odd.jsonl"
    p.write_bytes(ODD)
    d = docs.open_doc(str(p))
    assert [(i.row_id, i.code) for i in d.issues()] == [(0, "unknown_role"), (2, "no_answer"), (3, "not_json"),
                                                         (4, "not_json"), (5, "empty_chat")]
    d.save_as(str(tmp_path / "same.jsonl"))
    assert (tmp_path / "same.jsonl").read_bytes() == ODD
    fix(d, "unknown_role")
    want = ODD.replace(b"assistente", b"assistant")
    d.apply(2, 0 if d.fields[0] == "messages" else d.fields.index("messages"),
            messages=[{"role": "user", "content": "caffè"}, {"role": "assistant", "content": "sì"}])
    want = want.replace('"caffè"}]'.encode(), '"caffè"}, {"role": "assistant", "content": "sì"}]'.encode())
    key = d.fields.index("messages")
    with pytest.raises(docs.EngineError):
        d.apply(4, docs.LINE, text="{}")
    with pytest.raises(docs.EngineError):
        d.apply(3, docs.LINE, text='{"messages": ')
    d.delete(4)
    want = want.replace(b"\xff\xfe\r\n", b"")
    d.apply(5, key, messages=[{"role": "user", "content": "q"}, {"role": "assistant", "content": "r"}])
    want = want.replace(b'{"id": 9}', b'{"id": 9, "messages": [{"role": "user", "content": "q"}, {"role": "assistant", "content": "r"}]}')
    b = json.loads(json.dumps(d.snapshot()))
    e = docs.open_doc(str(p), b)
    assert e.lines[0] == d.lines[0] and [x for x in e.lines if x is not None] == [x for x in d.lines if x is not None]
    d.save()
    assert p.read_bytes() == want
    assert (tmp_path / "odd.jsonl.bak").read_bytes() == ODD


def test_jsonl_matches_parquet_checks(tmp_path, parquet):
    """Gli stessi dati in JSONL danno gli stessi problemi (id e testi compresi)."""
    d = docs.open_doc(str(parquet))
    from pqedit import jsonl
    p = tmp_path / "x.jsonl"
    jsonl.export(d.store, str(p))
    e = docs.open_doc(str(p))
    assert [(i.row_id, i.code, i.detail) for i in e.issues()] == [(i.row_id, i.code, i.detail) for i in d.issues()]
    e.compare(str(DATA / "test-di-confronto.parquet"))
    assert len(e.issues()) == 29


def test_reference_jsonl(tmp_path):
    d = docs.open_doc(str(DATA / "conversazioni.jsonl"))
    n = len(d.issues())
    d.compare(str(DATA / "conversazioni.jsonl"))
    assert len(d.issues()) == n + 3


def test_symlink_and_readonly_mode(tmp_path):
    real = shutil.copy(DATA / "conversazioni.jsonl", tmp_path / "r.jsonl")
    os.chmod(real, 0o640)
    link = tmp_path / "l.jsonl"
    link.symlink_to(real)
    d = docs.open_doc(str(link))
    d.delete(d.issues()[0].row_id)
    d.save()
    assert link.is_symlink() and os.stat(real).st_mode & 0o777 == 0o640 and len(real.read_bytes().splitlines()) == 3


def test_protocol(parquet):
    reqs = [{"id": 1, "method": "language", "params": {"language": "en"}}, {"id": 2, "method": "open", "params": {"path": str(parquet)}},
            {"id": 3, "method": "undo"}, {"id": 4, "method": "conversation", "params": {"row": 999, "key": 19}}]
    r = subprocess.run([sys.executable, str(ENGINE / "server.py")], input="".join(json.dumps(q) + "\n" for q in reqs),
                       capture_output=True, text=True, timeout=60)
    out = {m["id"]: m for m in map(json.loads, r.stdout.splitlines()) if "id" in m}
    assert out[1]["result"]["fix"] == "Fix" and len(out[2]["result"]["issues"]) == 27
    assert out[3]["error"] and out[4]["error"]


def test_draft_keeps_what_was_not_touched(tmp_path):
    """Numeri lunghi, campi NULL e fine riga dei messaggi non toccati passano intatti dall'interfaccia."""
    p = tmp_path / "a.jsonl"
    p.write_text('{"messages": [{"role": "utente", "content": "a\\r\\nb", "seed": 12345678901234567890, "nota": null}]}\n')
    d = docs.open_doc(str(p))
    i = d.issues()[0]
    m = d.conversation(i.row_id, i.col_key, i.code, i.detail)["messages"][0]
    d.apply(i.row_id, i.col_key, draft=[{"raw": m["raw"], "role": "user"}, {"raw": None, "role": "assistant", "content": "ok"}])
    assert p.read_text().replace("utente", "user").replace("}]}", '}, {"role": "assistant", "content": "ok"}]}').encode() == d.lines[0]
    with pytest.raises(docs.EngineError):
        d.apply(i.row_id, i.col_key, draft=[{"raw": m["raw"], "rest": "{"}])
    assert d.state()["dirty"]
    d.undo()
    assert not d.state()["dirty"]


# ------------------------------------------------------------------ casi trovati nei dataset pubblici (0.2.2)

def U(t="ciao"):
    return {"role": "user", "content": t}


def A(t="salve", **k):
    return {"role": "assistant", "content": t, **k}


def codes(chat, column="messages"):
    return [x[4] for x in docs.inspect_chat(chat, column)]


CALLS = [{"id": "0", "name": "f", "arguments": {"a": 1}}]


@pytest.mark.parametrize("chat", [
    [{"role": "system", "content": ""}, U(), A()],
    [U([{"type": "text", "value": "q"}]), A([{"type": "reasoning", "value": "r"}, {"type": "text", "value": "a"}])],
    [U(), A([{"type": "tool_call", "value": "{}"}]), {"role": "tool", "content": [{"type": "text", "value": "1"}]}, A()],
    [U(), A(None, tool_calls=CALLS), {"role": "tool", "content": "1", "id": "0"}, A()],
    [U(), A("x", tool_calls=CALLS), {"role": "tool", "content": "1", "tool_call_ids": ["0"]}, A()],
    [U(), A(None, tool_calls=CALLS), {"role": "tool", "content": "1", "tool_call_id": "0"}, A(None, tool_calls=CALLS),
     {"role": "tool", "content": "1", "tool_call_id": "0"}, A()],
    [U(), A("[f(a=1)]"), {"role": "tool", "content": "1"}, A()],
    [{"role": "system", "text": None, "system_prompt": "s"}, {"role": "user", "text": "q"}, {"role": "ai", "text": "a"}],
    [U(), {"role": "tool_call", "content": '{"name": "f", "arguments": {}}'}, {"role": "tool_response", "content": "1"}, A()],
])
def test_formats_seen_in_public_datasets(chat):
    assert codes(chat) == []


@pytest.mark.parametrize("chat,want", [
    ([U(), {"role": "tool", "content": "1"}, A()], ["tool_orphan"]),
    ([U(), A(None, tool_calls=CALLS), {"role": "tool", "content": "1", "id": "9"}, A()], ["tool_orphan", "tool_unanswered"]),
    ([U(), A("x", tool_calls=CALLS), {"role": "tool", "content": "1", "tool_call_ids": ["0", "7"]}, A()], ["tool_orphan"]),
    ([U(), A(None, tool_calls=CALLS * 2), {"role": "tool", "content": "1", "tool_call_id": "0"},
      {"role": "tool", "content": "1", "tool_call_id": "0"}, A()], ["tool_dup_id"]),
    ([U([{"type": "text", "value": " "}]), A()], ["empty"]), ([{"role": "user", "text": ""}, {"role": "ai", "text": "a"}], ["empty"]),
])
def test_real_errors_are_still_found(chat, want):
    assert codes(chat) == want


@pytest.mark.parametrize("text", [
    "info@azienda.it", "john.doe@gmail.com", "mario@example.org", "you@yourcompany.com", "actions/cache@v3.When", "a@email.com",
    "mongodb://root:pw@cluster0.mongodb.net/", "+1 (555) 123-4567", "+1234567890", "+1 202 555 0143", "42 +9999999966 =10",
    "0.4 +0.401234568 +0.506", "377 610 987 1597", "380 500 620", "$+536870911$", "47628-1713965888", "3999999999999999 2",
    "si trova tra `-----BEGIN PRIVATE KEY-----` e `-----END PRIVATE KEY-----`"])
def test_not_personal_and_not_secret(text):
    assert codes([U(text), A()]) == []


@pytest.mark.parametrize("text,want", [
    ("anna.verdi@gmail.com", "personal"), ("scrivi a Luca@Studio-Verdi.it.", "personal"), ("+39 333 765 4329", "personal"),
    ("+44 7700 900143", "personal"), ("cell. 3387654329", "personal"), ("338 765 4329", "personal"), ("+1 (212) 736-5000", "personal"),
    ("tel:+390266719876", "personal"), ("4111 1111 1111 1111 no, 4012 8888 8888 1881", "personal"), ("RSSMRA80A01H501U", "personal"),
    ("IT60 X054 2811 1010 0000 0123 456", "personal"), ("http://x.it/?mail=anna@verdi.it", "personal"),
    ("-----BEGIN RSA PRIVATE KEY-----\n" + "MIIEowIBAAKCAQEA" * 4, "secret"),
    ("k = \"-----BEGIN PRIVATE KEY-----\\n" + "MIIEowIBAAKCAQEA" * 4, "secret")])
def test_still_personal_or_secret(text, want):
    assert codes([U(text), A()]) == [want]


def _lines(tmp_path, rows):
    p = tmp_path / "x.jsonl"
    p.write_text("".join(json.dumps(r) + "\n" for r in rows), "utf-8")
    return docs.open_doc(str(p))


def test_whole_file_pattern_is_listed_once(tmp_path):
    d = _lines(tmp_path, [{"messages": [A(), U(), A("" if n == 3 else f"x{n}")]} for n in range(30)] + [{"messages": [U(f"y{n}"), A()]} for n in range(10)])
    s = d.state()
    assert [(i["code"], i["row"], bool(i["same"])) for i in s["issues"]] == [("starts_assistant", 0, True), ("empty", 3, False)]
    assert "30" in s["issues"][0]["same"] and "40" in s["issues"][0]["same"]
    assert "30 su 40" in s["summary"]
    i = s["issues"][0]
    d.ignore(i["row"], i["key"], i["kind"], i["detail"], i["find"])
    assert [x["code"] for x in d.state()["issues"]] == ["empty"]
    d = _lines(tmp_path, [{"messages": [U(f"anna{n}@verdi.it"), A()]} for n in range(30)])
    assert len(d.issues()) == 30        # dati personali e chiavi si elencano sempre tutti


def test_reply_in_another_column(tmp_path):
    rows = [{"conversations": [U(str(n))], "chosen": A(), "rejected": A()} for n in range(5)]
    assert _lines(tmp_path, rows).issues() == []
    assert len(_lines(tmp_path, [{"messages": r["conversations"]} for r in rows]).issues()) == 5


# ------------------------------------------------------------------ doppioni nello stesso file, lingue, guida

def _dup_rows():
    rows = [{"id": n, "messages": [U(f"domanda {n % 6}"), A()]} for n in range(10)]     # 6..9 ripetono 0..3
    rows[8]["messages"] = list(reversed(rows[8]["messages"]))                           # stessi messaggi, altro ordine
    return rows


@pytest.mark.parametrize("kind", ["jsonl", "parquet"])
def test_duplicates_in_the_same_file(tmp_path, kind):
    d = _lines(tmp_path, _dup_rows())
    if kind == "parquet":
        import pyarrow as pa
        pq.write_table(pa.Table.from_pylist(_dup_rows()), tmp_path / "d.parquet")
        d = docs.open_doc(str(tmp_path / "d.parquet"))
    whole = d.duplicates()
    assert whole["extra"] == 0 and "«id»" in whole["hint"]
    r = d.duplicates([1])
    assert (r["extra"], [(g["number"], g["copies"], g["preview"]) for g in r["groups"]]) == \
        (3, [("1", ["7"], "domanda 0"), ("2", ["8"], "domanda 1"), ("4", ["10"], "domanda 3")])
    assert r["hint"] == "" and "3" in r["summary"]
    before, issues = open(d.path, "rb").read(), [i.ident() for i in d.issues()]
    with pytest.raises(docs.EngineError):
        d.delete_duplicates([1], 4)
    assert len(d.order()) == 10
    d.delete_duplicates([1], 3)
    assert [int(x) for x in d.order()] == [0, 1, 2, 3, 4, 5, 8] and d.duplicates([1])["extra"] == 0
    snap = json.loads(json.dumps(d.snapshot()))
    again = docs.open_doc(d.path, snap)
    assert [int(x) for x in again.order()] == [0, 1, 2, 3, 4, 5, 8]
    d.undo()
    assert len(d.order()) == 10 and [i.ident() for i in d.issues()] == issues
    d.redo()
    d.save()
    assert open(d.path + ".bak", "rb").read() == before
    if kind == "jsonl":
        lines = before.splitlines(True)
        assert open(d.path, "rb").read() == b"".join(lines[n] for n in (0, 1, 2, 3, 4, 5, 8))
    d.undo()
    d.save()
    if kind == "jsonl":
        assert open(d.path, "rb").read() == before
    else:
        assert pq.read_table(d.path).column("id").to_pylist() == list(range(10))


def test_duplicates_skip_unreadable_lines(tmp_path):
    p = tmp_path / "x.jsonl"
    p.write_bytes(b'{"a": 1}\n{rotta\n{rotta\n\n{"a": 1}\n{"a": 2, "b": null}\n{"a": 2}\n[1]\n{"a": 1.5}\n{"a": true}\n')
    d = docs.open_doc(str(p))
    r = d.duplicates()
    assert [(g["number"], g["copies"]) for g in r["groups"]] == [("1", ["5"]), ("6", ["7"])]
    d.delete_duplicates([0, 1], 2)
    d.save()
    assert p.read_bytes() == b'{"a": 1}\n{rotta\n{rotta\n\n{"a": 2, "b": null}\n[1]\n{"a": 1.5}\n{"a": true}\n'


def test_duplicates_read_only():
    d = docs.open_doc(str(next((DATA / "tabella-delta").glob("*.parquet"))))
    d.duplicates()
    with pytest.raises(docs.EngineError):
        d.delete_duplicates([0], 0)


def test_languages():
    import re
    import texts
    from pqedit import guide
    js = (ENGINE.parent / "extension.js").read_text("utf-8")
    nls = [json.loads((ENGINE.parent / f"package.nls{x}.json").read_text("utf-8")) for x in ("", ".it", ".es", ".ru")]
    assert all(n.keys() == nls[0].keys() for n in nls)
    for k, v in texts.OWN.items():
        assert len(v) == 4 and len({tuple(sorted(re.findall(r"\{\d\}", x))) for x in v}) == 1, k
    for lang in i18n.LANGUAGES:
        assert f"\n  {lang}: {{ missing:" in js
        assert lang == "it" or all(v in i18n.TABLES[lang] for v in [*texts.SHARED.values(), "Correggi…"]), lang
        i18n.set_language(lang)
        assert texts.strings()["lang"] == lang
        g = docs.Doc("x").guide()
        assert len(g["topics"]) == len(guide.TEXTS) and all(all(x) and "{" + "fix" not in "".join(x) for x in g["topics"])


# ---------------------------------------------------------------- conteggi, colonne di testo, report

MAIL, TOKEN = "laura.bianchi@posta-inventata.org", "ghp_" + "aB3dE5gH7jK9mN1pQ3rS5tU7vW9xY1zA3bC5"


def counts(d):
    return [int(x) for x in d.state()["counts"]]


def make(tmp_path, kind, rows):
    if kind == "jsonl":
        return _lines(tmp_path, rows)
    import pyarrow as pa
    pq.write_table(pa.Table.from_pylist(rows), tmp_path / "r.parquet")
    return docs.open_doc(str(tmp_path / "r.parquet"))


def rows():
    return [{"id": 1, "messages": [U("uno"), A("due")], "nota": None}, {"id": 2, "messages": [U(f"scrivi a {MAIL}"), A()], "nota": f"x\r\n{TOKEN}\r\ny"},
            {"id": 3, "messages": [U("uno"), A("due")], "nota": None}, {"id": 4, "messages": [U("q"), A("")], "nota": ""}, {"id": 5, "messages": [U("z"), A("")], "nota": "k"}]


@pytest.mark.parametrize("kind", ["jsonl", "parquet"])
def test_counts_and_report(tmp_path, kind):
    d = make(tmp_path, kind, rows())
    first = open(d.path, "rb").read()
    assert [(i.row_id, i.code) for i in d.issues()] == [(1, "personal"), (1, "secret"), (2, "duplicate"), (3, "empty"), (4, "empty")]
    assert counts(d) == [5, 0, 0, 0, 5]
    s = d.state()
    assert [k[2] for k in s["kinds"] if k[0] in ("vector", "overlap")] == ["non eseguito"] * 2 and s["kinds"][-1][2] == "3"
    c = d.conversation(1, 2, "secret", "", TOKEN)
    assert c["raw"].count("\r\n") == 2 and c["text"] == f"x\r\n[rimosso]\r\ny" and "rimosso" in c["propose"]
    d.apply(1, 2, text=c["text"].replace("\r\n", "\n"))             # come torna da una textarea
    assert d.original(1, 2) == "x\r\n[rimosso]\r\ny"
    i = pick(d, "personal")
    value = d._value(1, 1)[0]
    d.apply(1, 1, messages=docs.guide.propose(value, "messages", i.code, i.detail, i.find, i.message).value)
    assert "uno" in d.conversation(2, -1, "duplicate")["raw"] and not d.conversation(2, -1, "duplicate")["editable"]
    d.delete(2)
    e = [i for i in d.issues() if i.code == "empty"][1]
    d.ignore(e.row_id, e.col_key, e.kind, e.detail, e.find)
    want = [5, 2, 1, 1, 1]
    assert counts(d) == want
    with pytest.raises(docs.EngineError):
        d.report()
    # interruzione: i problemi corretti prima si contano ancora
    again = docs.open_doc(d.path, json.loads(json.dumps(d.snapshot())))
    assert counts(again) == [5, 2, 1, 0, 2]
    i18n.set_language("en")
    d.language()
    assert counts(d) == want
    i18n.set_language("it")
    d.language()
    d.save()
    page, r = d.report("html", "Prova 1"), d.report("json", "Prova 1")
    assert counts(d) == want and page["name"].endswith("-report.html") and r["name"].endswith("-report.json")
    for piece in (MAIL, "laura", TOKEN, "ghp_", str(tmp_path), "<script", "scrivi a"):
        assert piece not in page["text"] and piece not in r["text"]
    r = json.loads(r["text"])
    assert r["problems"]["total"] == dict(zip(("found", "fixed", "deleted", "ignored", "left"), want)) and r["program"] == "Prova 1"
    ch = r["changes"]
    assert (ch["rows_before"], ch["rows_after"], ch["rows_deleted"], ch["cells_changed"], ch["rows_identical"]) == (5, 4, 1, 2, 3)
    assert ch["cells_changed_without_a_problem"] == 0 and r["duplicates_ignore_columns"] == ["id"]
    assert r["before"]["bytes"] == len(first) == os.path.getsize(d.path + ".bak")
    d.undo()
    assert counts(d) == [5, 2, 0, 1, 2]
    d.recheck()
    assert counts(d) == [5, 2, 0, 0, 3]


def test_nested_text_keeps_its_numbers(tmp_path):
    p = tmp_path / "n.jsonl"
    p.write_text('{"id": 7, "s": {"x": 1.50,  "tag": ["a", "%s"], "y": 1e5}}\n{"id": 8, "s": null}\n' % MAIL, "utf-8")
    d = docs.open_doc(str(p))
    i = d.issues()[0]
    d.apply(0, i.col_key, text=d.conversation(0, i.col_key, i.code, i.detail, i.find)["text"])
    d.save()
    assert p.read_text("utf-8") == '{"id": 7, "s": {"x": 1.50,  "tag": ["a", "[rimosso]"], "y": 1e5}}\n{"id": 8, "s": null}\n' and d.issues() == []


def test_broken_line_fixed_brings_new_fields(tmp_path):
    p = tmp_path / "b.jsonl"
    p.write_text('{"a": "x"}\n\n{"a": "y", "b": "%s"\n{"a": "x"}\n' % MAIL, "utf-8")
    d = docs.open_doc(str(p))
    assert [i.code for i in d.issues()] == ["not_json", "duplicate"] and "riga 1" in d.issues()[1].detail
    d.apply(2, -1, text='{"a": "y", "b": "%s"}' % MAIL)
    d.recheck()
    assert [i.code for i in d.issues()] == ["personal", "duplicate"] and counts(d) == [3, 1, 0, 0, 2]
    d.save()
    r = json.loads(d.report("json")["text"])
    assert r["changes"]["cells_changed"] == 1 and [x["rows"] for x in r["solved"]] == [[3]]


def test_report_of_a_changed_or_read_only_file(tmp_path):
    d = make(tmp_path, "jsonl", rows())
    d.apply(4, 1, messages=[U("z"), A("ok")])
    d.save()
    os.remove(d.path + ".bak")
    assert ".bak" in json.loads(d.report("json")["text"])["changes_missing"]
    os.utime(d.path, (1, 1))
    with pytest.raises(docs.EngineError):
        d.report()
    r = json.loads(docs.open_doc(str(next((DATA / "tabella-delta").glob("*.parquet")))).report("json")["text"])
    assert r["changes"]["cells_changed"] == 0 and r["before"] == r["after"]


def test_report_over_the_protocol(parquet):
    reqs = [{"id": 1, "method": "language", "params": {"language": "ru"}}, {"id": 2, "method": "open", "params": {"path": str(parquet)}},
            {"id": 3, "method": "report", "params": {"format": "html", "program": "P 9"}}]
    r = subprocess.run([sys.executable, str(ENGINE / "server.py")], input="".join(json.dumps(q) + "\n" for q in reqs), capture_output=True, text=True, timeout=60)
    out = {m["id"]: m for m in map(json.loads, r.stdout.splitlines()) if "id" in m}
    assert out[3]["result"]["name"] == "a-report.html" and "P 9" in out[3]["result"]["text"] and "Trovati" not in out[3]["result"]["text"]
