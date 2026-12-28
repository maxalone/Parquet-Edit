"""Parquet Editor - modello dati.

Nessuna dipendenza da Qt: tutta la logica (tipi, modifiche, undo, viste,
salvataggio) vive qui ed è testabile da riga di comando.

Modello:
- ogni Column ha un array `data` indicizzato per *row id* (id stabile di riga);
- `rows` è l'elenco degli id nell'ordine dei dati (quello che verra' salvato);
- `view` è l'elenco degli id mostrati (ordinati/filtrati);
- le modifiche puntuali sono un overlay `edits[col_key][row_id] -> pa.Array(len 1)`;
- le modifiche massive sostituiscono l'intera colonna (ColumnReplace).
Ogni operazione è un oggetto Change con apply()/revert(): l'undo è esatto.
"""
from __future__ import annotations

import csv
import datetime as dt
import decimal
import json
import math
import os
import re
from collections import Counter
from dataclasses import dataclass
from typing import Callable, Optional

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from . import safety
from .fmt import fmt_int
from .i18n import tr

SENTINEL = 2 ** 62            # row id fittizio: produce NULL
BULK_THRESHOLD = 20_000       # oltre questa soglia una modifica sostituisce la colonna
CODECS = ["snappy", "zstd", "gzip", "brotli", "lz4", "none"]
_ARROW_ERRORS = (pa.ArrowInvalid, pa.ArrowNotImplementedError, pa.ArrowTypeError)


class ParseError(ValueError):
    """Valore digitato non convertibile nel tipo della colonna."""


def json_reason(msg: str) -> str:
    """Il motivo di json.JSONDecodeError nella lingua in uso; se Python ne aggiunge uno nuovo resta in inglese."""
    return {"Expecting ',' delimiter": tr("manca una virgola o una parentesi di chiusura"),
            "Expecting ':' delimiter": tr("mancano i due punti dopo il nome di un campo"),
            "Expecting property name enclosed in double quotes": tr("serve il nome di un campo tra virgolette doppie"),
            "Expecting value": tr("manca un valore"),
            "Unterminated string starting at": tr("virgolette aperte e mai chiuse"),
            "Extra data": tr("c'è altro testo dopo la fine"),
            "Illegal trailing comma before end of object": tr("virgola di troppo prima della parentesi di chiusura"),
            "Illegal trailing comma before end of array": tr("virgola di troppo prima della parentesi di chiusura"),
            "Invalid control character at": tr("a capo o tabulazione dentro un testo: si scrivono \\n e \\t"),
            "Invalid \\escape": tr("barra rovesciata seguita da un carattere non ammesso"),
            "Invalid \\uXXXX escape": tr("codice \\u incompleto: servono quattro cifre esadecimali")}.get(msg.rstrip(": "), msg)


def json_error(e: Exception) -> str:
    """Perche' un testo non e' JSON, e in che punto."""
    if isinstance(e, json.JSONDecodeError):
        if e.lineno > 1:
            return tr("{0} (riga {1}, colonna {2})", json_reason(e.msg), e.lineno, e.colno)
        return tr("{0} (carattere {1})", json_reason(e.msg), e.pos + 1)
    if isinstance(e, UnicodeDecodeError):
        return tr("non è testo UTF-8")
    return tr("troppi livelli di parentesi") if isinstance(e, RecursionError) else str(e)


class EditorError(Exception):
    """Errore da mostrare all'utente cosi' com'e'."""


# --------------------------------------------------------------------------- tipi

def _has(name: str) -> Callable:
    return getattr(pa.types, name, lambda t: False)


def is_string(t: pa.DataType) -> bool:
    return pa.types.is_string(t) or pa.types.is_large_string(t) or _has("is_string_view")(t)


def is_binary(t: pa.DataType) -> bool:
    return (pa.types.is_binary(t) or pa.types.is_large_binary(t)
            or pa.types.is_fixed_size_binary(t) or _has("is_binary_view")(t))


def is_list_like(t: pa.DataType) -> bool:
    return (pa.types.is_list(t) or pa.types.is_large_list(t) or pa.types.is_fixed_size_list(t)
            or _has("is_list_view")(t) or _has("is_large_list_view")(t))


def is_nested(t: pa.DataType) -> bool:
    return pa.types.is_nested(t)


def is_numeric(t: pa.DataType) -> bool:
    return pa.types.is_integer(t) or pa.types.is_floating(t) or pa.types.is_decimal(t)


def storage(t: pa.DataType) -> pa.DataType:
    return t.storage_type if isinstance(t, pa.ExtensionType) else t


def is_vector_type(t: pa.DataType) -> bool:
    """Liste di numeri con la virgola: embedding e simili."""
    t = storage(t)
    return is_list_like(t) and pa.types.is_floating(t.value_type)


def type_label(t: pa.DataType) -> str:
    t = storage(t)
    if is_string(t):
        return tr("testo")
    if pa.types.is_boolean(t):
        return tr("booleano")
    if pa.types.is_integer(t):
        return tr("intero")
    if pa.types.is_floating(t):
        return tr("numero (virgola mobile)")
    if pa.types.is_decimal(t):
        return tr("numero decimale esatto")
    if pa.types.is_date(t):
        return tr("data")
    if pa.types.is_timestamp(t):
        return tr("data e ora") + (f" ({t.tz})" if t.tz else "")
    if pa.types.is_time(t):
        return tr("ora")
    if pa.types.is_duration(t):
        return tr("durata ({0})", t.unit)
    if is_binary(t):
        return tr("binario")
    if pa.types.is_struct(t):
        return tr("struttura (JSON)")
    if pa.types.is_map(t):
        return tr("mappa (JSON)")
    if is_list_like(t):
        return tr("lista (JSON)")
    if pa.types.is_null(t):
        return tr("solo NULL")
    return str(t)


def type_example(t: pa.DataType) -> str:
    t = storage(t)
    if pa.types.is_boolean(t):
        return tr("true / false (anche si / no, 1 / 0)")
    if pa.types.is_integer(t):
        return "42"
    if pa.types.is_floating(t):
        return tr("3.14 (anche 3,14)") if FORMATS.decimal_comma else "3.14"
    if pa.types.is_decimal(t):
        return tr("123.45 (max {0} cifre, {1} decimali)", t.precision, t.scale)
    if pa.types.is_date(t):
        return tr("2024-12-31 oppure 31/12/2024")
    if pa.types.is_timestamp(t):
        base = tr("2024-12-31 23:59:59 oppure 31/12/2024 23:59")
        return base + (tr(" (senza offset si assume {0}; con offset: +01:00)", t.tz) if t.tz else "")
    if pa.types.is_time(t):
        return "23:59:59"
    if pa.types.is_duration(t):
        return tr("numero intero di {0}", t.unit)
    if is_binary(t):
        return tr("0x48656c6c6f oppure testo semplice")
    if is_nested(t):
        return tr("JSON, es. ") + _json_skeleton(t)
    return str(t)


def _json_skeleton(t: pa.DataType) -> str:
    t = storage(t)
    if pa.types.is_struct(t):
        inner = ", ".join(f'"{t.field(i).name}": ...' for i in range(min(t.num_fields, 3)))
        return "{" + inner + (", ..." if t.num_fields > 3 else "") + "}"
    if pa.types.is_map(t):
        return tr("{\"chiave\": valore}") if is_string(t.key_type) else tr("[[chiave, valore], ...]")
    if is_list_like(t):
        return "[ ... ]"
    return "..."


# ------------------------------------------------------------ formattazione

def _jsonable(v, t: pa.DataType):
    if v is None:
        return None
    t = storage(t)
    if pa.types.is_dictionary(t):
        return _jsonable(v, t.value_type)
    if pa.types.is_struct(t):
        return {t.field(i).name: _jsonable(v.get(t.field(i).name), t.field(i).type)
                for i in range(t.num_fields)}
    if pa.types.is_map(t):
        pairs = [(_jsonable(k, t.key_type), _jsonable(x, t.item_type)) for k, x in v]
        if is_string(t.key_type):
            return {k: x for k, x in pairs}
        return [[k, x] for k, x in pairs]
    if is_list_like(t):
        return [_jsonable(x, t.value_type) for x in v]
    if isinstance(v, (bool, int, str)):
        return v
    if isinstance(v, float):
        return v if math.isfinite(v) else str(v)
    if isinstance(v, decimal.Decimal):
        return str(v)
    if isinstance(v, (bytes, bytearray, memoryview)):
        return "0x" + bytes(v).hex()
    if isinstance(v, dt.datetime):
        return v.isoformat(sep=" ")
    if isinstance(v, (dt.date, dt.time)):
        return v.isoformat()
    if isinstance(v, dt.timedelta):
        return str(v)
    return str(v)


