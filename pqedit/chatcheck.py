"""Controllo di conversazioni ed embedding. Nessuna dipendenza da Qt e nessun accesso alla rete.

Legge le colonne con messaggi role/content (OpenAI) o from/value (ShareGPT), come lista di struct o come testo JSON,
e le colonne di vettori.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass
from typing import Callable, Optional

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc

from . import core, jsonl
from .fmt import fmt_int
from .i18n import tr
from .jsonl import LINE

BATCH = 2000
TEXT_BATCH = 50_000
SAMPLE = 200

ROLES = {"system": "system", "developer": "system", "user": "user", "human": "user", "assistant": "assistant",
         "gpt": "assistant", "model": "assistant", "chatgpt": "assistant", "ai": "assistant", "function_call": "assistant",
         "tool_call": "assistant", "tool": "tool", "function": "tool", "observation": "tool", "ipython": "tool",
         "tool_response": "tool"}
# colonne che contengono la risposta quando la conversazione si ferma alla domanda
REPLIES = {"chosen", "rejected", "completion", "response", "output", "answer"}
KINDS = ("roles", "empty", "answer", "tools", "format", "vector", "secret", "personal", "duplicate", "overlap")
# problemi di struttura: se riguardano piu' di meta' delle righe sono quasi sempre il formato scelto da chi ha fatto il file
SHAPE = {"no_role", "unknown_role", "system_late", "two_in_row", "starts_assistant", "empty", "no_answer", "tool_orphan",
         "tool_unanswered", "tool_no_name", "tool_bad_args", "tool_dup_id"}
MANY = 20           # sotto questo numero di righe si elencano comunque tutti


def kind_label(kind: str) -> str:
    return {"roles": tr("Ordine dei ruoli"), "empty": tr("Messaggio vuoto"), "answer": tr("Risposta mancante"),
            "tools": tr("Chiamata a strumento"), "format": tr("Formato"), "vector": tr("Embedding anomalo"), "secret": tr("Chiave o token"),
            "personal": tr("Dato personale"), "duplicate": tr("Riga duplicata"), "overlap": tr("Presente anche in un altro file")}[kind]


@dataclass(frozen=True)
class Issue:
    row_id: int
    col_key: int
    kind: str
    message: Optional[int]      # posizione del messaggio nella conversazione, da 0
    detail: str
    find: str = ""              # testo da evidenziare
    code: str = ""              # spiegazione in guide.TEXTS

    def ident(self) -> tuple:
        """Per ritrovare la stessa segnalazione dopo un nuovo controllo, anche se il messaggio si e' spostato."""
        return self.row_id, self.col_key, self.kind, "" if self.kind == "duplicate" else self.detail, self.find


def common_issues(issues: list, total: int) -> dict:
    """{(codice, colonna): righe} dei problemi di struttura, o dei dati personali fuori dalle conversazioni, presenti in piu' di meta' delle righe del file."""
    rows = {}
    for i in issues:
        if i.code in SHAPE or (i.kind in ("secret", "personal") and i.message is None):     # una colonna di email
            rows.setdefault((i.code, i.col_key), set()).add(i.row_id)
    return {k: len(v) for k, v in rows.items() if len(v) >= MANY and len(v) * 2 > total}


# ------------------------------------------------------------------ lettura

def message_keys(m: dict) -> tuple:
    if m.get("role") is None and "from" in m:
        return "from", "value"
    return "role", "text" if "content" not in m and "text" in m else "content"


def _is_chat(v) -> bool:
    return isinstance(v, list) and bool(v) and all(isinstance(m, dict) and isinstance(m.get(message_keys(m)[0]), str)
                                                   and message_keys(m)[1] in m for m in v)


def _loads(text: Optional[str]):
    try:
        return None if text is None else json.loads(text)
    except (ValueError, RecursionError):
        return None


def chat_columns(store: core.DataStore) -> list:
    """Colonne che contengono conversazioni."""
    out = []
    for c in store.columns:
        t = core.storage(c.type)
        if core.is_list_like(t) and pa.types.is_struct(t.value_type):
            names = {t.value_type.field(i).name for i in range(t.value_type.num_fields)}
            if {"role", "content"} <= names or {"role", "text"} <= names or {"from", "value"} <= names:
                out.append(c)
        elif core.is_string(t):
            texts = [s for s in core.format_array(store.values(c, store.rows[:SAMPLE])) if s and s.strip()]
            if texts and sum(_is_chat(_loads(s)) for s in texts if s.lstrip()[:1] == "[") * 2 >= len(texts):
                out.append(c)
    return out


