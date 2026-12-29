"""Spiegazioni dei problemi e correzioni proposte."""
import html
import os
import re
import sys
from collections import Counter

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pyarrow as pa  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402
import pytest  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QDialog  # noqa: E402

from pqedit import chatcheck, chatui, core, guide, i18n, ui  # noqa: E402
from pqedit.chatcheck import inspect_chat  # noqa: E402

SRC = os.path.join(os.path.dirname(__file__), "..", "pqedit", "chatcheck.py")
TOKEN = "ghp_" + "a7Kd92LmQx51ZtRb80VnWc36HsYp47JfGe12"


def U(t="domanda"):
    return {"role": "user", "content": t}


def A(t="risposta", **k):
    return {"role": "assistant", "content": t, **k}


def S(t="istruzioni"):
    return {"role": "system", "content": t}


def call(i="c1", name="cerca", args="{}"):
    return {"id": i, "type": "function", "function": {"name": name, "arguments": args}}


def tool(i="c1"):
    return {"role": "tool", "content": "ok", "tool_call_id": i}


CASES = {
    "empty_chat": [], "not_json": "[{", "no_role": [U(), {"role": None, "content": "x"}, A()],
    "unknown_role": [U(), {"role": "assistente", "content": "x"}], "system_late": [U(), S(), A()],
    "two_in_row": [U(), U("altro"), A()], "starts_assistant": [A(), U(), A()], "empty": [U(), A(" ")],
    "no_answer": [U()], "tool_orphan": [U(), tool(), A()],
    "tool_unanswered": [U(), A(None, tool_calls=[call()]), U(), A()],
    "tool_no_name": [U(), A(None, tool_calls=[call(name=None)]), tool(), A()],
    "tool_bad_args": [U(), A(None, tool_calls=[call(args="{")]), tool(), A()],
    "tool_dup_id": [U(), A(None, tool_calls=[call(), call()]), tool(), tool(), A()],
    "secret": [U(), A("usa " + TOKEN)], "personal": [U("scrivi a anna@posta-prova.it"), A()]}


@pytest.fixture(params=list(i18n.LANGUAGES))
def lang(request):
    i18n.set_language(request.param)
    yield request.param
    i18n.set_language("it")


def test_every_issue_has_its_explanation(lang):
    src = open(SRC, encoding="utf-8").read()
    used = set(re.findall(r'add\("\w+", "(\w+)"', src)) | set(re.findall(r'"((?:vector|overlap)_\w+)"', src)) | {"secret", "personal", "duplicate"}
    assert used == set(guide.TEXTS) == set(guide.EXAMPLES) and len(used) == 23
    fields = {f for t in guide.TEXTS.values() for f in re.findall(r"\{(\w+)\}", t["it"][2])}
    assert fields - {"here"} == set(guide._names()) - {"cancel"}      # questi due servono solo nella finestra
    for code, texts in guide.TEXTS.items():
        assert set(texts) == set(i18n.LANGUAGES)
        assert Counter(re.findall(r"\{\w+\}", texts[lang][2])) == Counter(re.findall(r"\{\w+\}", texts["it"][2])), code
        title, why, how = guide.explain(code)
        assert title and why.endswith(".") and how.endswith(".") and "{" not in title + why + how
        assert "✗" in guide.example(code) and "✓" in guide.example(code)
        assert html.escape(why[:20]) in guide.short_html(code) and title.replace("'", "&#x27;") in guide.full_html(code)
    assert len({guide.explain(c)[0] for c in guide.TEXTS}) == 23
    if lang == "ru":
        assert not [c for c in guide.TEXTS if re.search("[àèìòù]", "".join(guide.TEXTS[c]["ru"]))]


@pytest.mark.parametrize("code", CASES)
def test_code_of_each_issue(code):
    assert code in {x[4] for x in inspect_chat(CASES[code])}


