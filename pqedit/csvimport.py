"""Importazione CSV: rilevamento del formato, anteprima, inferenza dei tipi e conversione verificata.

Pensato per i CSV reali, compresi quelli dell'Excel italiano: separatore ';', virgola decimale,
date gg/mm/aaaa, codifica Windows-1252, riga "sep=;", testo Unicode (UTF-16) di Excel.
"""
from __future__ import annotations

import codecs
import csv
import io
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Callable, Optional

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.csv as pacsv

from . import core
from .core import EditorError, Formats, ParseError, _ARROW_ERRORS, _short, is_string, normalize_dates, parse_value
from .i18n import tr

DELIMITERS = [",", ";", "\t", "|"]
# testi che nelle colonne NON di testo significano "valore mancante"
NULL_TOKENS = ["", "NULL", "null", "Null", "NA", "N/A", "n/a", "#N/A", "N/D", "n/d", "ND", "nd", "-", "--"]
_BOOL_WORDS = {"true", "false", "vero", "falso", "sì", "si", "no", "yes"}
_INT = re.compile(r"[-+]?\d+")
_LEADING_ZERO = re.compile(r"[-+]?0\d")
_SAMPLE_BYTES = 4 * 1024 * 1024


@dataclass
class CsvOptions:
    encoding: str = "utf-8"
    delimiter: str = ","
    header: bool = True
    decimal_comma: bool = False
    date_order: str = "dmy"           # "dmy", "mdy" o "" = rifiuta le date ambigue
    empty_is_null: bool = True        # colonne di testo: cella vuota = NULL
    invalid_to_null: bool = False     # valori non convertibili = NULL invece di fermarsi
    skip_lines: int = 0               # righe iniziali da saltare (es. "sep=;")


@dataclass
class CsvPreview:
    options: CsvOptions
    names: list
    columns: list                     # pa.Array di stringhe (campione)
    types: list                       # tipi dedotti
    rows: int
    truncated: bool                   # il campione non copre tutto il file
    ambiguous_dates: bool = False     # colonne rimaste testo perche' l'ordine giorno/mese non e' noto


@dataclass
class ColumnSpec:
    csv_index: int
    name: str
    type: pa.DataType
    nullable: bool = True


@dataclass
class ImportReport:
    rows: int = 0
    short_rows: int = 0
    long_rows: list = field(default_factory=list)
    nullified: dict = field(default_factory=dict)
    lost_zeros: dict = field(default_factory=dict)

    def notes(self) -> list:
        out = []
        if self.short_rows:
            out.append(tr("{0} righe avevano meno campi delle intestazioni: completate con celle vuote.", self.short_rows))
        if self.long_rows:
            first = ", ".join(str(r) for r in self.long_rows[:5])
            out.append(tr("{0} righe avevano campi in più, che sono stati ignorati (righe {1}{2}).", len(self.long_rows), first, ', ...' if len(self.long_rows) > 5 else ''))
        for name, n in self.lost_zeros.items():
            out.append(tr("«{0}»: {1} valori avevano zeri iniziali, persi nella conversione a numero. Se sono "
                          "codici, reimporta la colonna come «Testo».", name, n))
        for name, n in self.nullified.items():
            out.append(tr("«{0}»: {1} valori non validi importati come NULL.", name, n))
        return out


# ------------------------------------------------------------------ lettura grezza

def _read_head(path: str, n: int = _SAMPLE_BYTES) -> tuple[bytes, bool]:
    with open(path, "rb") as f:
        raw = f.read(n + 1)
    return raw[:n], len(raw) > n


def _pyarrow_encoding(enc: str) -> str:
    return "utf8" if enc in ("utf-8", "utf-8-sig") else enc


def detect_encoding(raw: bytes) -> str:
    if raw.startswith(codecs.BOM_UTF8):
        return "utf-8-sig"
    if raw.startswith(codecs.BOM_UTF16_LE) or raw.startswith(codecs.BOM_UTF16_BE):
        return "utf-16"
    try:
        codecs.getincrementaldecoder("utf-8")().decode(raw, final=False)
        return "utf-8"
    except UnicodeDecodeError:
        return "cp1252"


def _decodes(path: str, enc: str) -> bool:
    dec = codecs.getincrementaldecoder(enc)()
    try:
        with open(path, "rb") as f:
            while chunk := f.read(1 << 20):
                dec.decode(chunk)
        dec.decode(b"", final=True)
        return True
    except UnicodeDecodeError:
        return False