def starter(store: core.DataStore, col: core.Column) -> list:
    """Due messaggi vuoti con gli stessi nomi di campo delle altre righe."""
    for text in core.format_array(store.values(col, store.rows[:SAMPLE])):
        v = _loads(text)
        if _is_chat(v):
            rk, ck = message_keys(v[0])
            return [{rk: "human", ck: ""}, {rk: "gpt", ck: ""}] if rk == "from" else [{rk: "user", ck: ""}, {rk: "assistant", ck: ""}]
    return [{"role": "user", "content": ""}, {"role": "assistant", "content": ""}]


def _text(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(p[k] for p in content if isinstance(p, dict) for k in ("text", "value") if isinstance(p.get(k), str))
    return ""


def _is_empty(content) -> bool:
    if isinstance(content, list):       # un'immagine o un'altra parte non testuale conta come contenuto
        return all(isinstance(p, dict) and p.get("type", "text") in ("text", "reasoning", None) for p in content) \
            and not _text(content).strip()
    return content is None or (isinstance(content, str) and not content.strip())


_TEXT_CALL = re.compile(r"<tool_call>(?:\s|\\n)*[{\[]")
_CALL_BLOCK = re.compile(r"<tool_call>((?:\s|\\n)*[{\[].*?)(?:</tool_call>|\Z)", re.S)


def _text_calls(text: str):
    """(testo, valore letto) di ogni chiamata scritta tra <tool_call> e </tool_call>; il valore e' None se non e' JSON."""
    for m in _CALL_BLOCK.finditer(text):
        body = m.group(1).strip()
        value = _loads(body)
        yield body, _loads(_quoted(body)) if value is None else value


def _named(call) -> bool:
    """Vero se la chiamata dice quale funzione usare: in name, in function.name o, come testo, in function."""
    fn = call.get("function", call) if isinstance(call, dict) else None
    name = fn.get("name") if isinstance(fn, dict) else fn
    return isinstance(name, str) and bool(name.strip())


def _quoted(body: str) -> str:
    """Il testo di una chiamata citata dentro una stringa JSON, dove ogni virgoletta ha la barra davanti."""
    try:
        return json.loads(f'"{body}"', strict=False) if '\\"' in body else ""
    except ValueError:
        return ""


def _part_call(content) -> bool:
    """Una chiamata scritta come parte del contenuto (LLaMA-Factory v1, Anthropic)."""
    return isinstance(content, list) and any(isinstance(p, dict) and p.get("type") in ("tool_call", "tool_use", "function_call")
                                             for p in content)


def _calls(m: dict, raw_role: str, content) -> list:
    """[(id, nome, argomenti)] delle chiamate contenute in un messaggio."""
    out = []
    calls = m.get("tool_calls")
    if isinstance(calls, str):
        calls = _loads(calls) or []
    for c in calls if isinstance(calls, list) else []:
        fn = c.get("function") if isinstance(c, dict) else None
        fn = fn if isinstance(fn, dict) else c if isinstance(c, dict) else {}
        out.append((c.get("id") if isinstance(c, dict) else None, fn.get("name"), fn.get("arguments")))
    fn = m.get("function_call")
    if isinstance(fn, dict):
        out.append((None, fn.get("name"), fn.get("arguments")))
    if raw_role in ("function_call", "tool_call"):      # LLaMA-Factory, ms-swift: la chiamata e' nel testo
        v = _loads(content) if isinstance(content, str) else content
        for fn in v if isinstance(v, list) and v else [v]:
            fn = fn if isinstance(fn, dict) else {}
            out.append((None, fn.get("name"), fn.get("arguments")))
    return out


# ------------------------------------------------------------------ chiavi e dati personali

_B = r"(?<![A-Za-z0-9])"
SECRETS = [(name, re.compile(p)) for name, p in (
    # la sola intestazione, citata in una spiegazione, non e' una chiave: dopo deve venire il contenuto
    ("private key", r"-----BEGIN [A-Z ]*PRIVATE KEY[A-Z ]*-----(?=(?:[^A-Za-z+/]|\\[nrt]){1,24}(?:(?:Proc-Type|DEK-Info)|[A-Za-z0-9+/]{40}))"),
    ("Anthropic", _B + r"sk-ant-[\w-]{20,}"),
    ("OpenAI", _B + r"sk-(?:(?:proj|svcacct|admin)-[\w-]{20,}|[A-Za-z0-9]{32,})"),
    ("AWS", _B + r"A[KS]IA[0-9A-Z]{16}(?![0-9A-Za-z])"),
    ("GitHub", _B + r"(?:gh[opsur]_[A-Za-z0-9]{36,}|github_pat_\w{22,})"),
    ("Hugging Face", _B + r"hf_[A-Za-z0-9]{30,}"),
    ("Slack", _B + r"xox[abeprs]-[A-Za-z0-9-]{10,}"),
    ("Google", _B + r"AIza[\w-]{35}(?![\w-])"),
    ("Stripe", _B + r"[rs]k_live_[0-9A-Za-z]{16,}"))]
_FAKE = re.compile(r"your|example|x{4}|dummy|fake|placeholder|redacted|\.\.\.|1234567890|abcdefgh", re.I)

_EMAIL = re.compile(r"(?<![\w.+-])[\w.+-]{1,64}@((?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,})\b")
_PHONE = re.compile(r"(?<![\w+])\+[1-9]\d{0,2}(?:[ ./-]?\(?\d{1,4}\)?){2,5}(?!\w)")
_MOBILE_IT = re.compile(r"(?<![\w+.,/-])3[2-9]\d([ ./-]?)\d{3} ?\d{3,4}(?![\w/-]|[.,]\d)")
_PHONE_WORD = re.compile(r"(?:tel|cell|phone|mobile|whatsapp|numero|móvil|тел)\w*\W{0,12}$", re.I)
_CF = re.compile(r"(?<!\w)[A-Z]{6}[0-9LMNP-V]{2}[A-EHLMPR-T][0-9LMNP-V]{2}[A-Z][0-9LMNP-V]{3}[A-Z](?!\w)", re.I)
# domini e nomi segnaposto, e caselle di un ufficio: non identificano una persona
_FAKE_DOMAIN = re.compile(r"(?:^|\.)(?:example[\w-]*|esempio|ejemplo|(?:your|acme)[\w-]*|(?:my|our|some|any|fake|test|sample)?-?(?:e-?mail|domain|company|website"
                          r"|organi[sz]ation|business|provider)(?:-?(?:address|name|domain))?)\.[a-z.]+$|\.(?:example|test|testing|invalid|local|localhost)$"
                          r"|\.(?:service|socket|target|timer|mount|slice|scope|device)$"        # systemd: getty@tty1.service
                          r"|^(?:users\.noreply\.github|openssh)\.com$")
_FAKE_USER = re.compile(r"example[\w.-]*|(?:your|my|tua|tuo)[._-]?(?:name|nome|e-?mail|user|address|account)[\w.-]*|(?:john|jane)[._-]?doe\d*|user(?:name)?\d*|e-?mail\d*"
                        r"|test(?:[._-]?user|er)?\d*|someone|somebody|foo|bar|x{3,}|\.+")
_OFFICE = {"info", "contact", "contacts", "contactus", "contatti", "support", "supporto", "help", "helpdesk", "sales", "admin",
           "administrator", "office", "noreply", "no-reply", "donotreply", "do-not-reply", "press", "media", "editor", "editorial",
           "editors", "news", "newsletter", "hello", "jobs", "careers", "recruiting", "hr", "marketing", "service", "services",
           "customerservice", "customersupport", "customercare", "webmaster", "postmaster", "hostmaster", "abuse", "privacy", "legal",
           "security", "billing", "accounts", "orders", "feedback", "team", "enquiries", "inquiries", "enquiry", "tips", "events",
           "reservations", "booking", "bookings", "registration", "mail", "general", "secretary", "segreteria", "amministrazione"}
_IBAN = re.compile(r"(?<!\w)[A-Z]{2}\d{2}(?: ?[A-Z0-9]){11,30}(?!\w)")
_IBAN_LEN = {"IT": 27, "SM": 27, "FR": 27, "ES": 24, "DE": 22, "GB": 22, "IE": 22, "CH": 21, "AT": 20, "NL": 18,
             "BE": 16, "PT": 25, "PL": 28, "RO": 24, "GR": 27, "LU": 20, "SE": 24, "DK": 18, "FI": 18, "MT": 31}
_CARD = re.compile(r"(?<![\w.,-])[3-6]\d{3}(?:[ -]?\d){9,15}(?![\w-]|[.,]\d)")
_CARD_SHAPE = re.compile(r"\d{15,16}|\d{4}([ -])\d{4}\1\d{4}\1\d{4}|\d{4}([ -])\d{6}\2\d{5}")
_CARD_ISSUER = re.compile(r"(?:4\d{3}|5[1-5]\d\d|6(?:011|2\d\d|4[4-9]\d|5\d\d))\d{12}|3[47]\d{13}")
_CF_ODD = dict(zip("0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ",
                   (1, 0, 5, 7, 9, 13, 15, 17, 19, 21, 1, 0, 5, 7, 9, 13, 15, 17, 19, 21, 2, 4, 18, 20, 11, 3, 6, 8, 12,
                    14, 16, 10, 22, 25, 24, 23)))


def _cf_ok(s: str) -> bool:
    s = s.upper()
    even = sum(int(c) if c.isdigit() else ord(c) - 65 for c in s[1:15:2])
    return (even + sum(_CF_ODD[c] for c in s[0:15:2])) % 26 == ord(s[15]) - 65


def _iban(s: str) -> Optional[str]:
    """L'IBAN all'inizio di s se le cifre di controllo tornano (il testo che segue puo' essere altro)."""
    want, n, end = _IBAN_LEN.get(s[:2]), 0, 0
    if want is None:
        return None
    for end, ch in enumerate(s, 1):
        n += ch != " "
        if n == want:
            break
    if n != want:
        return None
    c = s[:end].replace(" ", "")
    return s[:end] if int("".join(str(int(x, 36)) for x in c[4:] + c[:4])) % 97 == 1 else None


def _luhn(digits: str) -> bool:
    d = [int(c) for c in digits[::-1]]
    return sum(d[0::2]) % 10 == -sum(x * 2 - 9 * (x > 4) for x in d[1::2]) % 10


def find_secrets(text: str) -> list:
    """[(servizio, testo trovato)]"""
    out = []
    if not any(p in text for p in ("sk-", "k_live_", "IA", "gh", "github_pat_", "hf_", "xox", "AIza", "PRIVATE KEY")):
        return out
    for name, rx in SECRETS:
        for m in rx.finditer(text):
            if name == "private key" or not (_FAKE.search(m.group()) or len(set(m.group()[6:])) < 6):
                out.append((name, m.group()))
    return out


_ESCAPED = re.compile(r"u[0-9a-fA-F]{4}|[A-Za-z]")


_LINE_NUMBER = re.compile(r"\d+[-iac]@")


def _email(text: str, m) -> Optional[tuple]:
    """(inizio, indirizzo), o None. Toglie cio' che il codice mette davanti: un a capo scritto \\n, il + e il - di un diff."""
    a = m.start()
    if text[a - 1:a] == "\\":
        esc = _ESCAPED.match(text, a)
        a = esc.end() if esc else a
    while text[a] in "+-.":
        a += 1
    if _LINE_NUMBER.match(text, a) and (text[text.index("@", a) - 1] == "-" or text[m.end():m.end() + 1] == "("
                                        or "sed " in text[max(0, a - 80):a]):
        return None             # «37-@pytest.fixture» di grep, «89i@app.route(» di sed
    return (a, text[a:m.end()]) if text[a] != "@" and _real_email(text, a, text[a:m.end()], m.group(1)) else None


def _real_email(text: str, start: int, found: str, domain: str) -> bool:
    user = found[:-len(domain) - 1].lower()
    labels = domain.split(".")
    if not (labels[-1].islower() or labels[-1].isupper()) or (len(labels[-2]) == 1 and domain.lower() != "x.com"):
        return False        # «cache@v3.When»: il punto di una frase
    if user == "git" or user in _OFFICE or _FAKE_USER.fullmatch(user) or _FAKE_DOMAIN.search(domain.lower()):
        return False
    return not re.search(r"://[^\s/?]*$", text[max(0, start - 80):start])      # utente:password@host di un indirizzo


def _real_phone(text: str, m) -> bool:
    d = re.sub(r"\D", "", m.group())
    if not 9 <= len(d) <= 15 or re.search(r"123456789|987654321|(\d)\1{6}", d):
        return False
    if d[0] == "1" and (len(d) != 11 or d[1] in "01" or d[4] in "01" or "555" in (d[1:4], d[4:7])):
        return False        # Nord America: 555 e' riservato agli esempi, prefisso e centrale non cominciano con 0 o 1
    before = text[max(0, m.start() - 4):m.start()].rstrip(" ")[-1:]
    if before.isdigit() or before == "$" or (before == ")" and m.group()[1:].isdigit()):
        return False        # una somma
    return not re.match(r" ?[=*/^<>]", text[m.end():m.end() + 2])


def _real_card(s: str) -> bool:
    d = re.sub(r"\D", "", s)
    return bool(_CARD_SHAPE.fullmatch(s) and _CARD_ISSUER.fullmatch(d)) and len(set(d)) > 3 and _luhn(d)


def find_personal(text: str) -> list:
    """[(tipo, testo trovato)], senza sovrapposizioni."""
    found = []
    if "@" in text:
        found += [("email", *x) for x in (_email(text, m) for m in _EMAIL.finditer(text)) if x]
    for m in _CF.finditer(text):
        if re.search(r"\d", m.group()) and _cf_ok(m.group()):      # solo lettere: una parola composta
            found.append(("cf", m.start(), m.group()))
    for m in _IBAN.finditer(text):
        s = _iban(m.group())
        if s:
            found.append(("iban", m.start(), s))
    found += [("card", m.start(), m.group()) for m in _CARD.finditer(text) if _real_card(m.group())]
    found += [("phone", m.start(), m.group()) for m in _PHONE.finditer(text) if _real_phone(text, m)]
    for m in _MOBILE_IT.finditer(text):
        before, after = text[max(0, m.start() - 25):m.start()], text[m.end():m.end() + 3]
        alone = not (re.search(r"\d[ .,/-]*$", before) or re.match(r"[ .,/-]*\d", after))      # non una riga di numeri
        if _PHONE_WORD.search(before) or (m.group(1) and alone and len(re.sub(r"\D", "", m.group())) == 10):
            found.append(("phone", m.start(), m.group()))
    out, taken = [], []
    for kind, a, s in found:                    # nell'ordine sopra: un IBAN non e' anche una carta o un telefono
        if not any(a < e and b < a + len(s) for b, e in taken):
            taken.append((a, a + len(s)))
            out.append((kind, s))
    return out


# tutto cio' che find_secrets e find_personal possono trovare contiene almeno uno di questi pezzi: gli altri testi si saltano
MAYBE = (r"@|\d(?:[ ./()-]{0,3}\d){8}|[A-Z]{2}\d{2} ?[A-Z0-9]|(?i:[A-Z]{6}[0-9LMNP-V]{2}[A-EHLMPR-T][0-9LMNP-V]{2}[A-Z][0-9LMNP-V]{3}[A-Z])"
         r"|sk-|k_live_|gh[opsur]_|github_pat_|hf_|xox|AIza|PRIVATE KEY|A[KS]IA")
_MAYBE = re.compile(MAYBE)


def inspect_text(value, sure: bool = False) -> list:
    """[(tipo, None, descrizione, testo da evidenziare, codice)]: chiavi e dati personali fuori dalle conversazioni.

    sure: il testo contiene gia' almeno un pezzo di MAYBE."""
    out = []
    for s in _strings(value):
        if sure or _MAYBE.search(s):
            for x in _leaks(s):
                if (x := (x[0], None, *x[1:], x[0])) not in out:
                    out.append(x)
    return out


def _leaks(s: str) -> list:
    """[(tipo, descrizione, testo trovato)]"""
    return [("secret", tr("Possibile chiave privata") if service == "private key"
             else tr("Possibile chiave {0}: {1}", service, hit[:6] + "…"), hit) for service, hit in find_secrets(s)] \
        + [("personal", _personal_detail(kind, hit), hit) for kind, hit in find_personal(s)]


def _masked(kind: str, s: str) -> str:
    if kind == "email":
        name, _, domain = s.partition("@")
        return f"{name[:2]}…@{domain}"
    return s[:3] + "…" + s[-2:]


def _personal_detail(kind: str, s: str) -> str:
    shown = _masked(kind, s)
    return {"email": tr("Possibile email: {0}", shown), "phone": tr("Possibile telefono: {0}", shown),
            "cf": tr("Possibile codice fiscale: {0}", shown), "iban": tr("Possibile IBAN: {0}", shown),
            "card": tr("Possibile carta di pagamento: {0}", shown)}[kind]


def _strings(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for x in v.values():
            yield from _strings(x)
    elif isinstance(v, list):
        for x in v:
            yield from _strings(x)


# ------------------------------------------------------------------ una conversazione

def check_chat(value, column: str = "") -> list:
    """[(tipo, indice del messaggio, descrizione, testo da evidenziare)]"""
    return [x[:4] for x in inspect_chat(value, column)]


def inspect_chat(value, column: str = "") -> list:
    """Come check_chat, con in piu' il codice della spiegazione (guide.TEXTS)."""
    out = []

    def add(kind, code, i, detail, find=""):
        if (kind, i, detail, find, code) not in out:
            out.append((kind, i, detail, find, code))
    if value is None or value == []:
        add("format", "empty_chat", None, tr("Conversazione vuota o NULL"))
        return out
    if not isinstance(value, list) or not all(isinstance(m, dict) for m in value):
        add("format", "not_json", None, tr("Il contenuto non è una conversazione JSON valida"))
        return out
    name = column.lower()
    reply_only = name in ("chosen", "rejected", "completion", "response")     # puo' iniziare dalla risposta
    prev, pending, in_text, listed = None, [], False, False      # pending: (id, nome, messaggio); listed: chiamate nei campi
    order_ok = True
    for i, m in enumerate(value):
        rk, ck = message_keys(m)
        raw, content = m.get(rk), m.get(ck)
        for s in _strings({k: v for k, v in m.items() if k != rk}):
            for kind, detail, hit in _leaks(s):
                add(kind, kind, i, detail, hit)
        if not isinstance(raw, str):
            add("format", "no_role", i, tr("Il messaggio non ha un ruolo"))
            order_ok = False
            continue
        role = ROLES.get(raw)
        if role is None:
            add("roles", "unknown_role", i, tr("Ruolo sconosciuto: «{0}»", raw))
            order_ok = False
            continue
        calls = _calls(m, raw, content) if role == "assistant" else []
        # un system vuoto dice solo che non ci sono istruzioni
        if role in ("user", "assistant") and not calls and not m.get("refusal") and _is_empty(content):
            add("empty", "empty", i, tr("Il messaggio «{0}» è vuoto", raw))
        if role == "system":
            if prev not in (None, "system"):
                add("roles", "system_late", i, tr("«{0}» dopo l'inizio della conversazione", raw))
            else:
                prev = "system"
            continue
        if role == "tool":
            many = m.get("tool_call_ids")
            ids = many if isinstance(many, list) and many else [m.get("tool_call_id") if m.get("tool_call_id") is not None else m.get("id")]
            for cid in ids:
                hit = next((p for p in pending if p[0] == cid), None) if cid is not None else None
                if hit is None and m.get("tool_call_id") is None and not many:
                    hit = next((p for p in pending if p[0] is None or raw != "tool"), None)
                if hit:
                    pending.remove(hit)
                elif order_ok and not in_text and (listed or cid is not None or prev not in ("assistant", "tool")):
                    add("tools", "tool_orphan", i, tr("Risposta di uno strumento senza una chiamata corrispondente"))
            prev = "tool"
            continue
        for _, fn, at in pending:
            add("tools", "tool_unanswered", at, tr("Chiamata a «{0}» senza risposta", fn or "?"))
        pending = []
        if order_ok:
            if prev == role:
                add("roles", "two_in_row", i, tr("Due messaggi «{0}» di seguito", raw))
            elif role == "assistant" and prev in (None, "system") and not reply_only:
                add("roles", "starts_assistant", i, tr("La conversazione inizia con «{0}» invece che con l'utente", raw))
        listed = bool(calls)
        in_text = role == "assistant" and not calls and (_part_call(content) or bool(_TEXT_CALL.search(_text(content))))
        for block, v in _text_calls(_text(content)) if in_text else ():
            fns = v if isinstance(v, list) else [v]
            if v is None:
                add("tools", "tool_bad_json", i, tr("La chiamata scritta tra <tool_call> e </tool_call> non è JSON valido"), block)
            elif not all(map(_named, fns)):
                add("tools", "tool_no_name", i, tr("Chiamata senza il nome della funzione"), block)
        for cid, fn, args in calls:
            if not isinstance(fn, str) or not fn.strip():
                add("tools", "tool_no_name", i, tr("Chiamata senza il nome della funzione"))
            elif not isinstance(_loads(args) if isinstance(args, str) else args, dict):
                add("tools", "tool_bad_args", i, tr("Argomenti di «{0}» non validi: serve un oggetto JSON", fn),
                    args if isinstance(args, str) else "")
            if cid is not None and any(p[0] == cid for p in pending):       # lo stesso id in un altro turno non confonde
                add("tools", "tool_dup_id", i, tr("Identificativo di chiamata ripetuto: {0}", cid))
            pending.append((cid, fn, i))
        prev, order_ok = role, True
    last = len(value) - 1
    for _, fn, at in pending:           # finire con la chiamata e' normale: insegna a farla
        if at != last:
            add("tools", "tool_unanswered", at, tr("Chiamata a «{0}» senza risposta", fn or "?"))
    if order_ok and prev != "assistant" and name != "prompt":
        rk = message_keys(value[last])[0]
        add("answer", "no_answer", last, tr("L'ultimo messaggio è «{0}»: manca la risposta finale", value[last][rk]))
    return out


# ------------------------------------------------------------------ confronto train / test

def _compact(v):
    """Senza i campi NULL, che Parquet aggiunge per uniformare le righe."""
    if isinstance(v, dict):
        return {k: _compact(x) for k, x in v.items() if x is not None}
    return [_compact(x) for x in v] if isinstance(v, list) else v


def fingerprints(value) -> tuple:
    """(impronta dell'intera conversazione, impronta di cio' che precede la risposta finale); None se non c'e'."""
    if not _is_chat(value):
        return None, None
    msgs = []
    for m in value:
        rk, ck = message_keys(m)
        c = m.get(ck)
        rest = {k: v for k, v in _compact(m).items() if k not in (rk, ck) and v not in ([], {})}
        msgs.append([ROLES.get(m[rk], m[rk]), c.strip() if isinstance(c, str) else _compact(c), rest])
    end = len(msgs)
    while end and msgs[end - 1][0] == "assistant":
        end -= 1

    def digest(part):
        return hashlib.blake2b(json.dumps(part, sort_keys=True, ensure_ascii=False).encode("utf-8", "surrogatepass"),
                               digest_size=16).digest()
    has_question = any(m[0] != "system" for m in msgs[:end])
    return digest(msgs), digest(msgs[:end]) if has_question else None


class Reference:
    """Conversazioni di un altro file (il test), per trovare quelle in comune."""

    def __init__(self, store: core.DataStore, name: str, progress=None):
        self.name, self.full, self.question = name, {}, {}
        cols = chat_columns(store)
        if not cols:
            raise core.EditorError(tr("«{0}» non contiene conversazioni.", name))
        for n, (rid, _, value, _) in enumerate(_cells(store, cols, store.valid_rows(), progress)):
            a, b = fingerprints(value)
            if a:
                self.full.setdefault(a, rid)
            if b:
                self.question.setdefault(b, rid)
        self.number = store.source.number if store.source else lambda rid: rid + 1

    @classmethod
    def load(cls, path: str, progress=None) -> "Reference":
        if os.path.splitext(path)[1].lower() in jsonl.EXTENSIONS:
            store = jsonl.load(path)[0]        # le righe non valide si saltano: non contengono conversazioni
        else:
            store = core.DataStore.load(path)
        return cls(store, os.path.basename(path), progress)

    def match(self, value) -> Optional[tuple]:
        """(descrizione, codice) se la conversazione, o la sola domanda, e' anche qui."""
        a, b = fingerprints(value)
        if a in self.full:
            return tr("Conversazione identica alla riga {0} di «{1}»", fmt_int(self.number(self.full[a])), self.name), "overlap_chat"
        if b is not None and b in self.question:
            return tr("Stessa domanda della riga {0} di «{1}»", fmt_int(self.number(self.question[b])), self.name), "overlap_question"
        return None


# ------------------------------------------------------------------ embedding

def _sizes(arr: pa.Array) -> np.ndarray:
    return pc.list_value_length(arr).cast(pa.int64()).fill_null(-1).to_numpy(zero_copy_only=False)


def vector_columns(store: core.DataStore, rows=None) -> dict:
    """{chiave: dimensione prevalente} delle colonne di embedding.

    Liste corte (coordinate, voti) o di lunghezza variabile (serie, audio) non sono embedding: niente falsi allarmi.
    rows: guarda solo queste righe, per rispondere subito anche su un file grande."""
    out, rows = {}, store.rows if rows is None else rows
    for c in store.columns:
        if core.is_vector_type(c.type) and len(rows):
            arr = store.values(c, rows)
            n = _sizes(arr.storage if isinstance(arr, pa.ExtensionArray) else arr)
            values, counts = np.unique(n[n >= 0], return_counts=True)
            if len(values):
                dim = int(values[counts.argmax()])
                if dim >= core.VECTOR_MIN and counts.max() * 2 > counts.sum():
                    out[c.key] = dim
    return out


def check_vectors(arr: pa.Array, dim: int) -> list:
    """[(posizione, descrizione, codice)] dei vettori anomali."""
    if isinstance(arr, pa.ExtensionArray):
        arr = arr.storage
    n = _sizes(arr)
    flat = np.asarray(arr.flatten().cast(pa.float64()).fill_null(float("nan")).to_numpy(zero_copy_only=False))
    ends = np.cumsum(np.maximum(n, 0))
    starts = ends - np.maximum(n, 0)

    def count(mask):
        total = np.concatenate([[0], np.cumsum(mask)])
        return total[ends] - total[starts]
    bad, nonzero = count(~np.isfinite(flat)), count(np.abs(flat) > 1e-12)
    out = [(int(i), tr("Dimensione {0} invece di {1}", fmt_int(int(n[i])), fmt_int(dim)), "vector_size")
           for i in np.nonzero((n >= 0) & (n != dim))[0]]
    out += [(int(i), tr("Valori NULL, NaN o infiniti: {0}", fmt_int(int(bad[i]))), "vector_bad") for i in np.nonzero(bad)[0]]
    out += [(int(i), tr("Norma zero: tutti i valori sono 0"), "vector_zero") for i in np.nonzero((n > 0) & (nonzero == 0) & (bad == 0))[0]]
    return out


# ------------------------------------------------------------------ tutto il file

def _cells(store, cols, ids, progress: Optional[Callable[[int, int], None]] = None):
    """(riga, colonna, valore, testo) di ogni cella; il valore e' None se il testo non e' JSON."""
    ids = np.asarray(ids, dtype=np.int64)
    for a in range(0, len(ids), BATCH):
        part = ids[a:a + BATCH]
        texts = [core.format_array(store.values(c, part)) for c in cols]
        for i, rid in enumerate(part):
            for c, col_texts in zip(cols, texts):
                yield int(rid), c, _loads(col_texts[i]), col_texts[i]
        if progress:
            progress(min(a + BATCH, len(ids)), len(ids))


def _has_text(t: pa.DataType) -> bool:
    t = core.storage(t)
    if pa.types.is_dictionary(t) or pa.types.is_map(t) or core.is_list_like(t):
        kids = [t.value_type] if not pa.types.is_map(t) else [t.key_type, t.item_type]
        return any(map(_has_text, kids))
    if pa.types.is_struct(t):
        return any(_has_text(t.field(i).type) for i in range(t.num_fields))
    return core.is_string(t)


def scan_texts(arr) -> list:
    """[(posizione, problemi)] di una colonna qualsiasi. Un testo ripetuto, come una categoria, si guarda una volta sola."""
    plain = core.is_string(core.storage(arr.type)) or pa.types.is_dictionary(core.storage(arr.type))
    texts = core.string_array(arr)
    texts = texts.combine_chunks() if isinstance(texts, pa.ChunkedArray) else texts
    enc = pc.dictionary_encode(texts)
    names = enc.dictionary
    hits = {}
    for k in np.nonzero(pc.match_substring_regex(names, MAYBE).to_numpy(zero_copy_only=False))[0]:
        s = names[int(k)].as_py()
        found = inspect_text(s if plain else _loads(s), plain)
        if found:
            hits[int(k)] = found
    if not hits:
        return []
    codes = enc.indices.fill_null(-1).to_numpy(zero_copy_only=False)
    return [(int(i), hits[int(codes[i])]) for i in np.nonzero(np.isin(codes, list(hits)))[0]]


def looks_like(store: core.DataStore) -> tuple:
    """(contiene conversazioni, contiene embedding), da un campione: e' chiesto a ogni apertura."""
    n = len(store.rows)
    if not n:
        return False, False
    some = store.rows[np.unique(np.linspace(0, n - 1, min(n, SAMPLE)).astype(np.int64))]
    return bool(chat_columns(store)), bool(vector_columns(store, some))


def _stops_early(store: core.DataStore, col) -> bool:
    chats = [v for v in map(_loads, core.format_array(store.values(col, store.rows[:SAMPLE]))) if _is_chat(v)]
    return sum(ROLES.get(v[-1][message_keys(v[-1])[0]]) != "assistant" for v in chats) * 2 > len(chats)


class Checker:
    """Ricorda le colonne e il file di confronto, per ricontrollare le sole righe cambiate."""

    def __init__(self, store: core.DataStore, reference: Optional[Reference] = None, names: Optional[list] = None):
        self.store, self.reference = store, reference
        cols = chat_columns(store)
        self.chats = [c.key for c in cols]
        # la risposta sta in un'altra colonna: la conversazione si ferma alla domanda, e va bene cosi'
        known = names or [c.name for c in store.columns]
        self.prompts = {c.key for c in cols if any(n.lower() in REPLIES for c2, n in zip(store.columns, known) if c2.key != c.key)
                        and _stops_early(store, c)}
        self.dims = vector_columns(store)
        self.texts = [c.key for c in store.columns if c.key not in self.chats and _has_text(c.type)]
        self.keys = self.chats + list(self.dims) + self.texts

    def run(self, ids=None, progress=None) -> dict:
        """{(riga, colonna): [Issue]} per le sole celle con problemi."""
        cols = [c for c in (self.store.col(k) for k in self.chats) if c is not None]
        ids = np.asarray(self.store.rows if ids is None else ids, dtype=np.int64)
        out = {(int(r), LINE): [Issue(int(r), LINE, "format", None, tr("La riga non è un oggetto JSON valido: {0}",
                                                                        self.store.source.error(int(r))), code="not_json")]
               for r in self.store.broken_rows(ids)}
        ids = self.store.valid_rows(ids)
        for key, dim in self.dims.items():
            c = self.store.col(key)
            for a in range(0, len(ids) if c is not None else 0, BATCH):
                part = ids[a:a + BATCH]
                for i, detail, code in check_vectors(self.store.values(c, part), dim):
                    out.setdefault((int(part[i]), key), []).append(Issue(int(part[i]), key, "vector", None, detail, code=code))
        texts = [c for c in (self.store.col(k) for k in self.texts) if c is not None]
        steps, done = len(texts) + bool(cols), 0        # l'avanzamento conta le colonne: prima i testi, poi le conversazioni
        for c in texts:
            for a in range(0, len(ids), TEXT_BATCH):
                part = ids[a:a + TEXT_BATCH]
                for i, found in scan_texts(self.store.values(c, part)):
                    out[int(part[i]), c.key] = [Issue(int(part[i]), c.key, *x) for x in found]
                if progress:
                    progress(done * len(ids) + min(a + TEXT_BATCH, len(ids)), steps * len(ids))
            done += 1
        if progress:
            outer = progress

            def progress(i, n):
                outer(done * n + i, steps * n)
        for rid, c, value, text in _cells(self.store, cols, ids if cols else ids[:0], progress):
            if value is None and text is not None and text.strip():
                value = text                    # non e' JSON: segnalato come formato non valido
            found = [Issue(rid, c.key, *x) for x in inspect_chat(value, "prompt" if c.key in self.prompts else c.name)]
            same = self.reference.match(value) if self.reference else None
            if same:
                found.append(Issue(rid, c.key, "overlap", None, same[0], code=same[1]))
            if found:
                out[rid, c.key] = found
        return out