def _temporal_to_string(arr) -> pa.Array:
    try:
        return pc.cast(arr, pa.string())
    except (pa.ArrowInvalid, pa.ArrowNotImplementedError):
        t = arr.type
        if pa.types.is_timestamp(t) and t.tz:
            # database dei fusi non disponibile: mostra in UTC
            naive = arr.cast(pa.timestamp(t.unit))
            s = pc.cast(naive, pa.string())
            return pc.if_else(pc.is_null(s), s, pc.binary_join_element_wise(s, "Z", ""))
        raise


def string_array(arr) -> pa.Array:
    """Rappresentazione testuale vettoriale (per ricerca/filtri)."""
    if isinstance(arr, pa.ChunkedArray):
        arr = arr.combine_chunks()
    t = arr.type
    if isinstance(t, pa.ExtensionType):
        arr, t = arr.storage, t.storage_type
    if is_string(t):
        return arr.cast(pa.string()) if not pa.types.is_string(t) else arr
    if pa.types.is_null(t):
        return pa.nulls(len(arr), pa.string())
    if is_nested(t) or is_binary(t) or pa.types.is_dictionary(t):
        return pa.array(format_array(arr), pa.string())
    try:
        return _temporal_to_string(arr)
    except (pa.ArrowInvalid, pa.ArrowNotImplementedError):
        return pa.array([None if v is None else str(v) for v in arr.to_pylist()], pa.string())


def format_array(arr) -> list:
    """Testo di ogni valore (None = NULL). Ogni testo è riconvertibile con parse_value."""
    if isinstance(arr, pa.ChunkedArray):
        arr = arr.combine_chunks()
    t = arr.type
    if isinstance(t, pa.ExtensionType):
        arr, t = arr.storage, t.storage_type
    if pa.types.is_dictionary(t):
        arr = arr.dictionary_decode()
        t = arr.type
    if pa.types.is_null(t):
        return [None] * len(arr)
    if is_string(t):
        return arr.to_pylist()
    if is_binary(t):
        return [None if v is None else "0x" + v.hex() for v in arr.to_pylist()]
    if pa.types.is_boolean(t):
        return [None if v is None else ("true" if v else "false") for v in arr.to_pylist()]
    if is_nested(t):
        return _format_nested(arr)
    try:
        return _temporal_to_string(arr).to_pylist()
    except (pa.ArrowInvalid, pa.ArrowNotImplementedError):
        return [None if v is None else str(v) for v in arr.to_pylist()]


def _display_type(t: pa.DataType) -> pa.DataType:
    """Tipo annidato con le foglie temporali convertite in testo (precisione ns senza pandas)."""
    if pa.types.is_struct(t):
        return pa.struct([pa.field(t.field(i).name, _display_type(t.field(i).type), t.field(i).nullable)
                          for i in range(t.num_fields)])
    if pa.types.is_map(t):
        return pa.map_(t.key_type, _display_type(t.item_type))
    if pa.types.is_large_list(t):
        return pa.large_list(_display_type(t.value_type))
    if pa.types.is_fixed_size_list(t):
        return pa.list_(_display_type(t.value_type), t.list_size)
    if pa.types.is_list(t):
        return pa.list_(_display_type(t.value_type))
    if pa.types.is_timestamp(t) or pa.types.is_time(t) or pa.types.is_date(t):
        return pa.string()
    return t


def _format_nested(arr: pa.Array) -> list:
    t = arr.type
    dt_ = _display_type(t)
    src = arr
    if dt_ != t:
        try:
            src = pc.cast(arr, dt_)
        except _ARROW_ERRORS:
            src = arr
    try:
        values = src.to_pylist()
    except (ValueError, TypeError, *_ARROW_ERRORS):
        return [None if not arr[i].is_valid else str(arr[i]) for i in range(len(arr))]
    return [None if v is None else json.dumps(_jsonable(v, src.type), ensure_ascii=False) for v in values]


VECTOR_MIN = 16       # liste piu' corte si leggono bene cosi' come sono


def display_array(arr) -> list:
    """Come format_array, ma i vettori lunghi diventano "vettore · 1.536 valori"."""
    if isinstance(arr, pa.ChunkedArray):
        arr = arr.combine_chunks()
    if not is_vector_type(arr.type):
        return format_array(arr)
    if isinstance(arr.type, pa.ExtensionType):
        arr = arr.storage
    sizes = pc.list_value_length(arr).to_pylist()
    short = [i for i, n in enumerate(sizes) if n is not None and n < VECTOR_MIN]
    out = [None if n is None else tr("vettore · {0} valori", fmt_int(n)) for n in sizes]
    for i, s in zip(short, format_array(arr.take(pa.array(short, pa.int64())))):
        out[i] = s
    return out


def edit_text(arr, pretty: bool = False) -> Optional[str]:
    """Testo completo di un singolo valore, per l'editor."""
    v = format_array(arr)[0]
    if v is not None and pretty and is_nested(storage(arr.type)):
        try:
            return json.dumps(json.loads(v), ensure_ascii=False, indent=2)
        except ValueError:
            return v
    return v


# ------------------------------------------------------------------ parsing

_TRUE = {"true", "1", "si", "sì", "sí", "s", "vero", "v", "verdadero", "yes", "y", "t", "x", "on", "да", "истина"}
_FALSE = {"false", "0", "no", "n", "falso", "f", "off", "нет", "ложь"}
_DMY = re.compile(r"(\d{1,2})[/.\-](\d{1,2})[/.\-](\d{4})")
_DMY_TS = re.compile(r"(\d{1,2})[/.](\d{1,2})[/.](\d{4})(?:[ T](\d{1,2}):(\d{2})(?::(\d{2})([.,]\d+)?)?)?(.*)")
_TIME = re.compile(r"(\d{1,2}):(\d{2})(?::(\d{2})(?:[.,](\d{1,9}))?)?")
# 1 234 567,8 con spazi normali o unificatori; mai con uno zero iniziale (telefoni, codici)
_SPACED = "[-+]?[1-9][0-9]{0,2}([ \u00a0\u202f][0-9]{3})+([.,][0-9]*)?"
_THOUSANDS = re.compile(r"[-+]?\d{1,3}(,\d{3})+(\.\d*)?")


@dataclass(frozen=True)
class Formats:
    """Come leggere i testi che cambiano significato da un Paese all'altro.

    date_order: "dmy", "mdy" oppure "" = rifiuta le date con le barre se sono ambigue (03/04/2026).
    Le date con i punti (31.12.2026) sono sempre giorno.mese.anno.
    space_thousands: accetta anche lo spazio come separatore delle migliaia (russo).
    """
    date_order: str = "dmy"
    decimal_comma: bool = True
    space_thousands: bool = False


FORMATS = Formats()        # impostato all'avvio secondo lingua e preferenze


def set_formats(date_order: str, decimal_comma: bool, space_thousands: bool = False):
    global FORMATS
    FORMATS = Formats(date_order, decimal_comma, space_thousands)


_UNIT = {"s": 1_000_000_000, "ms": 1_000_000, "us": 1_000, "ns": 1}


def unspace(s: str, fmt: Optional[Formats] = None) -> str:
    """Toglie gli spazi delle migliaia, se la lingua li usa e il testo e' davvero un numero scritto cosi'."""
    if (fmt or FORMATS).space_thousands and re.fullmatch(_SPACED, s):
        return re.sub("[ \u00a0\u202f]", "", s)
    return s


def unspace_all(s):
    """Versione vettoriale di unspace."""
    if not FORMATS.space_thousands:
        return s
    return pc.if_else(pc.match_substring_regex(s, f"^{_SPACED}$"),
                      pc.replace_substring_regex(s, "[ \u00a0\u202f]", ""), s)


def _comma(s: str, fmt: Formats) -> str:
    s = unspace(s, fmt)
    if not fmt.decimal_comma:       # in inglese 1,234 vale 1234 e 3,14 e' un errore, non 3.14
        return s.replace(",", "") if _THOUSANDS.fullmatch(s) else s
    if "," in s and "." not in s and s.count(",") == 1:
        return s.replace(",", ".")
    return s


def _null(t: pa.DataType, nullable: bool) -> pa.Array:
    if not nullable:
        raise ParseError(tr("La colonna è obbligatoria (NOT NULL): serve un valore."))
    return pa.nulls(1, t)


def _short(s: str, n: int = 40) -> str:
    return s if len(s) <= n else s[: n - 1] + "…"


