import datetime as dt
import decimal
import os
import sys

import numpy as np
import pyarrow as pa
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pqedit import core, i18n  # noqa: E402
from pqedit import csvimport as ci  # noqa: E402
from pqedit.core import EditorError  # noqa: E402

EXCEL_IT = (
    "sep=;\r\n"
    "Codice;Città;Prov;CAP;Importo;Data ordine;Pagato;Quantità;Note\r\n"
    "A1;Roma;RM;00144;1.234,56;31/12/2024;Sì;1.500;\r\n"
    "A2;Napoli;NA;80100;12,5;01/02/2025;no;7;\"riga 1\r\nriga 2\"\r\n"
    "A3;L'Aquila;AQ;67100;-;5/3/2025;sì;N/D;ok\r\n"
)


def write(tmp_path, name, text, enc):
    p = tmp_path / name
    p.write_bytes(text.encode(enc))
    return str(p)


def full_import(path, opts=None, types=None):
    opts = opts or ci.sniff(path)
    pv = ci.preview(path, opts)
    specs = [ci.ColumnSpec(i, n, (types or {}).get(n, t)) for i, (n, t) in enumerate(zip(pv.names, pv.types))]
    return pv, *ci.import_csv(path, opts, pv.names, specs)


def test_excel_italiano_cp1252(tmp_path):
    p = write(tmp_path, "ordini.csv", EXCEL_IT, "cp1252")
    opts = ci.sniff(p)
    assert (opts.encoding, opts.delimiter, opts.skip_lines, opts.header, opts.decimal_comma) == ("cp1252", ";", 1, True, True)
    pv, t, rep = full_import(p, opts)
    types = dict(zip(pv.names, map(str, pv.types)))
    assert types == {"Codice": "string", "Città": "string", "Prov": "string", "CAP": "string", "Importo": "double",
                     "Data ordine": "date32[day]", "Pagato": "bool", "Quantità": "int64", "Note": "string"}
    d = t.to_pydict()
    assert d["CAP"] == ["00144", "80100", "67100"]                  # zeri iniziali conservati
    assert d["Prov"] == ["RM", "NA", "AQ"]                          # NA (Napoli) resta testo
    assert d["Importo"] == [1234.56, 12.5, None]                    # migliaia + virgola, "-" = NULL
    assert d["Data ordine"] == [dt.date(2024, 12, 31), dt.date(2025, 2, 1), dt.date(2025, 3, 5)]
    assert d["Pagato"] == [True, False, True]
    assert d["Quantità"] == [1500, 7, None]
    assert d["Note"] == [None, "riga 1\r\nriga 2", "ok"]
    assert rep.rows == 3 and not rep.notes()


def test_utf8_bom_iso(tmp_path):
    text = "id,quando,valore,flag\n1,2024-01-02T10:30:00Z,3.5,true\n2,2024-01-03T11:00:00Z,1e3,false\n"
    p = write(tmp_path, "x.csv", "\ufeff" + text, "utf-8")
    opts = ci.sniff(p)
    assert opts.encoding == "utf-8-sig" and opts.delimiter == "," and not opts.decimal_comma
    pv, t, _ = full_import(p, opts)
    assert pv.names[0] == "id"
    assert str(t.schema.field("quando").type) == "timestamp[us, tz=UTC]"
    assert t.column("valore").to_pylist() == [3.5, 1000.0]


def test_utf16_tab_excel_unicode(tmp_path):
    p = write(tmp_path, "u.txt", "nome\tetà\nZoë\t30\nÆsir\t41\n", "utf-16")
    opts = ci.sniff(p)
    assert opts.encoding == "utf-16" and opts.delimiter == "\t"
    _, t, _ = full_import(p, opts)
    assert t.to_pydict() == {"nome": ["Zoë", "Æsir"], "età": [30, 41]}


