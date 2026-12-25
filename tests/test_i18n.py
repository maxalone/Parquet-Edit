"""Traduzioni complete e formati di date e numeri secondo la lingua."""
import ast
import datetime as dt
import os
import re
import string
import sys
import tempfile

import pyarrow as pa
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
from PySide6.QtCore import QSettings, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication, QCheckBox, QLabel, QMessageBox, QPushButton  # noqa: E402

from pqedit import core, csvimport, i18n, ui  # noqa: E402
from pqedit.core import Formats, ParseError, parse_column, parse_value  # noqa: E402


@pytest.fixture
def english():
    i18n.set_language("en")
    core.set_formats("", False)
    yield
    i18n.set_language("it")
    core.set_formats("dmy", True)


@pytest.fixture(params=["es", "ru"])
def other(request):
    """Spagnolo e russo con i formati dell'avvio."""
    use(request.param)
    yield request.param
    use("it")


def use(lang, system=None, decimal=None):
    s = QSettings(os.path.join(tempfile.mkdtemp(), "x.ini"), QSettings.Format.IniFormat)
    s.setValue("language", lang)
    ui.setup_language(s, [system or lang], decimal)


def fields(s):
    return sorted(f for _, f, _, _ in string.Formatter().parse(s) if f is not None)


def test_every_text_is_translated():
    used = set()
    for mod in ("core", "csvimport", "ui", "extras", "jsonl", "quality", "safety", "recovery", "fmt",
                "chatcheck", "chatui", "guide"):
        for n in ast.walk(ast.parse(open(os.path.join(ROOT, "pqedit", mod + ".py"), encoding="utf-8").read())):
            if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "tr" and isinstance(n.args[0], ast.Constant):
                key = n.args[0].value
                used.add(key)
                assert key in i18n.EN, f"{mod}:{n.lineno} senza traduzione: {key!r}"
                if len(n.args) > 1:
                    want = [str(i) for i in range(len(n.args) - 1)]
                    assert fields(key) == want, key
                    for lang, table in i18n.TABLES.items():
                        assert fields(table[key]) == want, (lang, key)
    used |= {label for _, label in core.FILTER_OPS} | {label for label, _ in ui.TYPE_CHOICES}
    used |= {label for label, _ in ui.CsvImportDialog.ENCODINGS + ui.CsvImportDialog.DELIMS}
    used |= {"Righe", "Valori distinti", "Minimo", "Massimo", "Media", "Somma", "byte"}
    assert set(i18n.EN) <= used, set(i18n.EN) - used
    assert set(i18n.ES) == set(i18n.EN)
    assert set(i18n.RU) == set(i18n.EN) | {"KB", "MB", "GB", "TB"}


SAME = {        # parole identiche in italiano e in spagnolo, o testi fatti solo di segnaposto
    "es": {"booleano", "binario", "lista (JSON)", "solo NULL", "contiene", "Booleano (bool)", "Binario (binary)",
           "Tipo: <code>{0}</code> — {1}", "Formato: {0}", "Tipo:", "no", "Tipo", "UTF-8 con BOM", "Filtro:", "&Filtro…",
           "-copia", "Norma"},
    "ru": set(),
}


@pytest.mark.parametrize("lang", ["es", "ru"])
def test_translations_are_not_left_in_italian(lang):
    table = i18n.TABLES[lang]
    same = {k for k, v in table.items() if k == v} - {"«{0}»", "«{0}» → {1}, {2}{3}", "«{0}»: {1}"}
    assert same == SAME[lang]
    for k, v in table.items():
        assert (k[0].isspace(), k[-1].isspace()) == (v[0].isspace(), v[-1].isspace()), k
        for part in ("NULL", "<b>", "</p>", "<br>", "(*)", "\n"):
            assert k.count(part) == v.count(part) or k.startswith("I valori vengono"), (k, part)
        assert len(re.findall("&(?!nbsp)", k)) == len(re.findall("&(?!nbsp)", v)), k
        if lang == "ru" and not k.startswith("Ctrl+Invio") and re.search("[a-zàèìòù]{4}", re.sub(r"<[^>]+>|\{.*?\}|[A-Za-z]+\(?\d+|\(\w+.*?\)|\*?\.\w+", "", k)):
            assert re.search("[а-яё]", v, re.I), k


def test_missing_text_falls_back_to_english(monkeypatch):
    monkeypatch.delitem(i18n.RU, "Chiudi")
    i18n.set_language("ru")
    try:
        assert i18n.tr("Chiudi") == "Close"
    finally:
        i18n.set_language("it")


