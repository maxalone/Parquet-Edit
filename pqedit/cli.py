"""Riga di comando: gli stessi controlli di «Controlla tutto», senza finestre e senza Qt.

    python -m pqedit.cli dati.jsonl --html report.html --json report.json

Il file controllato si legge soltanto. Sul terminale vanno solo i conteggi: l'uscita di un comando finisce spesso in un registro.
Codici di uscita: 0 nessun problema, 1 problemi trovati, 2 controllo non riuscito.
"""
from __future__ import annotations

import argparse
import locale
import os
import sys

from . import audit, chatcheck, core, i18n, jsonl, safety
from .chatcheck import kind_label
from .fmt import fmt_int
from .i18n import tr
from .jsonl import LINE

VERSION = "1.7.0"               # uguale a ui.APP_VERSION (lo controlla un test): importare ui richiederebbe Qt
CLEAN, PROBLEMS, FAILED = 0, 1, 2
TEXTS = {
    "about": ("Controlla un file Parquet o JSONL e, se serve, scrive il report. Il file non viene modificato.",
              "Checks a Parquet or JSONL file and, if asked, writes the report. The file is not changed.",
              "Comprueba un archivo Parquet o JSONL y, si se pide, escribe el informe. El archivo no se modifica.",
              "Проверяет файл Parquet или JSONL и по запросу записывает отчёт. Файл не изменяется."),
    "codes": ("Codice di uscita: 0 nessun problema, 1 problemi trovati, 2 controllo non riuscito.",
              "Exit code: 0 no issues, 1 issues found, 2 the check failed.",
              "Código de salida: 0 sin incidencias, 1 incidencias encontradas, 2 la comprobación ha fallado.",
              "Код завершения: 0 — проблем нет, 1 — найдены проблемы, 2 — проверка не выполнена."),
    "file": ("file .parquet, .jsonl, .ndjson o .json", ".parquet, .jsonl, .ndjson or .json file",
             "archivo .parquet, .jsonl, .ndjson o .json", "файл .parquet, .jsonl, .ndjson или .json"),
    "html": ("scrive il report come pagina HTML", "writes the report as an HTML page", "escribe el informe como página HTML",
             "записывает отчёт в виде страницы HTML"),
    "json": ("scrive il report come JSON", "writes the report as JSON", "escribe el informe como JSON", "записывает отчёт в формате JSON"),
    "lang": ("lingua: it, en, es, ru", "language: it, en, es, ru", "idioma: it, en, es, ru", "язык: it, en, es, ru"),
    "force": ("sostituisce un report che esiste già", "replaces a report that already exists", "sustituye un informe que ya existe",
              "заменяет существующий отчёт"),
    "error": ("Errore: {0}", "Error: {0}", "Error: {0}", "Ошибка: {0}"),
    "missing": ("il file non esiste: {0}", "the file does not exist: {0}", "el archivo no existe: {0}", "файл не существует: {0}"),
    "extension": ("il nome del report deve finire con {0}: {1}", "the report name must end with {0}: {1}",
                  "el nombre del informe debe terminar en {0}: {1}", "имя отчёта должно заканчиваться на {0}: {1}"),
    "exists": ("esiste già, usa --force per sostituirlo: {0}", "already exists, use --force to replace it: {0}",
               "ya existe, usa --force para sustituirlo: {0}", "уже существует, для замены используйте --force: {0}"),
    "itself": ("il report sostituirebbe il file da controllare: {0}", "the report would replace the file to check: {0}",
               "el informe sustituiría el archivo que se comprueba: {0}", "отчёт заменил бы проверяемый файл: {0}"),
    "changed": ("il file è cambiato durante il controllo: ripetilo.", "the file changed during the check: run it again.",
                "el archivo ha cambiado durante la comprobación: repítela.", "файл изменился во время проверки: повторите её."),
    "memory": ("memoria insufficiente per questo file.", "not enough memory for this file.", "no hay memoria suficiente para este archivo.",
               "недостаточно памяти для этого файла."),
    "only_checked": ("Il file è stato solo controllato, da riga di comando, e non è stato modificato.",
                     "The file was only checked, from the command line, and was not changed.",
                     "El archivo solo se ha comprobado, desde la línea de comandos, y no se ha modificado.",
                     "Файл только проверен из командной строки и не изменён."),
}