def detect_file_encoding(path: str, head: bytes) -> str:
    """Come detect_encoding, ma verificata su tutto il file: il primo accento può essere molto avanti."""
    enc = detect_encoding(head)
    if enc == "utf-16":
        return enc
    for cand in (enc, "cp1252"):
        if _decodes(path, cand):
            return cand
    return "latin-1"        # accetta qualsiasi byte


def _decode(raw: bytes, enc: str, more: bool) -> str:
    dec = codecs.getincrementaldecoder(enc)(errors="replace")
    text = dec.decode(raw, final=not more)
    if text.startswith("\ufeff"):
        text = text[1:]
    if more:
        # taglia all'ultimo a capo fuori dalle virgolette (record completo)
        inside, cut = False, -1
        for i, ch in enumerate(text):
            if ch == '"':
                inside = not inside
            elif ch == "\n" and not inside:
                cut = i
        if cut >= 0:
            text = text[:cut + 1]
    return text


def _best_delimiter(lines: list) -> str:
    best, best_score = ",", -1.0
    for d in DELIMITERS:
        rows = [r for r in csv.reader(lines, delimiter=d) if r]
        if not rows:
            continue
        counts = Counter(len(r) for r in rows)
        width, freq = counts.most_common(1)[0]
        if width < 2:
            continue
        score = freq / len(rows) + width / 1000
        if score > best_score:
            best, best_score = d, score
    return best


def _looks_numeric(v: str) -> bool:
    v = v.strip()
    return bool(v) and bool(re.fullmatch(r"[-+]?[\d.,]+", v)) and any(ch.isdigit() for ch in v)


def sniff(path: str) -> CsvOptions:
    """Deduce codifica, separatore, intestazione e separatore decimale."""
    raw, more = _read_head(path, 256 * 1024)
    enc = detect_file_encoding(path, raw)
    text = _decode(raw, enc, more)
    lines = text.splitlines()[:200]
    opts = CsvOptions(encoding=enc)
    m = re.fullmatch(r'"?sep=(.)"?', lines[0].strip()) if lines else None
    if m:
        opts.delimiter, opts.skip_lines = m.group(1), 1
        lines = lines[1:]
    else:
        opts.delimiter = _best_delimiter(lines[:60])
    rows = [r for r in csv.reader(lines, delimiter=opts.delimiter) if r]
    if rows:
        first = rows[0]
        opts.header = all(c.strip() for c in first) and not any(_looks_numeric(c) for c in first)
    values = [c.strip() for r in rows[1:] for c in r]
    it_num = sum(1 for v in values if re.fullmatch(r"[-+]?\d{1,3}(\.\d{3})*,\d+|[-+]?\d+,\d+", v))
    en_num = sum(1 for v in values if re.fullmatch(r"[-+]?\d{1,3}(,\d{3})*\.\d+|[-+]?\d+\.\d+", v))
    opts.decimal_comma = it_num > en_num or (it_num == en_num and opts.delimiter == ";")
    # un numero oltre 12 rivela l'ordine giorno/mese; senza prove si usa quello dell'interfaccia
    dates = re.findall(r"(?<!\d)(\d{1,2})[/\-](\d{1,2})[/\-]\d{4}(?!\d)", text)
    pairs = {(int(a), int(b)) for a, b in dates}
    dmy = any(12 < a <= 31 and 1 <= b <= 12 for a, b in pairs)
    mdy = any(1 <= a <= 12 < b <= 31 for a, b in pairs)
    if dmy and mdy:
        opts.date_order = ""
    elif dmy or mdy:
        opts.date_order = "dmy" if dmy else "mdy"
    else:
        opts.date_order = core.FORMATS.date_order
    return opts


def unique_names(raw_names: list, n: int) -> list:
    out, seen = [], set()
    for i in range(n):
        base = (raw_names[i] if i < len(raw_names) else "").strip().lstrip("\ufeff") or tr("colonna_{0}", i + 1)
        name, k = base, 2
        while name in seen:
            name, k = f"{base}_{k}", k + 1
        seen.add(name)
        out.append(name)
    return out