def test_no_header_and_duplicate_names(tmp_path):
    p = write(tmp_path, "n.csv", "1,2,3\n4,5,6\n", "utf-8")
    opts = ci.sniff(p)
    assert not opts.header
    pv, t, _ = full_import(p, opts)
    assert pv.names == ["colonna_1", "colonna_2", "colonna_3"] and t.num_rows == 2
    assert ci.unique_names(["a", "a", "", "a"], 5) == ["a", "a_2", "colonna_3", "a_3", "colonna_5"]


def test_ragged_rows_reported(tmp_path):
    p = write(tmp_path, "r.csv", "a,b,c\n1,2,3\n4,5\n6,7,8,9\n", "utf-8")
    pv, t, rep = full_import(p)
    # il campo in più diventa una colonna visibile nell'anteprima (deselezionabile)
    assert pv.names == ["a", "b", "c", "colonna_4"]
    assert t.column("c").to_pylist() == [3, None, 8] and t.column("colonna_4").to_pylist() == [None, None, 9]
    assert rep.short_rows == 2 and len(rep.notes()) == 1
    # campi oltre il campione: segnalati e ignorati
    opts = ci.sniff(p)
    t2, rep2 = ci.import_csv(p, opts, ["a", "b", "c"], [ci.ColumnSpec(0, "a", pa.int64())])
    assert t2.column("a").to_pylist() == [1, 4, 6] and rep2.long_rows == [4] and rep2.short_rows == 1


def test_invalid_values_stop_or_null(tmp_path):
    p = write(tmp_path, "v.csv", "id,prezzo\n1,10\n2,dieci\n3,30\n", "utf-8")
    opts = ci.sniff(p)
    pv = ci.preview(p, opts)
    specs = [ci.ColumnSpec(0, "id", pa.int64()), ci.ColumnSpec(1, "prezzo", pa.int64())]
    with pytest.raises(EditorError) as e:
        ci.import_csv(p, opts, pv.names, specs)
    assert "riga 3" in str(e.value) and "dieci" in str(e.value)
    opts.invalid_to_null = True
    t, rep = ci.import_csv(p, opts, pv.names, specs)
    assert t.column("prezzo").to_pylist() == [10, None, 30] and rep.nullified == {"prezzo": 1}
    # colonna obbligatoria con valore mancante
    p2 = write(tmp_path, "w.csv", "id\n1\n\n3\n", "utf-8")
    p2 = write(tmp_path, "w.csv", "id,x\n1,a\n,b\n", "utf-8")
    opts2 = ci.sniff(p2)
    with pytest.raises(EditorError) as e:
        ci.import_csv(p2, opts2, ["id", "x"], [ci.ColumnSpec(0, "id", pa.int64(), nullable=False)])
    assert "obbligatoria" in str(e.value)


def test_user_chosen_types(tmp_path):
    p = write(tmp_path, "d.csv", "importo;ora;fuso\n12,30;10:15;2024-07-01 10:00\n0,05;23:59:59;2024-12-01 10:00\n", "utf-8")
    opts = ci.sniff(p)
    pv = ci.preview(p, opts)
    assert str(pv.types[1]) == "time64[us]"
    specs = [ci.ColumnSpec(0, "importo", pa.decimal128(10, 2)), ci.ColumnSpec(1, "ora", pa.time64("us")),
             ci.ColumnSpec(2, "fuso", pa.timestamp("us", tz="Europe/Rome"))]
    t, _ = ci.import_csv(p, opts, pv.names, specs)
    assert t.column("importo").to_pylist() == [decimal.Decimal("12.30"), decimal.Decimal("0.05")]
    assert t.column("ora").to_pylist()[0] == dt.time(10, 15)
    assert t.column("fuso").cast(pa.int64()).to_pylist()[0] == 1719820800000000   # 08:00 UTC (ora legale)