def test_language_choice():
    pick = i18n.pick_language
    assert pick("auto", ["it-IT", "en-US"]) == "it" and pick("auto", ["it_CH"]) == "it"
    assert pick("auto", ["en-US", "it-IT"]) == "en" and pick("auto", ["de-DE"]) == "en" and pick("auto", []) == "en"
    assert pick("it", ["en-US"]) == "it" and pick("en", ["it-IT"]) == "en"
    assert pick("auto", ["es-MX", "en-US"]) == "es" and pick("auto", ["ru-RU"]) == "ru" and pick("ru", ["it-IT"]) == "ru"
    assert pick("auto", ["en-US", "ru-RU"]) == "en" and pick("auto", ["uk-UA", "ru-RU"]) == "en"


@pytest.mark.parametrize("lang,system,decimal,want,number,size", [
    ("it", "it-IT", ",", Formats("dmy", True), "1.234,5", "1,5 KB"),
    ("en", "en-US", ".", Formats("", False), "1,234.5", "1.5 KB"),
    ("ru", "ru-RU", ",", Formats("dmy", True, True), "1\u00a0234,5", "1,5 КБ"),
    ("es", "es-ES", ",", Formats("dmy", True), "1.234,5", "1,5 KB"),
    ("es", "es-MX", ".", Formats("dmy", False), "1,234.5", "1.5 KB"),
    ("es", "es_US", ".", Formats("", False), "1,234.5", "1.5 KB"),
    ("es", "es-PR", ".", Formats("", False), "1,234.5", "1.5 KB"),
    ("es", "it-IT", ".", Formats("dmy", True), "1.234,5", "1,5 KB"),       # sistema non spagnolo: virgola
])
def test_formats_by_country(lang, system, decimal, want, number, size):
    """Quello che l'app mostra deve essere riletto con lo stesso valore, o rifiutato: mai un altro numero."""
    use(lang, system, decimal)
    try:
        assert core.FORMATS == want
        assert ui.fmt_num(1234.5) == number and ui.fmt_bytes(1536) == size
        for text, t in ((number, pa.float64()), (number, pa.decimal128(10, 2)), (ui.fmt_int(1234), pa.int64())):
            for read in (lambda: parse_value(text, t)[0].as_py(), lambda: parse_column([text], t)[0][0].as_py()):
                try:
                    got = read()
                except (ParseError, TypeError):
                    continue        # rifiutato, come gia' accade in italiano per 1.234,5
                assert float(got) in (1234.5, 1234.0) or (text, want.decimal_comma) == ("1.234", True), (text, got)
        comma = parse_column(["1,234"], pa.float64())[0].to_pylist()
        assert comma == [1.234 if want.decimal_comma else 1234.0]
        assert parse_value("1,234", pa.float64())[0].as_py() == comma[0]
        assert ("3,14" in core.type_example(pa.float64())) == want.decimal_comma
    finally:
        use("it")


def test_russian_numbers():
    use("ru")
    try:
        for sp in (" ", "\u00a0", "\u202f"):
            assert parse_value(f"1{sp}234{sp}567,5", pa.float64())[0].as_py() == 1234567.5
            assert parse_value(f"-1{sp}234", pa.int64())[0].as_py() == -1234
            assert parse_column([f"1{sp}234,5", "2,5", "3.5"], pa.float64())[0].to_pylist() == [1234.5, 2.5, 3.5]
            assert parse_column([f"1{sp}234", "7"], pa.int32())[0].to_pylist() == [1234, 7]
        for bad in ("12 34", "1 2345", "055 123 456", "1 234 56", "1 234,5,6"):
            for t in (pa.int64(), pa.float64()):
                with pytest.raises(ParseError):
                    parse_value(bad, t)
                assert parse_column([bad], t)[1]
        assert parse_value("31.12.2024", pa.date32())[0].as_py() == dt.date(2024, 12, 31)
        assert parse_value("03/04/2026", pa.date32())[0].as_py() == dt.date(2026, 4, 3)
    finally:
        use("it")
    with pytest.raises(ParseError):
        parse_value("1 234", pa.float64())          # in italiano resta un errore


def test_yes_and_no_in_every_language():
    words = {"sí": True, "Да": True, "ИСТИНА": True, "verdadero": True, "нет": False, "ЛОЖЬ": False, "no": False}
    assert [parse_value(w, pa.bool_())[0].as_py() for w in words] == list(words.values())
    assert parse_column(list(words), pa.bool_())[0].to_pylist() == list(words.values())
    assert csvimport.infer_type(pa.array(["да", "нет"]), True) == pa.bool_()
    out, err, _ = csvimport.convert(pa.array(list(words)), pa.bool_(), csvimport.CsvOptions())
    assert out.to_pylist() == list(words.values()) and not err