def preview(path: str, opts: CsvOptions, max_rows: int = 5000) -> CsvPreview:
    raw, more = _read_head(path)
    text = _decode(raw, opts.encoding, more)
    reader = csv.reader(io.StringIO(text), delimiter=opts.delimiter)
    for _ in range(opts.skip_lines):
        next(reader, None)
    header = next(reader, []) if opts.header else []
    rows, truncated = [], more
    for r in reader:
        if not r:
            continue
        if len(rows) >= max_rows:
            truncated = True
            break
        rows.append(r)
    width = max([len(header)] + [len(r) for r in rows[:2000]] + [1])
    names = unique_names(header, width)
    cols = [pa.array([r[i] if i < len(r) else "" for r in rows], pa.string()) for i in range(width)]
    types = [infer_type(c, opts.decimal_comma, opts.date_order) for c in cols]
    unsure = not opts.date_order and any(is_string(t) and _all_slash_dates(c) for c, t in zip(cols, types))
    return CsvPreview(opts, names, cols, types, len(rows), truncated, unsure)


def _all_slash_dates(col: pa.Array) -> bool:
    vals = [v.strip() for v in col.to_pylist() if v.strip() not in NULL_TOKENS]
    return bool(vals) and all(re.match(r"\d{1,2}[/\-]\d{1,2}[/\-]\d{4}\b", v) for v in vals)


# ------------------------------------------------------------------ tipi

def normalize(s, t: pa.DataType, decimal_comma: bool, date_order: str = "dmy"):
    """Prepara testi 'umani' per il cast vettoriale verso il tipo t (non testo)."""
    s = pc.utf8_trim_whitespace(s)
    s = pc.if_else(pc.is_in(s, value_set=pa.array(NULL_TOKENS)), pa.scalar(None, pa.string()), s)
    if pa.types.is_floating(t) or pa.types.is_decimal(t) or pa.types.is_integer(t):
        if decimal_comma:
            thousands = pc.match_substring_regex(s, r"^[-+]?\d{1,3}(\.\d{3})+(,\d*)?$")
            s = pc.if_else(thousands, pc.replace_substring(s, ".", ""), s)
            s = pc.replace_substring(s, ",", ".")
        else:
            thousands = pc.match_substring_regex(s, r"^[-+]?\d{1,3}(,\d{3})+(\.\d*)?$")
            s = pc.if_else(thousands, pc.replace_substring(s, ",", ""), s)
        if pa.types.is_integer(t):
            s = pc.replace_substring_regex(s, r"^([-+]?\d+)\.0*$", r"\1")     # "12.00" -> 12
    elif pa.types.is_date(t) or pa.types.is_timestamp(t):
        s = normalize_dates(s, date_order, r"/.\-")
        s = pc.replace_substring(s, ",", ".")
    elif pa.types.is_boolean(t):
        low = pc.utf8_lower(s)
        s = pc.replace_substring_regex(low, r"^(sì|si|vero|yes|y|true|1|x)$", "true")
        s = pc.replace_substring_regex(s, r"^(no|falso|n|false|0)$", "false")
    return s


def _cast_ok(s, t, decimal_comma, date_order="dmy") -> bool:
    try:
        pc.cast(normalize(s, t, decimal_comma, date_order), t, safe=True)
        return True
    except _ARROW_ERRORS:
        return False


def infer_type(col: pa.Array, decimal_comma: bool, date_order: str = "dmy") -> pa.DataType:
    s = pc.utf8_trim_whitespace(col)
    vals = [v for v in s.to_pylist() if v not in NULL_TOKENS]
    if not vals:
        return pa.string()
    if all(_INT.fullmatch(v) for v in vals):
        # zeri iniziali (CAP, codici) o numeri troppo lunghi: restano testo
        if any(_LEADING_ZERO.match(v) for v in vals) or any(len(v.lstrip("+-")) > 18 for v in vals):
            return pa.string()
        return pa.int64()
    if all(v.lower() in _BOOL_WORDS for v in vals):
        return pa.bool_()
    arr = pa.array(vals, pa.string())
    if any(_INT.fullmatch(v) and _LEADING_ZERO.match(v) for v in vals):
        return pa.string()
    if any(ch.isdigit() for ch in vals[0]) and _cast_ok(arr, pa.float64(), decimal_comma):
        norm = [v for v in normalize(arr, pa.float64(), decimal_comma).to_pylist() if v is not None]
        if norm and all(_INT.fullmatch(v) for v in norm) and all(len(v.lstrip("+-")) <= 18 for v in norm):
            return pa.int64()          # es. "1.234" con virgola decimale = milleduecentotrentaquattro
        return pa.float64()
    if _cast_ok(arr, pa.date32(), decimal_comma, date_order):
        return pa.date32()
    for t in (pa.timestamp("us"), pa.timestamp("ns"), pa.timestamp("us", tz="UTC")):
        if _cast_ok(arr, t, decimal_comma, date_order):
            return t
    try:
        for v in vals[:200]:
            parse_value(v, pa.time64("us"))
        if all(re.fullmatch(r"\d{1,2}:\d{2}(:\d{2}([.,]\d+)?)?", v) for v in vals):
            return pa.time64("us")
    except ParseError:
        pass
    return pa.string()