def text(key: str, *args) -> str:
    out = TEXTS[key][("it", "en", "es", "ru").index(i18n.language())]
    return out.format(*args) if args else out


def system_language() -> str:
    names = [os.environ.get(k) for k in ("LC_ALL", "LC_MESSAGES", "LANG")]
    if os.name == "nt":
        names.append({"italian": "it", "spanish": "es", "russian": "ru"}.get((locale.getlocale()[0] or "").lower().split("_")[0]))
    code = next((n for n in names if n), "").lower()[:2]
    return code if code in i18n.LANGUAGES else "en"


def check(path: str) -> dict:
    """Il report di un file che nessuno ha modificato: tutti i problemi trovati sono anche rimasti."""
    before = safety.stamp(path)
    store = jsonl.load(path)[0] if os.path.splitext(path)[1].lower() in jsonl.EXTENSIONS else core.DataStore.load(path)
    checker = chatcheck.Checker(store)
    found = checker.run()
    tab = audit.table(store, checker.chats)
    names = {c.key: c.name for c in store.columns}
    number = store.source.number if store.source else lambda r: r + 1
    issues = [i for cell in (*found.values(), *audit.copy_issues(tab.copies, number).values()) for i in cell]
    tally = audit.Tally()
    tally.see(issues, {LINE: "", **names})
    outcomes = tally.outcomes(issues, lambda ident, code: False, set(store.rows.tolist()))
    skipped = audit.not_run(bool(checker.chats), bool(checker.dims), False)
    r = audit.report(path, outcomes, skipped, tab, None, None, text("only_checked"), names, number, store.n_base, f"Parquet Edit {VERSION}")
    if safety.stamp(path) != before:
        raise core.EditorError(text("changed"))
    return r


def summary(r: dict) -> str:
    p = r["problems"]
    lines = [r["file"], *(f"  {kind_label(k)}: " + (fmt_int(p[k]["found"]) if k in p else tr("non eseguito")) for k in audit.KINDS)]
    total = p["total"]["found"]
    return "\n".join([*lines, tr("Problemi trovati: {0}, rimasti: {1}", fmt_int(total), fmt_int(total)) if total else tr("Nessun problema trovato")])


def _targets(args) -> list:
    """I report da scrivere. Si guarda prima di cominciare: un controllo lungo non deve finire con un errore evitabile."""
    out = []
    for path, ends in ((args.html, (".html", ".htm")), (args.json, (".json",))):
        if path is None:
            continue
        if not path.lower().endswith(ends):
            raise core.EditorError(text("extension", ends[0], path))
        if safety.same_path(path, args.file):       # anche con --force
            raise core.EditorError(text("itself", path))
        if os.path.lexists(path) and not args.force:
            raise core.EditorError(text("exists", path))
        out.append(path)
    return out


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")    # un terminale che non conosce un carattere non deve fermare il controllo
    asked = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    asked.add_argument("--lang", choices=list(i18n.LANGUAGES))
    i18n.set_language(asked.parse_known_args(argv)[0].lang or system_language())
    ap = argparse.ArgumentParser(prog="parquet-edit --check", description=text("about"), epilog=text("codes"), allow_abbrev=False)
    ap.add_argument("file", help=text("file"))
    ap.add_argument("--html", metavar="FILE", help=text("html"))
    ap.add_argument("--json", metavar="FILE", help=text("json"))
    ap.add_argument("--force", action="store_true", help=text("force"))
    ap.add_argument("--lang", choices=list(i18n.LANGUAGES), help=text("lang"))
    args = ap.parse_args(argv)                      # un'opzione sbagliata esce con 2
    try:
        if not os.path.isfile(args.file):
            raise core.EditorError(text("missing", args.file))
        targets = _targets(args)
        r = check(args.file)
        print(summary(r))
        for path in targets:
            audit.write(path, r)
            print(tr("Report creato: {0}", path))
        return PROBLEMS if r["problems"]["total"]["found"] else CLEAN
    except MemoryError:
        why = text("memory")
    except Exception as e:                          # noqa: BLE001  senza questo Python uscirebbe con 1, cioe' «problemi trovati»
        why = str(e) or type(e).__name__
    print(text("error", why), file=sys.stderr)
    return FAILED


if __name__ == "__main__":
    sys.exit(main())