@pytest.mark.parametrize("order,text,expected", [
    ("dmy", "03/04/2026", (2026, 4, 3)), ("mdy", "03/04/2026", (2026, 3, 4)), ("", "03/04/2026", None),
    ("", "31/12/2026", (2026, 12, 31)), ("", "12/31/2026", (2026, 12, 31)), ("", "5/5/2026", (2026, 5, 5)),
    ("mdy", "3/4/2026", (2026, 3, 4)), ("dmy", "12/31/2026", None), ("mdy", "31/12/2026", None),
    ("mdy", "03.04.2026", (2026, 4, 3)), ("", "3.4.2026", (2026, 4, 3)), ("", "2026-04-03", (2026, 4, 3)),
])
def test_date_order_same_result_everywhere(order, text, expected):
    """Cella, colonna, timestamp e CSV devono leggere la stessa data nello stesso modo, o rifiutarla."""
    want = dt.date(*expected) if expected else None
    fmt = Formats(order, False)
    core.set_formats(order, False)
    try:
        for t, conv in ((pa.date32(), lambda v: v), (pa.timestamp("us"), lambda v: v.date())):
            if want:
                assert conv(parse_value(text, t, fmt=fmt)[0].as_py()) == want
                arr, err = parse_column(["2026-01-01", text], t)
                assert not err and conv(arr[1].as_py()) == want
            else:
                with pytest.raises(ParseError):
                    parse_value(text, t, fmt=fmt)
                assert parse_column(["2026-01-01", text], t)[1]
        arr, err, _ = csvimport.convert(pa.array([text]), pa.date32(), csvimport.CsvOptions(date_order=order))
        assert (arr[0].as_py() == want and not err) if want else err
    finally:
        core.set_formats("dmy", True)


def test_ambiguous_date_message(english):
    with pytest.raises(ParseError, match="ambiguous"):
        parse_value("03/04/2026 10:30", pa.timestamp("us"))


def test_english_numbers(english):
    assert parse_value("1,234.5", pa.float64())[0].as_py() == 1234.5
    assert parse_value("1,234", pa.int64())[0].as_py() == 1234
    assert parse_column(["1,234", "2.5"], pa.float64())[0].to_pylist() == [1234.0, 2.5]
    for t in (pa.float64(), pa.decimal128(10, 2)):
        with pytest.raises(ParseError, match="Example"):
            parse_value("3,14", t)
    assert parse_column(["3,14"], pa.float64())[1]
    assert ui.fmt_num(1234.5) == "1,234.5" and ui.fmt_bytes(1536) == "1.5 KB"


def csv_file(tmp_path, body):
    p = tmp_path / "d.csv"
    p.write_text("id,day\n" + body, encoding="utf-8")
    return str(p)


def test_csv_date_order_detection(tmp_path, english):
    assert csvimport.sniff(csv_file(tmp_path, "1,03/04/2026\n2,04/25/2026\n")).date_order == "mdy"
    assert csvimport.sniff(csv_file(tmp_path, "1,03/04/2026\n2,25/04/2026\n")).date_order == "dmy"
    p = csv_file(tmp_path, "1,03/04/2026\n2,05/06/2026\n")
    opts = csvimport.sniff(p)
    pv = csvimport.preview(p, opts)
    assert opts.date_order == "" and pv.types[1] == pa.string() and pv.ambiguous_dates     # mai indovinate
    opts.date_order = "mdy"
    assert csvimport.preview(p, opts).types[1] == pa.date32()


def test_csv_wrong_order_is_reported_not_mixed(tmp_path):
    """Con mese/giorno scelto, 25/04 non deve essere accettato in silenzio come giorno/mese."""
    p = csv_file(tmp_path, "1,03/04/2026\n2,25/04/2026\n")
    opts = csvimport.sniff(p)
    opts.date_order = "mdy"
    with pytest.raises(core.EditorError, match="riga 3"):
        csvimport.import_csv(p, opts, ["id", "day"], [csvimport.ColumnSpec(1, "day", pa.date32())])


def test_settings(tmp_path):
    s = QSettings(str(tmp_path / "x.ini"), QSettings.Format.IniFormat)
    try:
        ui.setup_language(s, ["en-US"])
        assert i18n.language() == "en" and core.FORMATS == Formats("", False)
        s.setValue("date_order", "mdy")
        ui.setup_language(s, ["it-IT"])
        assert i18n.language() == "it" and core.FORMATS == Formats("mdy", True)
        s.setValue("language", "en")
        ui.setup_language(s, ["it-IT"])
        assert i18n.language() == "en"
    finally:
        i18n.set_language("it")
        core.set_formats("dmy", True)


ITALIAN = re.compile(r"\b(riga|righe|colonn\w+|salva\w*|apri|annulla|celle|filtr[ao]|modific\w+|nuov[oa]|"
                     r"valor[ei]|chiudi|tipo|nome|della|delle|degli|sono|con|è)\b", re.I)


def texts(w):
    for x in w.findChildren(QLabel) + w.findChildren(QPushButton) + w.findChildren(QCheckBox):
        yield x.text()
        yield x.toolTip()