def _day_month(a: str, b: str, sep: str, text: str, fmt: Formats) -> tuple:
    """(giorno, mese) dei primi due numeri di una data con l'anno in fondo."""
    x, y = int(a), int(b)
    if sep == "." or fmt.date_order == "dmy":
        return x, y
    if fmt.date_order == "mdy":
        return y, x
    if x > 12 or x == y:
        return x, y
    if y > 12:
        return y, x
    raise ParseError(tr("«{0}» è una data ambigua: può essere giorno/mese o mese/giorno. Scrivila come 2024-12-31, "
                        "oppure scegli l'ordine in Vista > Ordine delle date.\nEsempio: 2024-12-31", _short(text)))


def normalize_dates(s, order: str, seps: str):
    """Versione vettoriale di _day_month: porta le date a AAAA-MM-GG; quelle ambigue restano invariate."""
    sub = pc.replace_substring_regex
    s = sub(s, rf"^(\d)([{seps}]\d{{1,2}}[{seps}]\d{{4}})", r"0\1\2")
    s = sub(s, rf"^(\d\d[{seps}])(\d[{seps}]\d{{4}})", r"\10\2")
    if "." in seps:
        s = sub(s, r"^(\d\d)\.(\d\d)\.(\d{4})", r"\3-\2-\1")
    sl = "[" + seps.replace(".", "") + "]"
    if order == "dmy":
        return sub(s, rf"^(\d\d){sl}(\d\d){sl}(\d{{4}})", r"\3-\2-\1")
    if order == "mdy":
        return sub(s, rf"^(\d\d){sl}(\d\d){sl}(\d{{4}})", r"\3-\1-\2")
    s = sub(s, rf"^(1[3-9]|[23]\d){sl}(\d\d){sl}(\d{{4}})", r"\3-\2-\1")
    return sub(s, rf"^(\d\d){sl}(1[3-9]|[23]\d){sl}(\d{{4}})", r"\3-\1-\2")


def _parse_date(s: str, fmt: Formats) -> dt.date:
    try:
        return dt.date.fromisoformat(s)
    except ValueError:
        m = _DMY.fullmatch(s)
        if not m:
            raise
        d, mo = _day_month(m.group(1), m.group(2), s[len(m.group(1))], s, fmt)
        return dt.date(int(m.group(3)), mo, d)


def _parse_timestamp(s: str, t: pa.DataType, fmt: Formats) -> pa.Array:
    m = _DMY_TS.fullmatch(s)
    if m:
        a, b, y, hh, mi, ss, frac, rest = m.groups()
        d, mo = _day_month(a, b, s[len(a)], s, fmt)
        s = f"{int(y):04d}-{int(mo):02d}-{int(d):02d} {int(hh or 0):02d}:{int(mi or 0):02d}:{int(ss or 0):02d}"
        if frac:
            s += "." + frac[1:]
        s += rest.strip()
    arr = pa.array([s.replace(",", ".")])
    if not t.tz:
        return pc.cast(arr, t)
    try:
        return pc.cast(arr, t)
    except pa.ArrowInvalid:
        naive = pc.cast(arr, pa.timestamp(t.unit))
        return pc.assume_timezone(naive, t.tz)