def convert(s: pa.Array, t: pa.DataType, opts: CsvOptions, nullable: bool = True):
    """Converte un array di testi nel tipo t. Ritorna (array, [(indice, valore)], n_valori_annullati)."""
    if is_string(t):
        out = s
        if opts.empty_is_null:
            out = pc.if_else(pc.equal(s, ""), pa.scalar(None, pa.string()), s)
        out = out.cast(t)
    else:
        norm = normalize(s, t, opts.decimal_comma, opts.date_order)
        out = None
        try:
            out = pc.cast(norm, t, safe=True)
        except _ARROW_ERRORS:
            if pa.types.is_timestamp(t) and t.tz:
                try:
                    out = pc.assume_timezone(pc.cast(norm, pa.timestamp(t.unit)), t.tz)
                except _ARROW_ERRORS:
                    out = None
        if out is None:
            return _convert_slow(s, norm, t, opts, nullable)
    errors = []
    if not nullable and out.null_count:
        pos = np.nonzero(out.is_null().to_numpy(zero_copy_only=False))[0][:10]
        errors = [(int(i), "(vuoto)") for i in pos]
    return out, errors, 0


def _convert_slow(s, norm, t, opts, nullable):
    """Blocco per blocco, poi valore per valore solo dove serve: individua le righe problematiche."""
    pieces, errors, nullified = [], [], 0
    step = 8192
    for start in range(0, len(norm), step):
        blk = norm.slice(start, step)
        try:
            pieces.append(pc.cast(blk, t, safe=True))
            continue
        except _ARROW_ERRORS:
            pass
        one_by_one = []
        for i in range(len(blk)):
            try:
                one_by_one.append(pc.cast(blk.slice(i, 1), t, safe=True))
                continue
            except _ARROW_ERRORS:
                pass
            raw = s[start + i].as_py()
            try:
                one_by_one.append(parse_value(raw, t, fmt=Formats(opts.date_order, opts.decimal_comma)))
                continue
            except ParseError:
                pass
            if opts.invalid_to_null and nullable:
                nullified += 1
                one_by_one.append(pa.nulls(1, t))
            else:
                errors.append((start + i, raw))
                one_by_one.append(pa.nulls(1, t))
                if len(errors) >= 10:
                    return None, errors, nullified
        pieces.append(pa.concat_arrays(one_by_one))
    out = pa.concat_arrays(pieces) if pieces else pa.array([], t)
    if not nullable and out.null_count and not errors:
        pos = np.nonzero(out.is_null().to_numpy(zero_copy_only=False))[0][:10]
        errors = [(int(i), "(vuoto)") for i in pos]
    return out, errors, nullified


# ------------------------------------------------------------------ importazione