FIXABLE = [
    ([U(), {"role": "assistente", "content": "x"}], "unknown_role", 1, 1, "assistant"),
    ([U(), {"role": "Assistant", "content": "x"}], "unknown_role", 1, 1, "assistant"),
    ([{"role": "utente", "content": "x"}, A()], "unknown_role", 0, 0, "user"),
    ([{"role": "пользователь", "content": "x"}, A()], "unknown_role", 0, 0, "user"),
    ([{"from": "human", "value": "a"}, {"from": "asistente", "value": "b"}], "unknown_role", 1, 1, "gpt"),
    ([U(), S(), A()], "system_late", 1, 0, "system"),
    ([S("prima"), U(), A(), S("dopo"), U(), A()], "system_late", 3, 1, "system"),
    ([U(), A(f"usa {TOKEN} e poi {TOKEN}.")], "secret", 1, 1, "[rimosso]"),
    ([U(f"ho {TOKEN}"), A(f"usa {TOKEN}")], "secret", 0, 0, "[rimosso]"),
    ([U("scrivi a anna@posta-prova.it o al +1 202 555 0143"), A()], "personal", 0, 0, "[rimosso]"),
    ([U(), A(None, tool_calls=[call(args='{"a": "anna@posta-prova.it"}')]), tool(), A()], "personal", 1, 1, "[rimosso]")]


@pytest.mark.parametrize("chat, code, was, now, text", FIXABLE)
def test_proposal_solves_only_its_issue(chat, code, was, now, text):
    _, at, detail, find, _ = next(x for x in inspect_chat(chat) if x[4] == code)
    copy = [dict(m) for m in chat]
    p = guide.propose(chat, "", code, detail, find)
    assert at == was and p.index == now and text in str(p.value[now]) and chat == copy
    left = Counter((x[4], x[2], x[3]) for x in inspect_chat(p.value))
    before = Counter((x[4], x[2], x[3]) for x in inspect_chat(chat))
    assert left[code, detail, find] == before[code, detail, find] - 1 and not left - before
    others = [m for i, m in enumerate(chat) if i != was]
    assert [m for i, m in enumerate(p.value) if i != now] == others       # gli altri messaggi restano uguali
    if code == "system_late":
        assert p.value[now] == chat[was]


def test_proposal_acts_on_the_chosen_message():
    chat = [U(f"ho {TOKEN}"), A(f"usa {TOKEN}")]
    _, _, detail, find, code = inspect_chat(chat)[1]
    p = guide.propose(chat, "", code, detail, find, 1)
    assert p.index == 1 and p.value[0] == chat[0] and "[rimosso]" in p.value[1]["content"]


@pytest.mark.parametrize("chat, code", [
    ([U(), {"role": "bot", "content": "x"}], "unknown_role"),                          # non somiglia a nessun ruolo
    ([U(), U("b"), {"role": "assistente", "content": ""}], "two_in_row"),
    ([U(), {"role": "utente", "content": "x"}, A()], "unknown_role"),                  # farebbe comparire due user di seguito
    ([U(), A("-----BEGIN PRIVATE" + " KEY-----\n" + "MIIabc12" * 6 + "\n-----END PRIVATE" + " KEY-----")], "secret"),
    ([U(), A(None, tool_calls=[call(args='{"n": 4012888888881881}')]), tool(), A()], "personal")])
def test_no_proposal_when_in_doubt(chat, code):
    _, _, detail, find, _ = next(x for x in inspect_chat(chat) if x[4] == code)
    assert guide.propose(chat, "", code, detail, find) is None


@pytest.mark.parametrize("code", sorted(set(CASES) - {"unknown_role", "system_late", "secret", "personal", "empty_chat", "not_json"}))
def test_other_issues_have_no_proposal(code):
    for x in inspect_chat(CASES[code]):
        assert guide.propose(CASES[code], "", x[4], x[2], x[3]) is None


