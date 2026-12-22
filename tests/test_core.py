import datetime as dt
import decimal
import os
import sys

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pqedit import core  # noqa: E402
from pqedit.core import (DataStore, EditorError, Filter, ParseError, parse_value, format_array,  # noqa: E402
                         RowsDelete, RowsInsert, ColumnAdd, ColumnRemove, ColumnRename, ColumnReplace,
                         Column, RowsReorder, duplicate_rows)


def sample_table(n=10):
    st = pa.struct([("a", pa.int32()), ("b", pa.list_(pa.string()))])
    return pa.table({
        "id": pa.array(range(n), pa.int64()),
        "piccolo": pa.array([i % 100 for i in range(n)], pa.int8()),
        "u64": pa.array([2 ** 63 + i for i in range(n)], pa.uint64()),
        "f32": pa.array([i / 3 for i in range(n)], pa.float32()),
        "f64": pa.array([None if i == 3 else i * 1.5 for i in range(n)], pa.float64()),
        "dec": pa.array([decimal.Decimal(f"{i}.25") for i in range(n)], pa.decimal128(10, 2)),
        "flag": pa.array([i % 2 == 0 for i in range(n)]),
        "nome": pa.array([f"Nome {i}" if i != 5 else None for i in range(n)]),
        "big": pa.array([f"x{i}" for i in range(n)], pa.large_string()),
        "bin": pa.array([bytes([i, 255]) for i in range(n)]),
        "giorno": pa.array([dt.date(2024, 1, 1) + dt.timedelta(days=i) for i in range(n)]),
        "ts_ns": pa.array([1_700_000_000_123_456_789 + i for i in range(n)], pa.timestamp("ns")),
        "ts_tz": pa.array([1_700_000_000_000_000 + i for i in range(n)], pa.timestamp("us", tz="Europe/Rome")),
        "ora": pa.array([3_600_000_000 * (i % 24) for i in range(n)], pa.time64("us")),
        "durata": pa.array(list(range(n)), pa.duration("s")),
        "lista": pa.array([[i, i + 1] for i in range(n)], pa.list_(pa.int64())),
        "strutt": pa.array([{"a": i, "b": ["x", "y"]} for i in range(n)], st),
        "mappa": pa.array([[("k", i)] for i in range(n)], pa.map_(pa.string(), pa.int32())),
        "cat": pa.array(["rosso", "verde"] * (n // 2)).dictionary_encode(),
    })


@pytest.fixture
def pfile(tmp_path):
    t = sample_table()
    schema = t.schema.set(0, pa.field("id", pa.int64(), nullable=False))
    t = t.cast(schema).replace_schema_metadata({b"autore": b"test", **(t.schema.metadata or {})})
    p = tmp_path / "dati.parquet"
    pq.write_table(t, p, compression="zstd", row_group_size=4)
    return str(p)


# ------------------------------------------------------------ parse/format

def test_format_parse_roundtrip_all_types(pfile):
    st = DataStore.load(pfile)
    for c in st.columns:
        vals = st.values(c, st.rows)
        texts = format_array(vals)
        for i, txt in enumerate(texts):
            back = parse_value(txt, c.type, nullable=True)
            assert back.type == c.type, c.name
            assert back.equals(vals.slice(i, 1)), (c.name, txt, back, vals.slice(i, 1))


@pytest.mark.parametrize("text,typ,expected", [
    ("12", pa.int8(), 12),
    ("3,5", pa.float64(), 3.5),
    ("sì", pa.bool_(), True),
    ("Falso", pa.bool_(), False),
    ("31/12/2024", pa.date32(), dt.date(2024, 12, 31)),
    ("1/2/2024", pa.date32(), dt.date(2024, 2, 1)),
    ("12,50", pa.decimal128(10, 2), decimal.Decimal("12.50")),
    ("0x00ff", pa.binary(), b"\x00\xff"),
    ("ciao", pa.binary(), b"ciao"),
    ("[1, 2, null]", pa.list_(pa.int64()), [1, 2, None]),
    ('{"k": 3}', pa.map_(pa.string(), pa.int32()), [("k", 3)]),
    ("", pa.int64(), None),
    ("NULL", pa.date32(), None),
    ("", pa.string(), ""),
])
def test_parse_values(text, typ, expected):
    assert parse_value(text, typ)[0].as_py() == expected


def test_parse_timestamps():
    t = parse_value("31/12/2024 23:59", pa.timestamp("us"))
    assert format_array(t) == ["2024-12-31 23:59:00.000000"]
    t = parse_value("2023-11-14 22:13:20.123456789", pa.timestamp("ns"))
    assert format_array(t) == ["2023-11-14 22:13:20.123456789"]
    # tz: senza offset si assume il fuso della colonna
    t = parse_value("2024-07-01 10:00:00", pa.timestamp("us", tz="Europe/Rome"))
    assert pc.cast(t, pa.int64())[0].as_py() == int(dt.datetime(2024, 7, 1, 8, tzinfo=dt.timezone.utc).timestamp() * 1e6)
    t = parse_value("2024-07-01 10:00:00+00:00", pa.timestamp("us", tz="Europe/Rome"))
    assert pc.cast(t, pa.int64())[0].as_py() == int(dt.datetime(2024, 7, 1, 10, tzinfo=dt.timezone.utc).timestamp() * 1e6)


def test_parse_time_precision():
    assert format_array(parse_value("7:05", pa.time64("us"))) == ["07:05:00.000000"]
    with pytest.raises(ParseError):
        parse_value("07:05:00.5", pa.time32("s"))


@pytest.mark.parametrize("text,typ", [
    ("300", pa.int8()), ("1.5", pa.int64()), ("forse", pa.bool_()), ("2024-13-01", pa.date32()),
    ("123.456", pa.decimal128(10, 2)), ("[1,", pa.list_(pa.int64())), ('{"zz": 1}', pa.struct([("a", pa.int8())])),
    ("0xZZ", pa.binary()),
])
def test_parse_errors_are_friendly(text, typ):
    with pytest.raises(ParseError) as e:
        parse_value(text, typ)
    assert any(k in str(e.value) for k in ("Esempio", "fuori intervallo", "Formato atteso"))


def test_not_null():
    with pytest.raises(ParseError):
        parse_value("", pa.int64(), nullable=False)


# ------------------------------------------------------------ store ops

def cell(st, view_pos, name):
    c = next(c for c in st.columns if c.name == name)
    return format_array(st.cell(int(st.view[view_pos]), c))[0]


def colk(st, name):
    return next(c for c in st.columns if c.name == name)


def test_edit_undo_redo_and_highlight(pfile):
    st = DataStore.load(pfile)
    c = colk(st, "nome")
    ch = core.CellsChange(st, [(2, c.key, parse_value("Mario", c.type))])
    ch.apply()
    assert cell(st, 2, "nome") == "Mario" and st.is_modified(2, c.key)
    ch.revert()
    assert cell(st, 2, "nome") == "Nome 2" and not st.is_modified(2, c.key)
    ch.apply()
    # rimettere il valore originale elimina la modifica
    core.CellsChange(st, [(2, c.key, parse_value("Nome 2", c.type))]).apply()
    assert not st.is_modified(2, c.key)


def test_rows_insert_delete_undo(pfile):
    st = DataStore.load(pfile)
    ids = st.allocate_row_ids(2)
    ins = RowsInsert(st, ids, anchor=3)
    ins.apply()
    assert list(st.rows[:6]) == [0, 1, 2, 3, 10, 11]
    assert st.is_new_row(10)
    d = RowsDelete(st, [1, 10, 7])
    d.apply()
    assert 1 not in st.rows and 10 not in st.view and len(st.rows) == 9
    d.revert()
    assert list(st.rows) == [0, 1, 2, 3, 10, 11, 4, 5, 6, 7, 8, 9]
    assert list(st.view) == list(st.rows)
    ins.revert()
    assert list(st.rows) == list(range(10))
    ins.apply()
    assert list(st.rows[:6]) == [0, 1, 2, 3, 10, 11]


def test_duplicate(pfile):
    st = DataStore.load(pfile)
    ch = duplicate_rows(st, np.array([4, 5]))
    ch.apply()
    assert list(st.rows[:8]) == [0, 1, 2, 3, 4, 5, 10, 11]
    assert cell(st, 6, "strutt") == cell(st, 4, "strutt")
    assert cell(st, 7, "nome") is None
    ch.revert()
    assert len(st.rows) == 10


def test_bulk_change_replaces_column(pfile, monkeypatch):
    monkeypatch.setattr(core, "BULK_THRESHOLD", 3)
    st = DataStore.load(pfile)
    c = colk(st, "f64")
    ch = st.set_values(c, st.rows[:5], pa.array([9.0] * 5))
    assert isinstance(ch, ColumnReplace)
    ch.apply()
    assert cell(st, 0, "f64") == "9" and cell(st, 6, "f64") == "9"
    assert st.is_column_modified(colk(st, "f64"))
    ch.revert()
    assert cell(st, 0, "f64") == "0"


def test_columns_ops(pfile):
    st = DataStore.load(pfile)
    add = ColumnAdd(st, Column(key=st.new_key(), name="nuova", type=pa.int32()), 1)
    add.apply()
    assert st.columns[1].name == "nuova" and cell(st, 0, "nuova") is None
    with pytest.raises(EditorError):
        ColumnRename(st, st.columns[1].key, "nome")
    ren = ColumnRename(st, colk(st, "nome").key, "nominativo")
    ren.apply()
    rem = ColumnRemove(st, colk(st, "f32").key)
    rem.apply()
    assert "f32" not in [c.name for c in st.columns]
    rem.revert(); ren.revert(); add.revert()
    assert [c.name for c in st.columns] == sample_table().column_names


def test_cast_column(pfile):
    st = DataStore.load(pfile)
    c = colk(st, "piccolo")
    new = st.cast_column(c, pa.string())
    ch = ColumnReplace(st, c.key, new)
    ch.apply()
    assert colk(st, "piccolo").type == pa.string()
    ch.revert()
    # stringhe "umane" -> date / numeri
    t = pa.table({"d": ["31/12/2024", " 1/2/2023", None, ""], "n": ["3,5", "2", "x", "1e3"]})
    st2 = DataStore.from_table(t)
    newd = st2.cast_column(colk(st2, "d"), pa.date32())
    assert newd.data.to_pylist() == [dt.date(2024, 12, 31), dt.date(2023, 2, 1), None, None]
    with pytest.raises(EditorError) as e:
        st2.cast_column(colk(st2, "n"), pa.float64())
    assert "riga 3" in str(e.value)


def test_cast_reports_lossy(pfile):
    st = DataStore.load(pfile)
    with pytest.raises(EditorError) as e:
        st.cast_column(colk(st, "f32"), pa.int64())
    assert "riga 2" in str(e.value)


def test_sort_filter(pfile):
    st = DataStore.load(pfile)
    st.sort = (colk(st, "f64").key, True)
    st.refresh_view()
    assert cell(st, 0, "f64") == "13.5" and cell(st, 9, "f64") is None
    st.filters = [Filter(colk(st, "f64").key, ">", "5")]
    st.refresh_view()
    assert len(st.view) == 6
    st.filters = [Filter(None, "contains", "nome 7")]
    st.refresh_view()
    assert len(st.view) == 1 and cell(st, 0, "id") == "7"
    st.filters = [Filter(colk(st, "nome").key, "is_null", "")]
    st.refresh_view()
    assert list(st.view) == [5]
    st.filters = [Filter(colk(st, "giorno").key, ">=", "08/01/2024")]
    st.refresh_view()
    assert len(st.view) == 3
    with pytest.raises(EditorError):
        st.filters = [Filter(colk(st, "f64").key, ">", "abc")]
        st.refresh_view()


def test_find_replace(pfile):
    st = DataStore.load(pfile)
    hits = st.find_all("nome 1")
    assert hits.tolist() == [[1, st.col_index(colk(st, "nome").key)]]
    ch, n = st.replace_all("NOME", "Persona")
    assert n == 9
    ch.apply()
    assert cell(st, 1, "nome") == "Persona 1"
    ch.revert()
    assert cell(st, 1, "nome") == "Nome 1"


def test_save_roundtrip_fidelity(pfile, tmp_path):
    st = DataStore.load(pfile)
    c = colk(st, "nome")
    core.CellsChange(st, [(0, c.key, parse_value("Zeta", c.type))]).apply()
    RowsDelete(st, [9]).apply()
    out = str(tmp_path / "out.parquet")
    info = st.save(out)
    assert info.num_rows == 9
    t = pq.read_table(out)
    orig = pq.read_table(pfile)
    assert t.schema.equals(orig.schema, check_metadata=False)
    assert t.schema.field("cat").type == orig.schema.field("cat").type       # dictionary preservato
    assert not t.schema.field("id").nullable
    assert t.schema.metadata[b"autore"] == b"test"
    assert info.main_codec == "zstd" and info.num_row_groups == 3          # codec e row group preservati
    assert t.column("nome")[0].as_py() == "Zeta"
    for name in t.column_names:
        a, b = t.column(name).slice(1).combine_chunks(), orig.column(name).slice(1, 8).combine_chunks()
        if pa.types.is_dictionary(a.type):
            a, b = a.dictionary_decode(), b.dictionary_decode()
        assert a.equals(b), name
    # dopo il salvataggio non ci sono piu' celle evidenziate
    assert not st.is_modified(0, c.key)


def test_save_in_place_with_backup(pfile):
    st = DataStore.load(pfile)
    c = colk(st, "piccolo")
    core.CellsChange(st, [(1, c.key, parse_value("-5", c.type))]).apply()
    st.save(pfile)
    assert os.path.exists(pfile + ".bak")
    assert pq.read_table(pfile + ".bak").column("piccolo")[1].as_py() == 1
    assert pq.read_table(pfile).column("piccolo")[1].as_py() == -5
    assert not [f for f in os.listdir(os.path.dirname(pfile)) if f.endswith(".tmp")]


def test_save_rejects_null_in_required(pfile, tmp_path):
    st = DataStore.load(pfile)
    RowsInsert(st, st.allocate_row_ids(1), anchor=0).apply()
    with pytest.raises(EditorError) as e:
        st.save(str(tmp_path / "x.parquet"))
    assert "«id»" in str(e.value) and "righe 2" in str(e.value)
    assert not os.path.exists(tmp_path / "x.parquet")


def test_pandas_metadata(tmp_path):
    pd = pytest.importorskip("pandas")
    df = pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "z"]}, index=pd.Index([10, 20, 30], name="idx"))
    p = str(tmp_path / "pd.parquet")
    df.to_parquet(p)
    st = DataStore.load(p)
    RowsDelete(st, [1]).apply()
    st.save(p, backup=False)
    back = pd.read_parquet(p)
    assert list(back.index) == [10, 30] and list(back["b"]) == ["x", "z"]
    ColumnRename(st, colk(st, "b").key, "bb").apply()
    st.save(p, backup=False)
    assert b"pandas" not in (pq.read_schema(p).metadata or {})
    assert list(pd.read_parquet(p).columns) == ["a", "bb", "idx"]