def _read_strings(path: str, opts: CsvOptions, names: list, used: list, report: ImportReport) -> pa.Table:
    bad = []

    def handler(row):
        bad.append(row)
        return "skip"

    try:
        tbl = pacsv.read_csv(
            path,
            read_options=pacsv.ReadOptions(encoding=_pyarrow_encoding(opts.encoding), column_names=names,
                                           skip_rows=opts.skip_lines + (1 if opts.header else 0),
                                           block_size=8 << 20),
            parse_options=pacsv.ParseOptions(delimiter=opts.delimiter, quote_char='"', double_quote=True,
                                             newlines_in_values=True, invalid_row_handler=handler),
            convert_options=pacsv.ConvertOptions(column_types={n: pa.string() for n in names},
                                                 strings_can_be_null=False, quoted_strings_can_be_null=False,
                                                 include_columns=[names[i] for i in used]))
    except (pa.ArrowInvalid, UnicodeError) as e:
        if isinstance(e, UnicodeError) or "invalid UTF8" in str(e):
            raise EditorError(tr("Il file contiene caratteri non validi per la codifica scelta ({0}).\n"
                                 "Nel dialogo di importazione prova un'altra codifica, di solito «Windows / ANSI "
                                 "(cp1252)».", opts.encoding)) from None
        raise EditorError(tr("Il file non è leggibile come CSV con queste impostazioni:\n{0}", e)) from None
    if not bad:
        return tbl
    # righe con un numero di campi diverso: rilettura tollerante (completa le corte, segnala le lunghe)
    data = {i: [] for i in used}
    width = len(names)
    first_line = opts.skip_lines + (1 if opts.header else 0) + 1
    with open(path, "r", encoding=opts.encoding, errors="replace", newline="") as f:
        reader = csv.reader(f, delimiter=opts.delimiter)
        for _ in range(opts.skip_lines + (1 if opts.header else 0)):
            next(reader, None)
        n = 0
        for r in reader:
            if not r:
                continue
            if len(r) < width:
                report.short_rows += 1
            elif len(r) > width:
                report.long_rows.append(first_line + n)
            for i in used:
                data[i].append(r[i] if i < len(r) else "")
            n += 1
    return pa.table({names[i]: pa.array(data[i], pa.string()) for i in used})


def import_csv(path: str, opts: CsvOptions, names: list, specs: list,
               progress: Optional[Callable[[int, int], None]] = None):
    """Legge il CSV e converte le colonne secondo specs. Ritorna (pa.Table, ImportReport)."""
    if not specs:
        raise EditorError(tr("Seleziona almeno una colonna da importare."))
    report = ImportReport()
    used = sorted({sp.csv_index for sp in specs})
    if progress:
        progress(0, len(specs) + 1)
    tbl = _read_strings(path, opts, names, used, report)
    report.rows = tbl.num_rows
    if progress:
        progress(1, len(specs) + 1)
    header_lines = opts.skip_lines + (1 if opts.header else 0)
    arrays, fields, problems = [], [], []
    for k, sp in enumerate(specs):
        col = tbl.column(names[sp.csv_index])
        chunks, offset, nul = [], 0, 0
        if pa.types.is_integer(sp.type) or pa.types.is_floating(sp.type) or pa.types.is_decimal(sp.type):
            z = pc.sum(pc.match_substring_regex(col, r"^\s*[-+]?0\d")).as_py()
            if z:
                report.lost_zeros[sp.name] = z
        for ch in (col.chunks or [pa.array([], pa.string())]):
            out, errs, n_null = convert(ch, sp.type, opts, sp.nullable)
            nul += n_null
            for i, v in errs:
                where = tr("riga {0}: ", offset + i + header_lines + 1)
                what = tr("valore mancante in colonna obbligatoria") if v == "(vuoto)" else tr("«{0}»", _short(str(v)))
                problems.append(tr("«{0}» → {1}, {2}{3}", sp.name, sp.type, where, what))
            if out is not None:
                chunks.append(out)
            offset += len(ch)
            if len(problems) >= 10:
                break
        if len(problems) >= 10:
            break
        if nul:
            report.nullified[sp.name] = nul
        if not problems:
            arrays.append(pa.chunked_array(chunks, type=sp.type))
            fields.append(pa.field(sp.name, sp.type, sp.nullable))
        if progress:
            progress(k + 2, len(specs) + 1)
    if problems:
        raise EditorError(tr("Importazione annullata: alcuni valori non sono convertibili nel tipo scelto.\n\n• ")
                          + "\n• ".join(problems[:10])
                          + tr("\n\nPer quelle colonne scegli il tipo «Testo», oppure attiva «Valori non validi → NULL»."))
    return pa.Table.from_arrays(arrays, schema=pa.schema(fields)), report


def examples(col: pa.Array, n: int = 3) -> str:
    seen = []
    for v in col.to_pylist():
        if v and v.strip() and v not in seen:
            seen.append(v)
            if len(seen) >= n:
                break
    return "  ·  ".join(_short(v.replace("\n", "⏎"), 28) for v in seen)