@pytest.fixture
def win(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    monkeypatch.setattr(ui.MainWindow, "SETTINGS", ("ParquetEditorTest", "Guide"))
    monkeypatch.setattr(ui.MainWindow, "RECOVERY_DIR", str(tmp_path / "rec"))
    typ = pa.list_(pa.struct([("role", pa.string()), ("content", pa.string())]))
    pq.write_table(pa.table({"messages": pa.array([CASES["unknown_role"], CASES["system_late"], [U(), U(), A()], None], typ),
                             "vec": pa.array([[1.0] * 16] * 3 + [[0.0] * 16], pa.list_(pa.float32()))}), tmp_path / "a.parquet")
    w = ui.MainWindow()
    w.settings.clear()
    w.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
    w.resize(1200, 760)
    w.show()
    w.open_path(str(tmp_path / "a.parquet"), ask=False)
    w.check_chats()
    QApplication.processEvents()
    yield w
    w.undo.setClean()
    w.close()


def test_window_shows_and_applies_the_proposal(win, monkeypatch):
    panel = win.issues
    assert "Perché è un problema" in panel.help.text.text() and "«Correggi»" in panel.help.text.text()
    answer = [QDialog.DialogCode.Rejected]

    def run(d):
        assert isinstance(d, chatui.ConversationDialog)
        assert d.b_propose.isEnabled() and "già qui sotto" in d.propose_note.text()     # gia' applicata: basta OK
        d.accept() if answer[0] else d.reject()
        return answer[0]
    monkeypatch.setattr(QDialog, "exec", run)
    n = len(panel.model.items)
    win.a_fix.trigger()
    assert win.undo.isClean() and len(panel.model.items) == n                # Annulla: niente cambia
    answer[0] = QDialog.DialogCode.Accepted
    win.a_fix.trigger()
    assert len(panel.model.items) == n - 1
    win.a_fix.trigger()                                                       # ora e' scelta la riga 2: system fuori posto
    assert len(panel.model.items) == n - 2
    assert '"system"' in core.format_array(win.store.cell(1, win.store.columns[0]))[0][:12 + 12]
    win.undo.undo()
    win.undo.undo()
    assert len(panel.model.items) == n and win.undo.isClean()


def test_text_editor_shows_the_explanation(win, monkeypatch):
    seen = []
    monkeypatch.setattr(QDialog, "exec", lambda d: seen.append([x.text() for x in d.findChildren(ui.QLabel)]) or 0)
    for it in [i for i in win.issues.model.items if i.code in ("empty_chat", "vector_zero")]:
        win.fix_issue(it)
        assert guide.short_html(it.code, inside=True) in seen[-1]
    assert len(seen) == 2


def test_guide_opens_on_the_chosen_issue(win, monkeypatch):
    seen = []
    monkeypatch.setattr(QDialog, "exec", lambda d: seen.append((d.list.count(), d.codes[d.list.currentRow()], d.body.toPlainText())))
    win.a_guide.trigger()
    win.issues._select(1)
    win.a_guide.trigger()
    assert [s[:2] for s in seen] == [(23, "unknown_role"), (23, "system_late")] and "Esempio" in seen[1][2]
    win.issues.clear()
    win.a_guide.trigger()
    assert seen[-1][1] == "empty_chat"
    assert all(i.code in guide.TEXTS for v in chatcheck.Checker(win.store).run().values() for i in v)


def test_explanation_stands_out(win):
    """Il riquadro ha titolo, icona, testo leggibile grande come l'elenco e il pulsante Correggi accanto."""
    panel, box = win.issues, win.issues.help
    for n, it in enumerate(panel.model.items):
        panel._select(n)
        assert not box.isHidden() and box.title.text() == it.detail and box.title.font().bold()
        assert box.text.text() == guide.short_html(it.code) and box.text.text().count("<br>") == 1
    assert box.isAncestorOf(panel.b_fix) and not box.mark.pixmap().isNull()
    assert box.text.font().pointSizeF() >= panel.table.font().pointSizeF()
    panel.clear()
    assert box.isHidden()


@pytest.mark.parametrize("dark", [True, False])
def test_explanation_colors_are_readable(win, dark):
    import re
    from PySide6.QtGui import QColor, QPalette

    def light(c):
        v = [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in QColor(c).getRgbF()[:3]]
        return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]

    def contrast(a, b):
        a, b = sorted((light(a), light(b)))
        return (b + 0.05) / (a + 0.05)
    app = ui.QApplication.instance()
    old = app.palette()
    try:
        app.setPalette(QPalette(QColor("#202020" if dark else "#f3f3f3")))
        box = win.issues.help
        box._colors()
        css = box.styleSheet()
        back, line = re.search(r"#help_box \{ background: (#\w+); border: 1px solid (#\w+)", css).groups()
        text = re.search(r"QLabel \{ color: (#\w+)", css).group(1)
        assert contrast(back, text) > 7 and contrast(back, line) > 3
        pairs = re.findall(r"#main_button(?::disabled)? \{ background: (#\w+); color: (#\w+)", css)
        assert len(pairs) == 2 and all(contrast(*c) > 4.5 for c in pairs[:1]) and contrast(*pairs[1]) > 3
        assert box._dark is dark
    finally:
        app.setPalette(old)
        win.issues.help._colors()