def test_large_csv_speed(tmp_path):
    import time
    n = 1_000_000
    p = tmp_path / "big.csv"
    rng = np.random.default_rng(0)
    with open(p, "w", encoding="utf-8") as f:
        f.write("id;citta;valore;giorno\n")
        vals = rng.normal(100, 10, n)
        for i in range(n):
            f.write(f"{i};C{i % 50};{vals[i]:.2f}".replace(".", ",") + f";{1 + i % 28:02d}/03/2025\n")
    t0 = time.perf_counter()
    pv, t, rep = full_import(str(p))
    took = time.perf_counter() - t0
    assert t.num_rows == n and str(t.schema.field("valore").type) == "double"
    assert str(t.schema.field("giorno").type) == "date32[day]"
    assert took < 15, took


def test_first_accent_far_into_file(tmp_path):
    body = "id;nome\n" + "".join(f"{i};abc\n" for i in range(100_000)) + "7;Libertà\n"
    p = write(tmp_path, "far.csv", body, "cp1252")
    assert ci.sniff(p).encoding == "cp1252"
    _, t, _ = full_import(p)
    assert t.column("nome")[-1].as_py() == "Libertà"
    assert ci.sniff(write(tmp_path, "u8.csv", body, "utf-8")).encoding == "utf-8"
    opts = ci.sniff(p)
    opts.encoding = "utf-8"
    with pytest.raises(EditorError, match="codifica"):
        ci.import_csv(p, opts, ["id", "nome"], [ci.ColumnSpec(1, "nome", pa.string())])


def test_late_leading_zeros_reported(tmp_path):
    p = write(tmp_path, "z.csv", "cap;x\n" + "20100;a\n" * 6000 + "00144;b\n", "utf-8")
    _, _, rep = full_import(p)
    assert rep.lost_zeros == {"cap": 1} and "zeri iniziali" in rep.notes()[0]


# ------------------------------------------------------------------ CSV russi e occidentali

EXCEL_RU = ("Код;Товар;Цена;Количество;Дата;В наличии\r\n"
            "00144;Чай зелёный;1\u00a0234,56;1\u00a0500;31.12.2024;ИСТИНА\r\n"
            "00145;Кофе «Арабика» №1;89,90;20;01.02.2025;ЛОЖЬ\r\n")


@pytest.fixture
def russian():
    i18n.set_language("ru")
    core.set_formats("dmy", True, True)
    yield
    i18n.set_language("it")
    core.set_formats("dmy", True)


def load(p, opts):
    pv = ci.preview(p, opts)
    specs = [ci.ColumnSpec(i, n, t) for i, (n, t) in enumerate(zip(pv.names, pv.types))]
    return ci.import_csv(p, opts, pv.names, specs)[0]


def test_russian_excel(tmp_path, russian):
    p = write(tmp_path, "ru.csv", EXCEL_RU, "cp1251")
    opts = ci.sniff(p)
    assert (opts.encoding, opts.delimiter, opts.decimal_comma, opts.encoding_unsure) == ("cp1251", ";", True, False)
    assert load(p, opts).to_pylist() == [
        {"Код": "00144", "Товар": "Чай зелёный", "Цена": 1234.56, "Количество": 1500,
         "Дата": dt.date(2024, 12, 31), "В наличии": True},
        {"Код": "00145", "Товар": "Кофе «Арабика» №1", "Цена": 89.9, "Количество": 20,
         "Дата": dt.date(2025, 2, 1), "В наличии": False}]


def test_russian_file_with_italian_interface(tmp_path):
    """La codifica dipende dal file, non dalla lingua; i numeri con lo spazio restano testo, mai sbagliati."""
    p = write(tmp_path, "ru.csv", EXCEL_RU, "cp1251")
    opts = ci.sniff(p)
    assert opts.encoding == "cp1251" and not opts.encoding_unsure
    row = load(p, opts).to_pylist()[0]
    assert row["Товар"] == "Чай зелёный" and row["Цена"] == "1\u00a0234,56"