SPANISH_TOO = {"tipo", "con", "filtro", "modificada"}      # parole anche spagnole


def test_english_window_has_no_italian(tmp_path, monkeypatch, english):
    seen = window_texts(tmp_path, monkeypatch)
    bad = [s for s in seen if ITALIAN.search(re.sub(r"<[^>]+>|&", "", s))]
    assert len(seen) > 150 and not bad, bad


def test_other_windows_have_no_italian(tmp_path, monkeypatch, other):
    seen = window_texts(tmp_path, monkeypatch)
    allowed = SPANISH_TOO if other == "es" else set()
    bad = [s for s in seen if {m.group().lower() for m in ITALIAN.finditer(re.sub(r"<[^>]+>|&", "", s))} - allowed]
    english = [s for s in seen if re.search(r"\b(the|row|rows|column|save|open|file is)\b", re.sub("<[^>]+>|&", "", s), re.I)]
    assert len(seen) > 150 and not bad and not english, (bad, english)


def test_menu_accelerators_are_unique(tmp_path, monkeypatch, other):
    """Nello stesso menu due lettere sottolineate uguali non funzionerebbero."""
    _app = QApplication.instance() or QApplication([])  # noqa: F841
    monkeypatch.setattr(ui.MainWindow, "SETTINGS", ("ParquetEditorTest", "ParquetEditorTest"))
    monkeypatch.setattr(ui.MainWindow, "RECOVERY_DIR", str(tmp_path / "rec"))
    w = ui.MainWindow()
    for m in [w.menuBar(), *(a.menu() for a in w.menuBar().actions())]:
        keys = [k.group(1).lower() for a in m.actions() if (k := re.search("&([^&])", a.text()))]
        assert len(keys) == len(set(keys)) and len(keys) >= 2, [a.text() for a in m.actions()]
    w.close()


def test_save_question_is_clear_in_russian(monkeypatch):
    """Sì al salvataggio, no, annulla: i tre pulsanti devono dire che cosa succede alle modifiche."""
    _app = QApplication.instance() or QApplication([])  # noqa: F841
    seen = []

    def fake(box):
        sb = QMessageBox.StandardButton
        seen.append(box.button(sb.Discard).text())
        assert box.defaultButton() is box.button(sb.Save)
        return int(sb.Discard.value)
    monkeypatch.setattr(QMessageBox, "exec", fake)
    i18n.set_language("ru")
    try:
        assert ui.ask_save(None, "?") == QMessageBox.StandardButton.Discard and seen == ["Не сохранять"]
    finally:
        i18n.set_language("it")


def test_qt_buttons_are_translated(other):
    _app = QApplication.instance() or QApplication([])  # noqa: F841
    t = ui.qt_translator()
    assert t.translate("QPlatformTheme", "Cancel") == {"es": "Cancelar", "ru": "Отмена"}[other]


def window_texts(tmp_path, monkeypatch):
    from tests.test_core import sample_table
    import pyarrow.parquet as pq
    _app = QApplication.instance() or QApplication([])  # noqa: F841
    monkeypatch.setattr(ui.MainWindow, "SETTINGS", ("ParquetEditorTest", "ParquetEditorTest"))
    monkeypatch.setattr(ui.MainWindow, "RECOVERY_DIR", str(tmp_path / "rec"))
    shown = []
    for m in ("information", "about"):
        monkeypatch.setattr(QMessageBox, m, lambda *a, **k: shown.append(a[-1]))
    t = sample_table()
    names = [f"c{i}" for i in range(t.num_columns)]
    p = str(tmp_path / "x.parquet")
    pq.write_table(t.rename_columns(names), p)
    w = ui.MainWindow()
    w.open_path(p, ask=False)
    w.show_shortcuts()
    w.about()
    seen = list(shown)
    for a in w.findChildren(ui.QAction):
        seen += [a.text(), a.toolTip(), a.statusTip()]
    seen += list(texts(w))
    for i in range(w.model.columnCount()):
        seen.append(w.model.headerData(i, Qt.Orientation.Horizontal, Qt.ItemDataRole.ToolTipRole))
    csv = csv_file(tmp_path, "1,03/04/2026\n")
    for d in (ui.InfoDialog(w, w.store, p), ui.CsvImportDialog(w, csv, w.store), ui.AddColumnDialog(w, w.store),
              ui.CellDialog(w, w.store.columns[16], '{"a": 1}'), w.find_dialog, w.panel,
              w.banner, ui.QualityDialog(w, w.store, w.run_task), w.issues,
              ui.ConversationDialog(w, "", [{"role": "user", "content": "x"}], None, 0, "", None)):
        seen += [d.windowTitle(), *texts(d)]
    w.close()
    return [s.replace("Lingua / Language", "").replace("Italiano", "") for s in seen if s]