def test_int96_preserved(tmp_path):
    p = str(tmp_path / "spark.parquet")
    t = pa.table({"ts": pa.array([1_700_000_000_000_000_000], pa.timestamp("ns"))})
    pq.write_table(t, p, use_deprecated_int96_timestamps=True)
    st = DataStore.load(p)
    assert st.info.int96
    st.save(p, backup=False)
    assert pq.ParquetFile(p).metadata.schema.column(0).physical_type == "INT96"


def test_new_file_and_empty(tmp_path):
    st = DataStore.new()
    c = st.columns[0]
    core.CellsChange(st, [(int(st.rows[0]), c.key, parse_value("ciao", c.type))]).apply()
    p = str(tmp_path / "nuovo.parquet")
    st.save(p)
    assert pq.read_table(p).to_pylist() == [{"colonna_1": "ciao"}]
    st2 = DataStore.load(p)
    RowsDelete(st2, st2.rows.copy()).apply()
    st2.save(p)
    assert pq.read_table(p).num_rows == 0
    assert DataStore.load(p).columns[0].name == "colonna_1"


def test_reorder_permanent(pfile, tmp_path):
    st = DataStore.load(pfile)
    st.sort = (colk(st, "id").key, True)
    st.refresh_view()
    RowsReorder(st, st.sorted_rows()).apply()
    p = str(tmp_path / "s.parquet")
    st.save(p)
    assert pq.read_table(p).column("id").to_pylist() == list(range(9, -1, -1))


