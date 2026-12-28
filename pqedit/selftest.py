"""Autodiagnosi dell'eseguibile: ParquetEditor.exe --selftest

Apre un file di prova, modifica, salva e rilegge usando la stessa interfaccia
(in modalita' offscreen). Scrive l'esito in %TEMP%\\parquet-editor-selftest.log
e termina con codice 0 se tutto e' andato bene.
"""
import datetime as dt
import decimal
import os
import sys
import tempfile
import traceback


def run() -> int:
    # offscreen; se il plugin manca nel pacchetto, ripiega sulla piattaforma nativa
    os.environ["QT_QPA_PLATFORM"] = "offscreen;windows" if os.name == "nt" else "offscreen"
    log_path = os.path.join(tempfile.gettempdir(), "parquet-editor-selftest.log")
    lines = []
    try:
        import pyarrow as pa
        import pyarrow.parquet as pq
        from PySide6.QtCore import Qt, qVersion
        from PySide6.QtWidgets import QApplication
        from . import ui

        _app = QApplication.instance() or QApplication([sys.argv[0]])  # noqa: F841
        d = tempfile.mkdtemp(prefix="pqedit-")
        src = os.path.join(d, "prova.parquet")
        t = pa.table({
            "id": pa.array([1, 2, 3], pa.int64()),
            "nome": ["Anna", None, "Luca"],
            "importo": pa.array([decimal.Decimal("1.50"), None, decimal.Decimal("3.25")], pa.decimal128(10, 2)),
            "quando": pa.array([1_700_000_000_123_456_789] * 3, pa.timestamp("ns", tz="Europe/Rome")),
            "giorno": [dt.date(2024, 1, 1)] * 3,
            "dati": pa.array([{"a": 1}, None, {"a": 3}], pa.struct([("a", pa.int32())])),
        })
        pq.write_table(t, src, compression="zstd")
        ui.MainWindow.SETTINGS = ("ParquetEditorSelftest", "ParquetEditorSelftest")
        ui.MainWindow.RECOVERY_DIR = os.path.join(d, "recovery")
        w = ui.MainWindow()
        w.open_path(src, ask=False)
        m = w.model
        assert m.rowCount() == 3, "righe"
        assert m.data(m.index(0, 3), Qt.ItemDataRole.DisplayRole).endswith("+0100"), "fuso orario"
        assert m.setData(m.index(1, 1), "Mario"), "modifica testo"
        assert m.setData(m.index(1, 2), "2,75"), "modifica decimale"
        assert m.setData(m.index(1, 4), "31/12/2024"), "modifica data"
        w.view.selectRow(2)
        w.delete_rows()
        assert w._save_to(src), "salvataggio"
        back = pq.read_table(src)
        assert back.num_rows == 2
        assert back.column("nome").to_pylist() == ["Anna", "Mario"]
        assert str(back.column("importo")[1].as_py()) == "2.75"
        assert back.column("giorno")[1].as_py() == dt.date(2024, 12, 31)
        assert os.path.exists(src + ".bak"), "backup"
        # importazione CSV in stile Excel italiano
        from . import csvimport
        csv_path = os.path.join(d, "prova.csv")
        with open(csv_path, "wb") as f:
            f.write("sep=;\r\nCAP;Importo;Data\r\n00144;1.234,56;31/12/2024\r\n".encode("cp1252"))
        opts = csvimport.sniff(csv_path)
        pv = csvimport.preview(csv_path, opts)
        specs = [csvimport.ColumnSpec(i, n, t) for i, (n, t) in enumerate(zip(pv.names, pv.types))]
        tbl, _ = csvimport.import_csv(csv_path, opts, pv.names, specs)
        assert tbl.to_pylist() == [{"CAP": "00144", "Importo": 1234.56, "Data": dt.date(2024, 12, 31)}], "import CSV"
        # JSONL andata e ritorno
        from . import jsonl
        js = os.path.join(d, "prova.jsonl")
        assert jsonl.export(w.store, js).rows == 2, "export JSONL"
        assert jsonl.import_new(js)[0].column("nome").to_pylist() == ["Anna", "Mario"], "import JSONL"
        with open(js, "ab") as f:
            f.write(b'{"rotta": ')
        with open(js, "rb") as f:
            before = f.read()
        jsonl.save(jsonl.load(js)[0], js)
        with open(js, "rb") as f:
            assert f.read() == before, "salvataggio JSONL"
        # conversazioni ed embedding
        from . import chatcheck, core as c
        chat = [{"role": "user", "content": "ciao"}, {"role": "assistant", "content": ""}]
        found = chatcheck.Checker(c.DataStore.from_table(pa.table({"m": [chat], "e": [[0.0] * 16]}))).run()
        assert sorted(i.kind for v in found.values() for i in v) == ["empty", "vector"], "controllo conversazioni"
        # copia di recupero
        w.recovery.snapshot(w.store, src, None)
        w.recovery.wait()
        assert not w.recovery.error, w.recovery.error
        w.recovery.clear()
        w.undo.setClean()
        w.close()
        w.settings.clear()
        # stessa finestra nelle altre lingue, con i pulsanti di Qt tradotti e un CSV dell'Excel russo
        from . import core, i18n
        for lang, save in (("en", "&Save"), ("es", "&Guardar"), ("ru", "&Сохранить")):
            i18n.set_language(lang)
            w = ui.MainWindow()
            assert w.a_save.text() == save, lang
            assert lang == "en" or ui.qt_translator(), f"traduzioni di Qt: {lang}"
            w.close()
            w.settings.clear()
        core.set_formats("dmy", True, True)
        with open(csv_path, "wb") as f:
            f.write("Товар;Цена;Дата\r\nЧай зелёный;1\u00a0234,56;31.12.2024\r\n".encode("cp1251"))
        opts = csvimport.sniff(csv_path)
        pv = csvimport.preview(csv_path, opts)
        specs = [csvimport.ColumnSpec(i, n, t) for i, (n, t) in enumerate(zip(pv.names, pv.types))]
        tbl, _ = csvimport.import_csv(csv_path, opts, pv.names, specs)
        assert tbl.to_pylist() == [{"Товар": "Чай зелёный", "Цена": 1234.56, "Дата": dt.date(2024, 12, 31)}], "CSV russo"
        core.set_formats("dmy", True)
        i18n.set_language("it")
        lines.append(f"OK - pyarrow {pa.__version__}, Qt {qVersion()}")
        code = 0
    except Exception:
        lines.append("ERRORE\n" + traceback.format_exc())
        code = 1
    try:
        with open(log_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    except OSError:         # es. creato da un altro utente in /tmp
        pass
    print("\n".join(lines))
    return code