def _parse_time(s: str, t: pa.DataType) -> pa.Array:
    m = _TIME.fullmatch(s)
    if not m:
        raise ValueError(tr("formato ora"))
    h, mi, sec, frac = int(m.group(1)), int(m.group(2)), int(m.group(3) or 0), m.group(4) or ""
    if h > 23 or mi > 59 or sec > 59:
        raise ValueError(tr("ora fuori intervallo"))
    ns = ((h * 60 + mi) * 60 + sec) * 1_000_000_000 + int(frac.ljust(9, "0"))
    factor = _UNIT[t.unit]
    if ns % factor:
        raise ValueError(tr("troppe cifre decimali per la precisione '{0}'", t.unit))
    base = pa.int64() if pa.types.is_time64(t) else pa.int32()
    return pc.cast(pa.array([ns // factor], base), t)


def _leaf_from_json(o, t: pa.DataType):
    if is_string(t):
        return o if isinstance(o, str) else json.dumps(o, ensure_ascii=False)
    if pa.types.is_boolean(t) and isinstance(o, bool):
        return o
    if pa.types.is_integer(t) and isinstance(o, int) and not isinstance(o, bool):
        return o
    if pa.types.is_floating(t) and isinstance(o, (int, float)) and not isinstance(o, bool):
        return float(o)
    arr = parse_value(o if isinstance(o, str) else json.dumps(o), t)
    return arr[0]       # scalare Arrow: conserva i nanosecondi anche senza pandas


def _from_jsonable(o, t: pa.DataType):
    if o is None:
        return None
    t = storage(t)
    if pa.types.is_dictionary(t):
        return _from_jsonable(o, t.value_type)
    if pa.types.is_struct(t):
        if not isinstance(o, dict):
            raise ValueError(tr("serve un oggetto JSON {...}"))
        names = [t.field(i).name for i in range(t.num_fields)]
        extra = set(o) - set(names)
        if extra:
            raise ValueError(tr("campi non previsti: {0}", ', '.join(sorted(extra))))
        return {t.field(i).name: _from_jsonable(o.get(t.field(i).name), t.field(i).type)
                for i in range(t.num_fields)}
    if pa.types.is_map(t):
        items = list(o.items()) if isinstance(o, dict) else o
        if not isinstance(items, list):
            raise ValueError(tr("serve un oggetto JSON o una lista di coppie"))
        out = []
        for it in items:
            if not isinstance(it, (list, tuple)) or len(it) != 2:
                raise ValueError(tr("ogni elemento della mappa deve essere [chiave, valore]"))
            out.append((_from_jsonable(it[0], t.key_type), _from_jsonable(it[1], t.item_type)))
        return out
    if is_list_like(t):
        if not isinstance(o, list):
            raise ValueError(tr("serve una lista JSON [...]"))
        return [_from_jsonable(x, t.value_type) for x in o]
    return _leaf_from_json(o, t)




def parse_value(text: Optional[str], t: pa.DataType, nullable: bool = True,
                fmt: Optional[Formats] = None) -> pa.Array:
    """Converte il testo digitato in un pa.Array di lunghezza 1 del tipo t.

    Stringa vuota o "NULL" = NULL per tutti i tipi tranne il testo.
    """
    fmt = fmt or FORMATS
    if text is None:
        return _null(t, nullable)
    if isinstance(t, pa.ExtensionType):
        inner = parse_value(text, t.storage_type, nullable, fmt)
        return pa.ExtensionArray.from_storage(t, inner)
    if pa.types.is_dictionary(t):
        inner = parse_value(text, t.value_type, nullable, fmt)
        return pc.dictionary_encode(inner).cast(t)
    if is_string(t):
        return pa.array([text], t)
    s = text.strip()
    if s == "" or s.upper() == "NULL":
        return _null(t, nullable)
    try:
        if pa.types.is_boolean(t):
            low = s.lower()
            if low in _TRUE:
                return pa.array([True], t)
            if low in _FALSE:
                return pa.array([False], t)
            raise ValueError(tr("booleano"))
        if pa.types.is_integer(t):
            v = int(unspace(s, fmt) if fmt.decimal_comma else _comma(s, fmt))
            info = np.iinfo(t.to_pandas_dtype())
            if not info.min <= v <= info.max:
                raise ParseError(tr("«{0}» è fuori intervallo per {1}: ammessi da {2} a {3}.", _short(s), t, info.min, info.max))
            return pa.array([v], t)
        if pa.types.is_floating(t):
            return pc.cast(pa.array([float(_comma(s, fmt))], pa.float64()), t, safe=False)
        if pa.types.is_decimal(t):
            decimal.Decimal(_comma(s, fmt))   # validazione sintattica
            return pc.cast(pa.array([_comma(s, fmt)]), t)
        if pa.types.is_date(t):
            return pa.array([_parse_date(s, fmt)], t)
        if pa.types.is_timestamp(t):
            return _parse_timestamp(s, t, fmt)
        if pa.types.is_time(t):
            return _parse_time(s, t)
        if pa.types.is_duration(t):
            return pc.cast(pa.array([int(s)], pa.int64()), t)
        if is_binary(t):
            b = bytes.fromhex(s[2:]) if s.lower().startswith("0x") else text.encode("utf-8")
            return pa.array([b], t)
        if is_nested(t):
            obj = json.loads(s)
            return pa.array([_from_jsonable(obj, t)], t)
        if pa.types.is_null(t):
            raise ValueError(tr("solo NULL"))
        return pc.cast(pa.array([s]), t)
    except ParseError:
        raise
    except json.JSONDecodeError as e:
        raise ParseError(tr("JSON non valido ({0}, carattere {1}). Formato atteso: {2}", json_reason(e.msg), e.pos + 1, type_example(t))) from None
    except (ValueError, TypeError, OverflowError, decimal.InvalidOperation, *_ARROW_ERRORS) as e:
        detail = ""
        msg = str(e)
        if "precision" in msg or "data loss" in msg or "Rescaling" in msg:
            detail = tr(" Troppe cifre per la precisione della colonna.")
        elif "timezone" in msg.lower():
            detail = tr(" Fuso orario non risolvibile: indica l'offset, es. +01:00.")
        elif is_nested(t) and not isinstance(e, _ARROW_ERRORS):
            detail = f" {msg}."
        raise ParseError(tr("«{0}» non è un valore valido per {1} ({2}).{3}\nEsempio: {4}", _short(s), type_label(t), t, detail, type_example(t))) from None


def parse_column(texts: list, t: pa.DataType, nullable: bool = True):
    """Converte molti testi in una volta (incolla). Vuoto = NULL se ammesso.

    Ritorna (pa.Array, []) oppure (None, [(indice, messaggio), ...]) con al massimo 10 errori.
    """
    if is_string(t):
        vals = [None if (s == "" and nullable) else s for s in texts]
        return pa.array(vals, t), []
    plain = not (is_nested(t) or is_binary(t) or isinstance(t, pa.ExtensionType)
                 or pa.types.is_dictionary(t) or pa.types.is_time(t) or pa.types.is_duration(t))
    if plain and texts:
        try:
            s = _normalize_strings(pa.array(texts, pa.string()), t)
            s = pc.if_else(pc.equal(pc.utf8_upper(s), "NULL"), pa.scalar(None, pa.string()), s)
            arr = pc.cast(s, t, safe=True)
            if nullable or arr.null_count == 0:
                return arr, []
        except _ARROW_ERRORS:
            pass
    out, errors = [], []
    for i, s in enumerate(texts):
        try:
            out.append(parse_value(s, t, nullable))
        except ParseError as e:
            errors.append((i, str(e)))
            if len(errors) >= 10:
                break
    if errors:
        return None, errors
    return (pa.concat_arrays(out) if out else pa.array([], t)), []


# --------------------------------------------------------------- strutture

@dataclass
class Column:
    key: int
    name: str
    type: pa.DataType
    nullable: bool = True
    metadata: Optional[dict] = None
    data: Optional[pa.ChunkedArray] = None      # indicizzato per row id
    orig_type: Optional[pa.DataType] = None     # tipo nel file (es. dictionary)
    origin: Optional[str] = None                # nome nel file, None se nuova

    @property
    def field(self) -> pa.Field:
        return pa.field(self.name, self.type, self.nullable, self.metadata)

    @property
    def n_src(self) -> int:
        return 0 if self.data is None else len(self.data)

    def output_field(self) -> pa.Field:
        if self.orig_type is not None and pa.types.is_dictionary(self.orig_type) \
                and self.orig_type.value_type == self.type:
            return pa.field(self.name, self.orig_type, self.nullable, self.metadata)
        return self.field


@dataclass
class FileInfo:
    path: str
    file_size: int
    num_rows: int
    num_columns: int
    num_row_groups: int
    row_group_rows: int
    created_by: str
    format_version: str
    codecs: dict
    int96: bool
    uncompressed_bytes: int
    schema: pa.Schema
    kv_metadata: dict

    @property
    def main_codec(self) -> str:
        if not self.codecs:
            return "snappy"
        name = Counter(self.codecs.values()).most_common(1)[0][0].upper()
        return {"UNCOMPRESSED": "none", "LZ4_RAW": "lz4", "LZ4": "lz4", "SNAPPY": "snappy",
                "ZSTD": "zstd", "GZIP": "gzip", "BROTLI": "brotli"}.get(name, "snappy")


@dataclass
class Filter:
    col_key: Optional[int]      # None = tutte le colonne
    op: str                     # contains, not_contains, =, !=, >, >=, <, <=, is_null, not_null
    text: str = ""
    case_sensitive: bool = False
    rows: Optional[np.ndarray] = None       # op "rows": solo questi id di riga


FILTER_OPS = [("contains", "contiene"), ("not_contains", "non contiene"), ("=", "="),
              ("!=", "≠"), (">", ">"), (">=", "≥"), ("<", "<"), ("<=", "≤"),
              ("is_null", "è NULL"), ("not_null", "non è NULL")]


@dataclass
class RowsChange:
    ids: np.ndarray
    data_pos: np.ndarray
    view_pos: np.ndarray
    view_ids: np.ndarray


def inspect(path: str) -> FileInfo:
    """Legge solo i metadati del file (veloce, non carica i dati)."""
    st = os.stat(path)
    with pa.OSFile(path, "rb") as fh:
        pf = pq.ParquetFile(fh)
        md = pf.metadata
        schema = pf.schema_arrow
        int96 = any(md.schema.column(j).physical_type == "INT96" for j in range(md.num_columns))
        codecs = {}
        rg_rows = 0
        if md.num_row_groups:
            rg0 = md.row_group(0)
            rg_rows = rg0.num_rows
            for j in range(rg0.num_columns):
                c = rg0.column(j)
                codecs[c.path_in_schema] = c.compression
        unc = sum(md.row_group(i).total_byte_size for i in range(md.num_row_groups))
        kv = {}
        for k, v in (md.metadata or {}).items():
            if k == b"ARROW:schema":
                continue
            kv[k.decode("utf-8", "replace")] = v.decode("utf-8", "replace")
        return FileInfo(path=os.path.abspath(path), file_size=st.st_size, num_rows=md.num_rows,
                        num_columns=len(schema), num_row_groups=md.num_row_groups,
                        row_group_rows=rg_rows, created_by=md.created_by or "",
                        format_version=str(md.format_version), codecs=codecs, int96=int96,
                        uncompressed_bytes=unc, schema=schema, kv_metadata=kv)


def available_memory() -> Optional[int]:
    """RAM disponibile in byte (Windows/Linux), None se non determinabile."""
    try:
        if os.name == "nt":
            import ctypes

            class MS(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            ms = MS()
            ms.dwLength = ctypes.sizeof(MS)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ms))
            return int(ms.ullAvailPhys)
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    return int(line.split()[1]) * 1024
    except Exception:
        return None
    return None


# ------------------------------------------------------------------- store

class DataStore:
    def __init__(self, columns: list, n_rows: int, info: Optional[FileInfo] = None,
                 schema_metadata: Optional[dict] = None):
        self.columns: list[Column] = columns
        self.rows = np.arange(n_rows, dtype=np.int64)
        self.view = self.rows.copy()
        self.n_base = n_rows
        self.next_row_id = n_rows
        self.edits: dict[int, dict[int, pa.Array]] = {}
        self.info = info
        self.schema_metadata = dict(schema_metadata or {})
        self.sort: Optional[tuple[int, bool]] = None     # (col_key, discendente)
        self.filters: list[Filter] = []
        self._next_key = max((c.key for c in columns), default=-1) + 1
        self._colmap = {}
        self._reindex()
        self.original_signature = self.signature()
        self.disk_stamp: Optional[tuple] = None      # file su disco com'era all'apertura o all'ultimo salvataggio
        self.backed_up: set = set()                  # file di cui questa sessione ha gia' creato il .bak
        self.source = None                           # righe del JSONL aperto o importato (jsonl.Source)
        self.read_only: Optional[str] = None         # "Delta", "Iceberg", "Hudi": il file fa parte di una tabella
        self.key_col: Optional[int] = None           # colonna chiave scelta dall'utente
        self.mark_saved()

    # ---- costruzione
    @classmethod
    def from_table(cls, table: pa.Table, info: Optional[FileInfo] = None) -> "DataStore":
        cols = []
        for i, f in enumerate(table.schema):
            data = table.column(i)
            t, orig = f.type, None
            if pa.types.is_dictionary(t):
                orig, t = t, t.value_type
                data = pa.chunked_array([ch.dictionary_decode() for ch in data.chunks], type=t)
            cols.append(Column(key=i, name=f.name, type=t, nullable=f.nullable, metadata=f.metadata,
                               data=data, orig_type=orig, origin=f.name))
        return cls(cols, table.num_rows, info, table.schema.metadata)

    @classmethod
    def load(cls, path: str, progress: Optional[Callable[[int, int], None]] = None) -> "DataStore":
        before = safety.stamp(path)
        info = inspect(path)
        with pa.OSFile(path, "rb") as fh:
            pf = pq.ParquetFile(fh)
            n = pf.metadata.num_row_groups
            parts = []
            for i in range(n):
                parts.append(pf.read_row_group(i))
                if progress:
                    progress(i + 1, n)
            table = pa.concat_tables(parts) if parts else pf.schema_arrow.empty_table()
        if safety.stamp(path) != before:
            raise EditorError(tr("Il file è cambiato durante la lettura: un altro programma lo sta scrivendo. Riprova."))
        st = cls.from_table(table, info)
        st.disk_stamp = before
        st.read_only = safety.table_format(path, info.kv_metadata, table.column_names)
        return st

    def detach(self):
        """Rende modificabile una copia: toglie i metadati della tabella, che non sarebbero piu' veri."""
        self.read_only = None
        self.schema_metadata = {k: v for k, v in self.schema_metadata.items()
                                if not safety.is_table_key(k.decode("utf-8", "replace"))}

    # ---- colonna chiave
    def key_column(self) -> Optional[Column]:
        return self.col(self.key_col) if self.key_col is not None else None

    def key_problems(self, new_rows_may_be_null: bool = True) -> list:
        """NULL e duplicati nella colonna chiave. Le righe nuove possono restare NULL fino al salvataggio."""
        col = self.key_column()
        if col is None:
            return []
        out = []
        vals = self.values(col, self.rows)
        nulls = vals.is_null().to_numpy(zero_copy_only=False)
        if new_rows_may_be_null and nulls.any():
            nulls = nulls & ~((self.rows >= self.n_base) & ~np.isin(self.rows, list(self._saved_new)))
        if nulls.any():
            pos = np.nonzero(nulls)[0]
            out.append(tr("{0} valori NULL (righe {1}{2})", fmt_int(len(pos)),
                          ", ".join(fmt_int(p + 1) for p in pos[:5]), ", ..." if len(pos) > 5 else ""))
        enc = pc.dictionary_encode(vals)
        if len(enc.dictionary) < len(vals) - vals.null_count:
            codes = enc.indices.fill_null(-1).to_numpy(zero_copy_only=False)
            count = np.bincount(codes[codes >= 0], minlength=len(enc.dictionary))
            repeated = np.nonzero(count > 1)[0]
            labels = format_array(enc.dictionary.take(pa.array(repeated[:5])))
            for code, label in zip(repeated[:5], labels):
                pos = np.nonzero(codes == code)[0]
                out.append(tr("«{0}» ripetuto {1} volte (righe {2}{3})", _short(label), fmt_int(len(pos)),
                              ", ".join(fmt_int(p + 1) for p in pos[:5]), ", ..." if len(pos) > 5 else ""))
            if len(repeated) > 5:
                out.append(tr("... e altri {0} valori ripetuti", fmt_int(len(repeated) - 5)))
        return out

    @classmethod
    def new(cls) -> "DataStore":
        st = cls([Column(key=0, name=tr("colonna_1"), type=pa.string())], 0)
        RowsInsert(st, st.allocate_row_ids(1), None).apply()
        st.original_signature = ()
        st.mark_saved()
        return st

    # ---- colonne
    def _reindex(self):
        self._colmap = {c.key: c for c in self.columns}

    def col(self, key: int) -> Optional[Column]:
        return self._colmap.get(key)

    def col_index(self, key: int) -> int:
        for i, c in enumerate(self.columns):
            if c.key == key:
                return i
        return -1

    def new_key(self) -> int:
        k = self._next_key
        self._next_key += 1
        return k

    def signature(self) -> tuple:
        return tuple((c.name, str(c.output_field().type), c.nullable) for c in self.columns)

    def check_name(self, name: str, exclude_key: Optional[int] = None):
        name = name.strip()
        if not name:
            raise EditorError(tr("Il nome della colonna non può essere vuoto."))
        for c in self.columns:
            if c.name == name and c.key != exclude_key:
                raise EditorError(tr("Esiste già una colonna «{0}».", name))
        return name

    # ---- valori
    def values(self, col: Column, row_ids, with_edits: bool = True) -> pa.Array:
        row_ids = np.asarray(row_ids, dtype=np.int64)
        n_src = col.n_src
        idx = np.where(row_ids < n_src, row_ids, n_src)
        chunks = list(col.data.chunks) if col.data is not None else []
        chunks.append(pa.nulls(1, col.type))
        ed = self.edits.get(col.key) if with_edits else None
        if ed and len(row_ids):
            ed_ids = np.fromiter(ed.keys(), dtype=np.int64, count=len(ed))
            mask = np.isin(row_ids, ed_ids)
            if mask.any():
                sel = row_ids[mask]
                chunks.append(pa.concat_arrays([ed[int(r)] for r in sel]))
                idx[mask] = n_src + 1 + np.arange(int(mask.sum()))
        ca = pa.chunked_array(chunks, type=col.type)
        return ca.take(pa.array(idx, pa.int64())).combine_chunks()

    def cell(self, row_id: int, col: Column) -> pa.Array:
        e = self.edits.get(col.key, {}).get(row_id)
        if e is not None:
            return e
        return self.values(col, [row_id], with_edits=False)

    def cell_edit(self, row_id: int, col_key: int) -> Optional[pa.Array]:
        d = self.edits.get(col_key)
        return d.get(row_id) if d else None

    # ---- stato "salvato" (per evidenziare solo le modifiche non salvate)
    def mark_saved(self):
        self._saved_edits = {k: dict(v) for k, v in self.edits.items()}
        self._saved_new = set(int(r) for r in self.rows[self.rows >= self.n_base])
        self._saved_cols = {c.key: (c.name, c.type, c.nullable) for c in self.columns}

    def is_modified(self, row_id: int, col_key: int) -> bool:
        cur = self.edits.get(col_key, {}).get(row_id)
        old = self._saved_edits.get(col_key, {}).get(row_id)
        return cur is not old

    def is_new_row(self, row_id: int) -> bool:
        return row_id >= self.n_base and row_id not in self._saved_new

    def is_column_modified(self, col: Column) -> bool:
        return self._saved_cols.get(col.key) != (col.name, col.type, col.nullable)

    # ---- righe
    def allocate_row_ids(self, n: int) -> np.ndarray:
        ids = np.arange(self.next_row_id, self.next_row_id + n, dtype=np.int64)
        self.next_row_id += n
        return ids

    def _remove_rows(self, ids) -> RowsChange:
        ids = np.asarray(ids, dtype=np.int64)
        dp = np.nonzero(np.isin(self.rows, ids))[0]
        vp = np.nonzero(np.isin(self.view, ids))[0]
        ch = RowsChange(self.rows[dp].copy(), dp, vp, self.view[vp].copy())
        self.rows = np.delete(self.rows, dp)
        self.view = np.delete(self.view, vp)
        return ch

    def _restore_rows(self, ch: RowsChange):
        self.rows = np.insert(self.rows, ch.data_pos - np.arange(len(ch.data_pos)), ch.ids)
        self.view = np.insert(self.view, ch.view_pos - np.arange(len(ch.view_pos)), ch.view_ids)

    def _insert_rows(self, ids: np.ndarray, anchor: Optional[int], before: bool) -> RowsChange:
        """Inserisce ids accanto alla riga anchor (row id), sia nei dati che nella vista."""
        n = len(ids)
        if anchor is None:
            dpos, vpos = len(self.rows), len(self.view)
        else:
            dhit = np.nonzero(self.rows == anchor)[0]
            vhit = np.nonzero(self.view == anchor)[0]
            dpos = (int(dhit[0]) + (0 if before else 1)) if len(dhit) else len(self.rows)
            vpos = (int(vhit[0]) + (0 if before else 1)) if len(vhit) else len(self.view)
        self.rows = np.insert(self.rows, dpos, ids)
        self.view = np.insert(self.view, vpos, ids)
        return RowsChange(ids.copy(), np.arange(dpos, dpos + n), np.arange(vpos, vpos + n), ids.copy())

    def data_positions(self, ids) -> np.ndarray:
        """Posizione (0-based) nei dati per ciascun row id."""
        pos = np.full(self.next_row_id, -1, dtype=np.int64)
        pos[self.rows] = np.arange(len(self.rows))
        return pos[np.asarray(ids, dtype=np.int64)]

    # ---- modifiche di valori
    def set_values(self, col: Column, ids, arr: pa.Array) -> "Change":
        """Prepara la modifica di più celle di una colonna (non applicata)."""
        ids = np.asarray(ids, dtype=np.int64)
        if isinstance(arr, pa.ChunkedArray):
            arr = arr.combine_chunks()
        if len(ids) > BULK_THRESHOLD:
            return ColumnReplace(self, col.key, self._column_with(col, ids, arr))
        return CellsChange(self, [(int(r), col.key, arr.slice(i, 1)) for i, r in enumerate(ids)])

    def _column_with(self, col: Column, ids: np.ndarray, arr: pa.Array,
                     new_type: Optional[pa.DataType] = None) -> Column:
        n = self.next_row_id
        cur = self.values(col, np.arange(n))
        idx = np.arange(n, dtype=np.int64)
        idx[ids] = n + np.arange(len(ids))
        data = pa.chunked_array([cur, arr], type=col.type).take(pa.array(idx)).combine_chunks()
        return Column(key=self.new_key(), name=col.name, type=new_type or col.type, nullable=col.nullable,
                      metadata=col.metadata, data=pa.chunked_array([data]), orig_type=col.orig_type,
                      origin=col.origin)

    def apply_cell_states(self, states) -> list:
        inverse = []
        for rid, ck, arr in states:
            d = self.edits.setdefault(ck, {})
            inverse.append((rid, ck, d.get(rid)))
            if arr is None:
                d.pop(rid, None)
                continue
            col = self.col(ck)
            if col is not None:
                if rid < col.n_src:
                    if self.values(col, [rid], with_edits=False).equals(arr):
                        d.pop(rid, None)
                        continue
                elif arr.null_count == len(arr):
                    d.pop(rid, None)
                    continue
            d[rid] = arr
        inverse.reverse()
        return inverse

    # ---- colonne: operazioni
    def cast_column(self, col: Column, new_type: pa.DataType) -> Column:
        """Nuova colonna convertita al tipo richiesto (non installata)."""
        n = self.next_row_id
        alive = np.zeros(n, dtype=bool)
        alive[self.rows] = True
        ids = np.where(alive, np.arange(n), SENTINEL)
        vals = self.values(col, ids)
        new = self._cast_values(vals, new_type, alive)
        if not col.nullable and new.null_count > (n - int(alive.sum())):
            raise EditorError(tr("La colonna è obbligatoria (NOT NULL) ma la conversione produce valori NULL."))
        return Column(key=self.new_key(), name=col.name, type=new_type, nullable=col.nullable,
                      metadata=col.metadata, data=pa.chunked_array([new]), origin=col.origin)

    def _cast_values(self, vals: pa.Array, t: pa.DataType, alive: np.ndarray) -> pa.Array:
        src = vals
        if is_string(vals.type) and not is_string(t):
            src = _normalize_strings(vals, t)
        try:
            return pc.cast(src, t, safe=True)
        except _ARROW_ERRORS as first:
            # individua i valori problematici blocco per blocco (veloce anche su milioni di righe)
            errors = []
            out = []
            step = 8192
            for start in range(0, len(src), step):
                blk = src.slice(start, step)
                try:
                    out.append(pc.cast(blk, t, safe=True))
                    continue
                except _ARROW_ERRORS:
                    pass
                pieces = []
                for i in range(len(blk)):
                    one = blk.slice(i, 1)
                    try:
                        pieces.append(pc.cast(one, t, safe=True))
                    except _ARROW_ERRORS:
                        conv = None
                        if is_string(vals.type):
                            try:
                                conv = parse_value(vals[start + i].as_py(), t)
                            except ParseError:
                                conv = None
                        if conv is None:
                            if alive[start + i]:
                                errors.append(start + i)
                            conv = pa.nulls(1, t)
                        pieces.append(conv)
                    if len(errors) >= 10:
                        break
                if len(errors) >= 10:
                    break
                out.append(pa.concat_arrays(pieces))
            if errors:
                pos = self.data_positions(np.array(errors))
                sample = format_array(vals.take(pa.array(errors)))
                lines = [tr("  riga {0}: «{1}»", p + 1, _short(str(v))) for p, v in zip(pos, sample)]
                raise EditorError(tr("Conversione a {0} impossibile: alcuni valori non sono convertibili (o perderebbero "
                                     "dati).\n", t) + "\n".join(lines) +
                                  ("\n  ..." if len(errors) >= 10 else "")) from None
            if not out:
                raise EditorError(tr("Conversione a {0} non supportata: {1}", t, first)) from None
            return pa.concat_arrays(out)

    # ---- vista: ordinamento e filtri
    def filter_mask(self, f: Filter, ids: np.ndarray) -> np.ndarray:
        if f.op == "rows":
            return np.isin(ids, f.rows)
        if f.col_key is None:
            m = np.zeros(len(ids), dtype=bool)
            for c in self.columns:
                if is_vector_type(c.type):      # nessuno cerca testo dentro un embedding
                    continue
                m |= self._contains(c, ids, f.text, f.case_sensitive)
            return ~m if f.op == "not_contains" else m
        col = self.col(f.col_key)
        if col is None:
            return np.ones(len(ids), dtype=bool)
        vals = self.values(col, ids)
        if f.op == "is_null":
            return vals.is_null().to_numpy(zero_copy_only=False)
        if f.op == "not_null":
            return vals.is_valid().to_numpy(zero_copy_only=False)
        if f.op in ("contains", "not_contains"):
            m = self._contains(col, ids, f.text, f.case_sensitive, vals)
            return ~m if f.op == "not_contains" else m
        if is_nested(col.type):
            raise EditorError(tr("Per le colonne annidate sono disponibili solo «contiene» e «è NULL»."))
        if is_string(col.type):
            rhs = pa.scalar(f.text, col.type)
            if not f.case_sensitive:
                vals, rhs = pc.utf8_lower(vals), pa.scalar(f.text.lower(), col.type)
        else:
            try:
                rhs = parse_value(f.text, col.type)[0]
            except ParseError as e:
                raise EditorError(tr("Valore del filtro non valido: {0}", e)) from None
            if not rhs.is_valid:
                raise EditorError(tr("Per cercare i NULL usa l'operatore «è NULL»."))
        fn = {"=": pc.equal, "!=": pc.not_equal, ">": pc.greater, ">=": pc.greater_equal,
              "<": pc.less, "<=": pc.less_equal}[f.op]
        return fn(vals, rhs).fill_null(False).to_numpy(zero_copy_only=False)

    def _contains(self, col: Column, ids, text: str, cs: bool, vals=None) -> np.ndarray:
        if vals is None:
            vals = self.values(col, ids)
        s = string_array(vals)
        return pc.match_substring(s, text, ignore_case=not cs).fill_null(False).to_numpy(zero_copy_only=False)

    def sort_order(self, col: Column, ids: np.ndarray, descending: bool) -> np.ndarray:
        if is_nested(col.type):
            raise EditorError(tr("La colonna «{0}» ({1}) non è ordinabile.", col.name, col.type))
        vals = self.values(col, ids)
        order = "descending" if descending else "ascending"
        if is_string(col.type):
            tbl = pa.table({"k": pc.utf8_lower(vals), "v": vals})
            idx = pc.sort_indices(tbl, sort_keys=[("k", order), ("v", order)], null_placement="at_end")
        else:
            idx = pc.array_sort_indices(vals, order=order, null_placement="at_end")
        return idx.to_numpy()

    def refresh_view(self):
        ids = self.rows
        self.filters = [f for f in self.filters if f.col_key is None or self.col(f.col_key)]
        for f in self.filters:
            ids = ids[self.filter_mask(f, ids)]
        if self.sort and self.col(self.sort[0]) is None:
            self.sort = None
        if self.sort:
            ids = ids[self.sort_order(self.col(self.sort[0]), ids, self.sort[1])]
        self.view = np.array(ids, dtype=np.int64, copy=True)

    def sorted_rows(self) -> np.ndarray:
        if not self.sort:
            return self.rows.copy()
        col = self.col(self.sort[0])
        return self.rows[self.sort_order(col, self.rows, self.sort[1])]

    # ---- ricerca e sostituzione
    def find_all(self, text: str, col_keys=None, case_sensitive: bool = False) -> np.ndarray:
        """Celle che contengono text, in ordine di lettura: array (k, 2) di (posizione vista, colonna)."""
        hits = []
        for ci, c in enumerate(self.columns):
            if (col_keys is not None and c.key not in col_keys) or (col_keys is None and is_vector_type(c.type)):
                continue
            pos = np.nonzero(self._contains(c, self.view, text, case_sensitive))[0]
            if len(pos):
                hits.append(np.column_stack([pos, np.full(len(pos), ci)]))
        if not hits:
            return np.zeros((0, 2), dtype=np.int64)
        h = np.concatenate(hits)
        return h[np.lexsort((h[:, 1], h[:, 0]))]

    def replace_all(self, find: str, repl: str, col_keys=None, case_sensitive: bool = False):
        """Sostituzione nelle colonne di testo, righe visibili. Ritorna (Change|None, conteggio)."""
        changes, count = [], 0
        for c in self.columns:
            if not is_string(c.type) or (col_keys is not None and c.key not in col_keys):
                continue
            vals = self.values(c, self.view)
            if case_sensitive:
                new = pc.replace_substring(vals, find, repl)
            else:
                pattern = "(?i)" + re.sub(r"([\\.^$|?*+()\[\]{}/\-])", r"\\\1", find)
                new = pc.replace_substring_regex(vals, pattern, repl.replace("\\", "\\\\"))
            changed = pc.not_equal(vals, new).fill_null(False).to_numpy(zero_copy_only=False)
            pos = np.nonzero(changed)[0]
            if len(pos):
                count += len(pos)
                changes.append(self.set_values(c, self.view[pos], new.take(pa.array(pos))))
        if not changes:
            return None, 0
        return (changes[0] if len(changes) == 1 else Compound(changes)), count

    # ---- statistiche
    def aggregate(self, col: Column, ids) -> dict:
        vals = self.values(col, ids)
        out = {"count": len(vals), "nulls": vals.null_count}
        t = col.type
        if is_numeric(t) and len(vals) > vals.null_count:
            f = vals if pa.types.is_floating(t) else pc.cast(vals, pa.float64(), safe=False)
            out.update(sum=pc.sum(f).as_py(), mean=pc.mean(f).as_py(),
                       min=pc.min(vals).as_py(), max=pc.max(vals).as_py())
        return out

    def profile(self, col: Column) -> dict:
        vals = self.values(col, self.rows)
        t = col.type
        out = {"Righe": len(vals), "NULL": vals.null_count}
        if is_nested(t) or len(vals) == vals.null_count:
            return out
        try:
            out["Valori distinti"] = pc.count_distinct(vals).as_py()
        except _ARROW_ERRORS:
            pass
        if not is_binary(t) and not pa.types.is_boolean(t):
            try:
                mm = pc.min_max(vals)
                for label, key in (("Minimo", "min"), ("Massimo", "max")):
                    i = pc.index(vals, mm[key]).as_py()
                    if i >= 0:
                        out[label] = format_array(vals.slice(i, 1))[0]
            except _ARROW_ERRORS:
                pass
        if is_numeric(t):
            f = vals if pa.types.is_floating(t) else pc.cast(vals, pa.float64(), safe=False)
            out["Media"] = pc.mean(f).as_py()
            out["Somma"] = pc.sum(f).as_py()
        try:
            vc = pc.value_counts(vals)
            counts = vc.field("counts").to_numpy()
            top = np.argsort(-counts, kind="stable")[:10]
            labels = format_array(vc.field("values").take(pa.array(top)))
            out["_top"] = [(lab, int(counts[i])) for lab, i in zip(labels, top)]
        except _ARROW_ERRORS:
            pass
        return out

    # ---- salvataggio
    def output_schema(self) -> pa.Schema:
        md = dict(self.schema_metadata)
        if self.signature() != self.original_signature:
            md.pop(b"pandas", None)      # metadati pandas non più coerenti
        return pa.schema([c.output_field() for c in self.columns], metadata=md or None)

    def _batch(self, ids: np.ndarray, schema: pa.Schema) -> pa.Table:
        arrays = []
        for c, f in zip(self.columns, schema):
            a = self.values(c, ids)
            if pa.types.is_dictionary(f.type) and not pa.types.is_dictionary(a.type):
                a = pc.dictionary_encode(a).cast(f.type)
            arrays.append(a)
        return pa.Table.from_arrays(arrays, schema=schema)

    def to_table(self) -> pa.Table:
        if not self.columns:
            raise EditorError(tr("Il file deve avere almeno una colonna."))
        return self._batch(self.rows, self.output_schema())

    def validate(self) -> list:
        problems = []
        if not self.columns:
            problems.append(tr("Il file deve avere almeno una colonna."))
        names = Counter(c.name for c in self.columns)
        for n, k in names.items():
            if k > 1:
                problems.append(tr("Nome di colonna duplicato: «{0}».", n))
            if not n.strip():
                problems.append(tr("Esiste una colonna senza nome."))
        for c in self.columns:
            if c.nullable:
                continue
            vals = self.values(c, self.rows)
            if vals.null_count:
                pos = np.nonzero(vals.is_null().to_numpy(zero_copy_only=False))[0][:5]
                rows = ", ".join(str(p + 1) for p in pos)
                problems.append(tr("La colonna obbligatoria «{0}» ha {1} valori NULL (righe {2}{3}).", c.name, vals.null_count, rows, ', ...' if vals.null_count > 5 else ''))
        for p in self.key_problems(new_rows_may_be_null=False):
            problems.append(tr("Colonna chiave «{0}»: {1}.", self.key_column().name, p))
        return problems

    @property
    def file(self) -> Optional[str]:
        """Il file su cui scrive Salva: un Parquet o un JSONL. None se il documento non ne ha ancora uno."""
        return self.info.path if self.info else self.source.path if self.source else None

    def broken_rows(self, ids=None) -> np.ndarray:
        """Righe del JSONL che non sono oggetti JSON: hanno solo il testo, non i valori."""
        ids = self.rows if ids is None else np.asarray(ids, dtype=np.int64)
        return ids[np.isin(ids, list(self.source.broken))] if self.source and self.source.broken else ids[:0]

    def valid_rows(self, ids=None) -> np.ndarray:
        ids = self.rows if ids is None else np.asarray(ids, dtype=np.int64)
        return ids[~np.isin(ids, list(self.source.broken))] if self.source and self.source.broken else ids

    def changed_on_disk(self, path: Optional[str] = None) -> bool:
        """Vero se il file aperto e' stato riscritto da un altro programma. Un file sparito non conta."""
        if self.file is None or self.disk_stamp is None or (path and not safety.same_path(path, self.file)):
            return False
        now = safety.stamp(self.file)
        return now is not None and now != self.disk_stamp

    def _backup(self, path: str, external: bool):
        """.bak = file com'era all'inizio della sessione: i salvataggi successivi non lo toccano."""
        name = os.path.normcase(os.path.realpath(path))
        if external:
            safety.copy_atomic(path, path + ".external.bak")
        elif name not in self.backed_up:
            safety.copy_atomic(path, path + ".bak")
        self.backed_up.add(name)

    def write_file(self, path: str, write: Callable[[str], None], backup: bool, overwrite_external: bool) -> str:
        """Sostituisce path in un colpo solo. write(file temporaneo) scrive e verifica. Ritorna il percorso assoluto."""
        problems = self.validate()
        if problems:
            raise EditorError(tr("Impossibile salvare:\n• ") + "\n• ".join(problems[:20]))
        kind = safety.table_format(path)
        if kind or self.read_only:
            raise EditorError(tr("Questa cartella è una tabella {0}: scrivere qui un file può danneggiarla. Scegli "
                                 "un'altra cartella.", kind or self.read_only))
        changed = EditorError(tr("Il file è stato modificato da un altro programma dopo l'apertura. Non è stato "
                                 "sovrascritto."))
        if self.changed_on_disk(path) and not overwrite_external:
            raise changed
        path = os.path.abspath(path)
        target = safety.real_target(path)
        if safety.not_writable(target):
            raise EditorError(tr("Il file è in sola lettura: cambiane i permessi o usa «Salva con nome»."))
        tmp = os.path.join(os.path.dirname(target), f".{os.path.basename(target)}.{os.getpid()}.tmp")
        try:
            if os.path.exists(target):
                safety.private_tmp(tmp)
            write(tmp)
            external = self.changed_on_disk(path)       # ricontrolla: la scrittura puo' durare a lungo
            if external and not overwrite_external:
                raise changed
            if backup and os.path.exists(path):
                self._backup(path, external)
            if os.path.exists(target):
                safety.copy_owner(target, tmp)
            try:
                os.replace(tmp, target)
            except PermissionError:
                raise EditorError(tr("Impossibile sostituire il file: probabilmente è aperto in un altro programma (Excel, "
                                     "Power BI, un altro editor...). Chiudilo e riprova.\n"
                                     "Il file originale non è stato modificato.")) from None
        except BaseException:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise
        self.mark_saved()
        return path

    def save(self, path: str, codec: Optional[str] = None, backup: bool = True, overwrite_external: bool = False,
             progress: Optional[Callable[[int, int], None]] = None) -> FileInfo:
        """Scrive un Parquet. Per un JSONL c'e' jsonl.save."""
        if len(self.broken_rows()):
            raise EditorError(tr("Le righe JSONL non valide non possono entrare in un file Parquet: correggile o eliminale."))
        info = self.info
        codec = codec or (info.main_codec if info else "snappy")
        version = info.format_version if info and info.format_version in ("1.0", "2.4", "2.6") else "2.6"
        int96 = bool(info and info.int96)
        rg = info.row_group_rows if info and info.num_row_groups > 1 and info.row_group_rows else 1_048_576
        n = len(self.rows)
        steps = max(1, -(-n // rg))

        def write(tmp: str):
            schema = self.output_schema()
            with pq.ParquetWriter(tmp, schema, compression=codec, version=version,
                                  use_deprecated_int96_timestamps=int96, write_statistics=True) as w:
                for i, start in enumerate(range(0, n, rg)):
                    w.write_table(self._batch(self.rows[start:start + rg], schema), row_group_size=rg)
                    if progress:
                        progress(i + 1, steps)
            with pa.OSFile(tmp, "rb") as fh:
                written = pq.ParquetFile(fh).metadata.num_rows
            if written != n:
                raise EditorError(tr("Verifica fallita: scritte {0} righe invece di {1}. Il file originale non è stato "
                                     "toccato.", written, n))
        path = self.write_file(path, write, backup, overwrite_external)
        self.info = inspect(path)
        self.disk_stamp = safety.stamp(path)
        if self.source:
            self.source.path = None         # da qui in poi il documento e' il Parquet
        return self.info

    def export_csv(self, path: str, excel_it: bool = False, ids=None):
        """CSV della vista corrente. excel_it: separatore ';', virgola decimale, BOM UTF-8."""
        ids = self.view if ids is None else np.asarray(ids)
        delim = ";" if excel_it else ","
        comma_cols = [excel_it and (pa.types.is_floating(c.type) or pa.types.is_decimal(c.type))
                      for c in self.columns]
        with open(path, "w", newline="", encoding="utf-8-sig" if excel_it else "utf-8") as fh:
            w = csv.writer(fh, delimiter=delim)
            w.writerow([c.name for c in self.columns])
            for start in range(0, len(ids), 50_000):
                chunk = ids[start:start + 50_000]
                cols = []
                for c, cc in zip(self.columns, comma_cols):
                    vals = format_array(self.values(c, chunk))
                    if cc:
                        vals = [None if v is None else v.replace(".", ",") for v in vals]
                    cols.append(vals)
                for row in zip(*cols):
                    w.writerow(["" if v is None else v for v in row])


def _normalize_strings(vals: pa.Array, t: pa.DataType) -> pa.Array:
    """Rende digeribili al cast vettoriale i formati 'umani' (date italiane, virgola decimale...)."""
    s = pc.utf8_trim_whitespace(vals.cast(pa.string()))
    s = pc.if_else(pc.equal(s, ""), pa.scalar(None, pa.string()), s)
    if pa.types.is_date(t) or pa.types.is_timestamp(t):
        s = normalize_dates(s, FORMATS.date_order, "/.")
    elif pa.types.is_integer(t):
        s = unspace_all(s)
    elif pa.types.is_floating(t) or pa.types.is_decimal(t):
        s = unspace_all(s)
        if FORMATS.decimal_comma:
            s = pc.replace_substring_regex(s, r"^([-+]?\d*),(\d+)$", r"\1.\2")
        else:
            thousands = pc.match_substring_regex(s, r"^[-+]?\d{1,3}(,\d{3})+(\.\d*)?$")
            s = pc.if_else(thousands, pc.replace_substring(s, ",", ""), s)
    elif pa.types.is_boolean(t):
        low = pc.utf8_lower(s)
        s = pc.replace_substring_regex(low, r"^(sì|sí|si|s|vero|v|verdadero|yes|y|t|x|on|да|истина)$", "true")
        s = pc.replace_substring_regex(s, r"^(no|n|falso|f|off|нет|ложь)$", "false")
    return s


# ------------------------------------------------------------------ change

class Change:
    structural = False      # True: richiede il reset completo della griglia

    def apply(self):
        raise NotImplementedError

    def revert(self):
        raise NotImplementedError


class CellsChange(Change):
    def __init__(self, store: DataStore, states: list):
        self.store, self.states, self.inverse = store, states, None

    def apply(self):
        self.inverse = self.store.apply_cell_states(self.states)

    def revert(self):
        self.store.apply_cell_states(self.inverse)

    def cells(self):
        return [(r, k) for r, k, _ in self.states]


class ColumnReplace(Change):
    structural = True

    def __init__(self, store: DataStore, old_key: int, new: Column):
        self.store, self.old_key, self.new, self.old = store, old_key, new, None

    def apply(self):
        i = self.store.col_index(self.old_key)
        self.old = self.store.columns[i]
        self.store.columns[i] = self.new
        self.store._reindex()
        self._fix_view_state(self.old.key, self.new.key)

    def revert(self):
        i = self.store.col_index(self.new.key)
        self.store.columns[i] = self.old
        self.store._reindex()
        self._fix_view_state(self.new.key, self.old.key)

    def _fix_view_state(self, a: int, b: int):
        st = self.store
        if st.key_col == a:
            st.key_col = b
        if st.sort and st.sort[0] == a:
            st.sort = (b, st.sort[1])
        for f in st.filters:
            if f.col_key == a:
                f.col_key = b


class ColumnAdd(Change):
    structural = True

    def __init__(self, store: DataStore, col: Column, pos: int):
        self.store, self.colobj, self.pos = store, col, pos

    def apply(self):
        self.store.columns.insert(self.pos, self.colobj)
        self.store._reindex()

    def revert(self):
        self.store.columns.pop(self.store.col_index(self.colobj.key))
        self.store._reindex()


class ColumnRemove(Change):
    structural = True

    def __init__(self, store: DataStore, key: int):
        self.store, self.key, self.pos, self.colobj = store, key, None, None

    def apply(self):
        self.pos = self.store.col_index(self.key)
        self.colobj = self.store.columns.pop(self.pos)
        self.store._reindex()

    def revert(self):
        self.store.columns.insert(self.pos, self.colobj)
        self.store._reindex()


class ColumnRename(Change):
    structural = True

    def __init__(self, store: DataStore, key: int, new_name: str):
        self.store, self.key = store, key
        self.new_name = store.check_name(new_name, exclude_key=key)
        self.old_name = store.col(key).name

    def apply(self):
        self.store.col(self.key).name = self.new_name

    def revert(self):
        self.store.col(self.key).name = self.old_name


class ColumnMove(Change):
    structural = True

    def __init__(self, store: DataStore, key: int, new_pos: int):
        self.store, self.key, self.new_pos, self.old_pos = store, key, new_pos, None

    def apply(self):
        self.old_pos = self.store.col_index(self.key)
        c = self.store.columns.pop(self.old_pos)
        self.store.columns.insert(self.new_pos, c)

    def revert(self):
        c = self.store.columns.pop(self.store.col_index(self.key))
        self.store.columns.insert(self.old_pos, c)


class RowsInsert(Change):
    structural = True

    def __init__(self, store: DataStore, ids: np.ndarray, anchor: Optional[int], before: bool = False):
        self.store, self.ids, self.anchor, self.before, self.change = store, ids, anchor, before, None

    def apply(self):
        if self.change is None:
            self.change = self.store._insert_rows(self.ids, self.anchor, self.before)
        else:
            self.store._restore_rows(self.change)

    def revert(self):
        self.store._remove_rows(self.ids)


class RowsDelete(Change):
    structural = True

    def __init__(self, store: DataStore, ids):
        self.store, self.ids, self.change = store, np.asarray(ids, dtype=np.int64), None

    def apply(self):
        self.change = self.store._remove_rows(self.ids)

    def revert(self):
        self.store._restore_rows(self.change)


class RowsReorder(Change):
    structural = True

    def __init__(self, store: DataStore, new_rows: np.ndarray):
        self.store, self.new_rows, self.old_rows = store, new_rows, None

    def apply(self):
        self.old_rows = self.store.rows
        self.store.rows = self.new_rows.copy()

    def revert(self):
        self.store.rows = self.old_rows


class Compound(Change):
    def __init__(self, changes: list):
        self.changes = changes
        self.structural = any(c.structural for c in changes)

    def apply(self):
        for c in self.changes:
            c.apply()

    def revert(self):
        for c in reversed(self.changes):
            c.revert()

    def cells(self):
        out = []
        for c in self.changes:
            if isinstance(c, CellsChange):
                out.extend(c.cells())
        return out


def duplicate_rows(store: DataStore, src_ids: np.ndarray) -> Change:
    ids = store.allocate_row_ids(len(src_ids))
    if store.source:
        for old, new in zip(src_ids, ids):
            store.source.copy_row(int(old), int(new))
    changes: list[Change] = [RowsInsert(store, ids, int(src_ids[-1]))]
    for c in store.columns:
        if c.key != store.key_col:          # una chiave copiata sarebbe un duplicato: resta da compilare
            changes.append(store.set_values(c, ids, store.values(c, src_ids)))
    return Compound(changes)


def touches(change: Change, key: int) -> bool:
    """Vero se la modifica scrive valori nella colonna indicata."""
    if isinstance(change, Compound):
        return any(touches(c, key) for c in change.changes)
    if isinstance(change, CellsChange):
        return any(k == key for _, k, _ in change.states)
    return isinstance(change, ColumnReplace) and key in (change.old_key, change.new.key)


def adds_column(change: Change) -> bool:
    return isinstance(change, ColumnAdd) or (isinstance(change, Compound) and any(adds_column(c) for c in change.changes))