WESTERN = {
    "it": "nome;note\r\nNiccolò;perché è già così, città più in là\r\nJosé;caffè à la carte\r\n",
    "es": "año;señal\r\n2024;¿Qué pasó? ¡Él también! AÑO, CORAZÓN\r\n",
    "fr": "élève;prénom\r\nÀ côté;où êtes-vous, ÉTÉ, déjà créée\r\n",
    "de": "Größe;Straße\r\nÖl;Übermäßig ÄÖÜ, für schön\r\n",
    "sv": "ö;å;ä\r\nMalmö;på ön;där är\r\n",
    "simboli": "a;b\r\n«¡Qué!»…;“città” – 15°€…\r\n¿…»;perché\r\n",
    "pt": "ação;não\r\nCORAÇÃO;você já é avó\r\n",
}


@pytest.mark.parametrize("ui_lang", ["it", "en", "es", "ru"])
@pytest.mark.parametrize("lang", WESTERN)
def test_western_files_stay_cp1252(tmp_path, lang, ui_lang):
    i18n.set_language(ui_lang)
    try:
        p = write(tmp_path, "w.csv", WESTERN[lang], "cp1252")
        assert ci.detect_file_encoding(p, open(p, "rb").read()) == ("cp1252", False)
    finally:
        i18n.set_language("it")


@pytest.mark.parametrize("ui_lang", ["it", "en", "es", "ru"])
def test_cyrillic_files(tmp_path, ui_lang):
    i18n.set_language(ui_lang)
    try:
        for k, body in enumerate(("Имя;Город\r\nАнна;Москва\r\nПётр;Санкт-Петербург\r\n",
                                  "id;name;SKU\r\n1;ШКАФ КУПЕ;AB-12\r\n2;Стол письменный;CD-7\r\n",
                                  "id;text\r\n" + "1;plain ascii\r\n" * 60_000 + "2;Привет, мир и всем\r\n")):
            p = write(tmp_path, f"c{k}.csv", body, "cp1251")
            assert ci.detect_file_encoding(p, open(p, "rb").read(256 * 1024)) == ("cp1251", False), k
        p = write(tmp_path, "koi.csv", "Имя;Город\r\nАнна;Москва и область\r\nПётр;Казань\r\n", "koi8-r")
        assert ci.detect_file_encoding(p, open(p, "rb").read())[1]                 # altra codifica: da controllare
        p = write(tmp_path, "866.csv", "Имя;Город\r\nАнна;Москва\r\n", "cp866")
        assert ci.detect_file_encoding(p, open(p, "rb").read())[1]
        p = write(tmp_path, "mix.csv", "a;b\r\nперо;città\r\n".encode("cp1251", "ignore").decode("cp1251") + "caf", "cp1251")
        with open(p, "ab") as f:
            f.write(b"\xe9\r\nperch\xe9\r\n")
        assert ci.detect_file_encoding(p, open(p, "rb").read())[1]                 # prove contrastanti
    finally:
        i18n.set_language("it")


def test_encoding_without_evidence(tmp_path):
    """Solo lettere isolate o simboli: vale la lingua dell'interfaccia, come prima in italiano."""
    p = write(tmp_path, "x.csv", "a;b\r\nè;15 €\r\n", "cp1252")
    assert ci.detect_file_encoding(p, open(p, "rb").read()) == ("cp1252", False)
    i18n.set_language("ru")
    try:
        assert ci.detect_file_encoding(p, open(p, "rb").read()) == ("cp1251", True)
    finally:
        i18n.set_language("it")


def test_russian_phone_numbers_stay_text(tmp_path, russian):
    p = write(tmp_path, "tel.csv", "Телефон;Сумма;Код\r\n916 123 456;1 234,5;055 123\r\n495 765 432;10,5;066 456\r\n", "cp1251")
    row = load(p, ci.sniff(p)).to_pylist()[0]
    assert row == {"Телефон": "916 123 456", "Сумма": 1234.5, "Код": "055 123"}