def test_profile_and_aggregate(pfile):
    st = DataStore.load(pfile)
    pr = st.profile(colk(st, "f64"))
    assert pr["NULL"] == 1 and pr["Massimo"] == "13.5" and pr["Minimo"] == "0"
    ag = st.aggregate(colk(st, "dec"), st.rows[:2])
    assert ag["sum"] == pytest.approx(1.5)
    assert st.profile(colk(st, "ts_ns"))["Minimo"].startswith("2023-11-14")
    assert st.profile(colk(st, "cat"))["_top"][0][1] == 5


def test_export_csv(pfile, tmp_path):
    st = DataStore.load(pfile)
    p = str(tmp_path / "x.csv")
    st.export_csv(p, excel_it=True)
    raw = open(p, encoding="utf-8-sig").read().splitlines()
    assert raw[0].startswith("id;piccolo")
    assert ";1,5;" in raw[2]           # f64 riga 2 con virgola decimale


def test_large_file_paging_speed(tmp_path):
    n = 1_000_000
    t = pa.table({"a": np.arange(n), "s": pa.array(np.char.add("v", np.arange(n).astype(str)))})
    p = str(tmp_path / "big.parquet")
    pq.write_table(t, p)
    st = DataStore.load(p)
    import time
    t0 = time.perf_counter()
    for page in range(50):
        format_array(st.values(st.columns[1], st.view[page * 512:(page + 1) * 512]))
    assert time.perf_counter() - t0 < 2.0
    st.sort = (st.columns[0].key, True)
    st.refresh_view()
    assert st.view[0] == n - 1


