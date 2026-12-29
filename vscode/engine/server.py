"""Motore del plugin: un processo per ogni file aperto. Legge una richiesta JSON per riga da stdin e risponde su stdout.

Usa gli stessi moduli di Parquet Edit (cartella pqedit, copiata da build.py). Nessun accesso alla rete.
"""
from __future__ import annotations

import json
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from docs import open_doc, EngineError          # noqa: E402
from pqedit import i18n                         # noqa: E402
from pqedit.core import EditorError, ParseError  # noqa: E402
from pqedit.jsonl import InvalidLines           # noqa: E402
import texts                                    # noqa: E402


class Server:
    def __init__(self, out):
        self.out, self.doc = out, None

    def send(self, obj):
        self.out.write(json.dumps(obj, ensure_ascii=True) + "\n")
        self.out.flush()

    def progress(self, i, n):
        self.send({"progress": round(100 * i / max(n, 1))})

    def handle(self, method, p):
        if method == "language":
            i18n.set_language(p["language"])
            if self.doc:
                self.doc.language(self.progress)
            return texts.strings()
        if method == "open":
            self.doc = open_doc(p["path"], p.get("backup"), bool(p.get("allow_large")), self.progress)
            return self.doc.state()
        if self.doc is None:
            raise EngineError(texts.t("not_open"))
        if method == "check":
            self.doc.recheck(self.progress)
            return self.doc.state()
        if method == "compare":
            self.doc.compare(p["path"], self.progress)
            return self.doc.state()
        if method in ("undo", "redo", "delete", "delete_duplicates", "apply", "ignore", "save", "save_as"):
            extra = getattr(self.doc, method)(**p)
            return {**self.doc.state(), **(extra or {})}
        if method == "report":
            return self.doc.report(p.get("format", "html"), p.get("program", "Parquet Edit"), self.progress)
        if method == "duplicates":
            return self.doc.duplicates(p.get("keys"), self.progress)
        if method in ("guide", "state", "conversation", "propose", "snapshot"):
            return getattr(self.doc, method)(**p)
        raise EngineError(f"unknown method: {method}")

    def run(self, lines):
        for line in lines:
            req = json.loads(line)
            try:
                self.send({"id": req["id"], "result": self.handle(req["method"], req.get("params") or {})})
            except (EngineError, EditorError, InvalidLines, ParseError) as e:
                self.send({"id": req["id"], "error": str(e), "code": getattr(e, "code", "")})
            except MemoryError:
                self.send({"id": req["id"], "error": texts.t("no_memory"), "code": "memory"})
            except Exception as e:      # il processo resta vivo: le modifiche non salvate sono qui
                traceback.print_exc()
                self.send({"id": req["id"], "error": f"{type(e).__name__}: {e}", "code": ""})


def main():
    out = os.fdopen(os.dup(1), "w", encoding="utf-8", newline="\n")
    os.dup2(2, 1)           # una stampa di una libreria non deve finire nel protocollo
    Server(out).run(iter(sys.stdin.buffer.readline, b""))


if __name__ == "__main__":
    main()