def test_inside_the_window_the_first_step_is_already_done():
    try:
        for lang in i18n.LANGUAGES:
            i18n.set_language(lang)
            fix = i18n.tr("Correggi…").rstrip("…")
            for code in guide.TEXTS:
                outside, inside = guide.explain(code)[2], guide.explain(code, inside=True)[2]
                assert f"«{fix}»" not in inside and f"“{fix}”" not in inside, (lang, code)
                assert inside[0].isupper() and len(inside) > 20, (lang, code, inside)
                assert fix not in outside or inside != outside, (lang, code)
        i18n.set_language("it")
        assert guide.explain("two_in_row", True)[2].startswith("Togli il messaggio di troppo")
        assert guide.explain("system_late", True)[2].startswith("Premi «Sposta su» finché")
        assert guide.explain("unknown_role", True)[2].startswith("In «Ruolo» scegli")
    finally:
        i18n.set_language("it")


@pytest.mark.parametrize("lang", list(i18n.LANGUAGES))
def test_the_window_names_only_its_own_buttons(lang, monkeypatch):
    """I testi nella finestra citano solo pulsanti e campi che ci sono, oppure dicono di chiuderla prima."""
    app = QApplication.instance() or QApplication([])
    old = i18n.language()
    i18n.set_language(lang)
    qt = ui.qt_translator(app)
    if qt:
        app.installTranslator(qt)
    try:
        value = [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}]
        chat = chatui.ConversationDialog(None, "t", value, None, 0, "", lambda t: None)
        cell = ui.CellDialog(None, core.Column(0, "messages", pa.string(), True), "x")

        def names(d):
            return {w.text().rstrip("…:") for kind in (ui.QPushButton, ui.QLabel) for w in d.findChildren(kind)}
        cancel = guide.CANCEL[lang]
        assert cancel in names(chat) and cancel in names(cell)          # si chiama davvero cosi', nella lingua in uso
        row, ignore = i18n.tr("Elimina la riga"), i18n.tr("Ignora")
        assert {row, ignore}.isdisjoint(names(chat) | names(cell))
        seen = 0
        for code in guide.TEXTS:
            if code.startswith("overlap"):          # si risolve solo dall'elenco: la finestra non si apre
                continue
            text = guide.explain(code, inside=True)[2]
            here = names(cell if code.startswith("vector") or code in ("empty_chat", "not_json") else chat)
            quoted = re.findall("[«“](.+?)[»”]", text)
            for n, q in enumerate(quoted):
                if q in (row, ignore):
                    assert n and quoted[n - 1] == cancel, (code, text)
                    seen += 1
                else:
                    assert q in here or q == i18n.tr("[rimosso]"), (code, q)
            outside = guide.explain(code)[2]
            assert f"«{cancel}»" not in outside and f"“{cancel}”" not in outside and "{" not in text + outside
        assert seen > 8
    finally:
        if qt:
            app.removeTranslator(qt)
        i18n.set_language(old)