def test_parse_column():
    arr, err = core.parse_column(["1", "", "3,5", "NULL"], pa.float64())
    assert err == [] and arr.to_pylist() == [1.0, None, 3.5, None]
    arr, err = core.parse_column(["31/12/2024", "2024-01-02"], pa.date32())
    assert arr.to_pylist() == [dt.date(2024, 12, 31), dt.date(2024, 1, 2)]
    arr, err = core.parse_column(["1", "x", "300"], pa.int8())
    assert arr is None and [i for i, _ in err] == [1, 2]
    arr, err = core.parse_column(["", "a"], pa.string(), nullable=True)
    assert arr.to_pylist() == [None, "a"]
    arr, err = core.parse_column(["", "1"], pa.int64(), nullable=False)
    assert arr is None and err[0][0] == 0
    arr, err = core.parse_column(["[1]", "[2, 3]"], pa.list_(pa.int64()))
    assert arr.to_pylist() == [[1], [2, 3]]
    arr, err = core.parse_column(["10:30"], pa.time64("us"))
    assert err == []


def test_nested_with_nanoseconds_roundtrip():
    ty = pa.struct([("quando", pa.timestamp("ns")), ("tags", pa.list_(pa.date32()))])
    arr = pa.array([{"quando": 1_700_000_000_123_456_789, "tags": [dt.date(2024, 1, 2)]}], ty)
    txt = format_array(arr)[0]
    assert txt == '{"quando": "2023-11-14 22:13:20.123456789", "tags": ["2024-01-02"]}'
    back = parse_value(txt, ty)
    assert back.equals(arr)
