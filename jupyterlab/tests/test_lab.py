"""Prova nel browser, in un JupyterLab vero. Uso: python test_lab.py INDIRIZZO CARTELLA [CHROME]

INDIRIZZO: di un JupyterLab avviato con --expose-app-in-browser su una CARTELLA che contiene i file di vscode/tests/data.
Il salvataggio automatico va impostato a 5 secondi (docmanager-extension, autosaveInterval).
"""
import hashlib
import pathlib
import sys

from playwright.sync_api import sync_playwright

base, root = sys.argv[1], pathlib.Path(sys.argv[2])
P = "prova-parquet-edit.parquet"
f = root / P
bad = []


def sha(x=f):
    return hashlib.sha256(x.read_bytes()).hexdigest()


def ok(what, good):
    print(" ", "ok  " if good else "MALE", what, flush=True)
    if not good:
        bad.append(what)


with sync_playwright() as p:
    b = p.chromium.launch(executable_path=sys.argv[3] if len(sys.argv) > 3 else None, args=["--no-sandbox"])
    cx = b.new_context(viewport={"width": 1500, "height": 900}, locale="it-IT")
    pg = cx.new_page()
    pg.set_default_timeout(8000)
    writes = []
    pg.on("request", lambda r: writes.append((r.method, r.url.split("/api/")[1])) if "/api/contents" in r.url and r.method != "GET" else None)
    errors = []
    pg.on("pageerror", lambda e: errors.append(str(e)))
    pg.goto(base)
    pg.wait_for_function("window.jupyterapp && window.jupyterapp.commands.hasCommand('parquet-edit:open')", timeout=20000)
    pg.wait_for_timeout(1500)
    print("JupyterLab", pg.evaluate("jupyterapp.version"))
    fr = pg.frame_locator('iframe[src*="parquet-edit/view"]:visible')
    cmd = lambda c, a=None: pg.evaluate("([c, a]) => { window.jupyterapp.commands.execute(c, a || {}); }", [c, a])
    dirty = lambda: pg.evaluate("jupyterapp.shell.currentWidget.context.model.dirty")
    fixed = lambda: int(fr.locator(".tile.t-fixed b").inner_text())
    wait = pg.wait_for_timeout
    dialog = pg.locator(".jp-Dialog")

    def show(name=P):
        cmd("docmanager:open", {"path": name, "factory": "Parquet Edit"})
        fr.locator(".bar").wait_for(timeout=15000)
        wait(500)

    def fix():
        n = fixed()
        for i in range(16):
            fr.locator(".issue").nth(i).click()
            wait(150)
            if fr.locator(".help .do button").count() < 2:
                continue
            fr.locator(".help .do button").first.click()
            wait(200)
            fr.locator("button.main", has_text="OK").click()
            wait(500)
            if fixed() != n:
                return
            if fr.locator(".do button", has_text="Annulla").count():
                fr.locator(".do button", has_text="Annulla").click()
        raise SystemExit("nessuna correzione pronta")

    # menu e tipo di apertura
    pg.locator(".jp-DirListing-item", has_text="conversazioni").click(button="right")
    pg.get_by_text("Parquet Edit: controlla e correggi").click()
    fr.locator(".issue").first.wait_for(timeout=15000)
    ok("tasto destro su un JSONL, in italiano", "trovati" in fr.locator(".bar").inner_text())
    pg.evaluate("jupyterapp.shell.currentWidget.close()")
    pg.locator(".jp-DirListing-item", has_text="tabella-delta").click(button="right")
    ok("la voce non compare sulle cartelle", pg.get_by_text("Parquet Edit: controlla e correggi").count() == 0)
    pg.keyboard.press("Escape")
    pg.locator(".jp-DirListing-item", has_text="prova-parquet").dblclick()
    fr.locator(".issue").first.wait_for(timeout=15000)
    ok("doppio clic su un Parquet", True)
    s = sha()
    fix()
    ok("segno di modifica", dirty())
    wait(11500)
    ok("il salvataggio automatico non scrive", sha() == s and dirty())
    # una correzione aperta sopravvive allo spostamento della scheda
    fr.locator(".issue").nth(3).click()
    wait(300)
    fr.locator(".help .do button", has_text="Correggi").click()
    fr.locator(".msg textarea, .raw").first.fill("testo che non deve sparire")
    pg.evaluate("jupyterapp.shell.add(jupyterapp.shell.currentWidget, 'main', { mode: 'split-right' })")
    wait(3000)
    ok("scheda spostata: la correzione aperta resta", fr.locator(".msg textarea, .raw").count() > 0 and fr.locator(".msg textarea, .raw").first.input_value() == "testo che non deve sparire")
    cmd("docmanager:save")
    wait(1000)
    ok("con una correzione aperta non salva, e lo dice", sha() == s and dialog.count() == 1)
    dialog.locator("button").last.click()
    fr.locator(".do button", has_text="Annulla").click()
    wait(300)
    fr.locator(".issue").first.click()
    pg.keyboard.press("Control+s")
    wait(1200)
    ok("Ctrl+S nel pannello salva, con copia .bak", sha() != s and not dirty() and sha(root / (P + ".bak")) == s)
    # menu File, ricarica della pagina
    s = sha()
    fix()
    pg.reload()
    pg.wait_for_function("window.jupyterapp && window.jupyterapp.commands.hasCommand('parquet-edit:open')", timeout=20000)
    wait(2500)
    show()
    ok("pagina ricaricata: modifiche e contatori ritrovati", fixed() == 2 and dirty() and sha() == s)
    cmd("docmanager:save")
    wait(1200)
    ok("comando Salva di JupyterLab", sha() != s and not dirty())
    # file cambiato da un altro programma
    s = sha()
    fix()
    with open(f, "ab") as x:
        x.write(b" ")
    other = sha()
    fr.locator("button", has_text="Salva sul server").click()
    wait(800)
    ok("file cambiato da altri: chiede prima", dialog.count() == 1 and sha() == other)
    dialog.locator("button.jp-mod-reject").click()
    wait(400)
    ok("annullando non scrive", sha() == other and dialog.count() == 0)
    fr.locator("button", has_text="Salva sul server").click()
    wait(800)
    dialog.locator("button.jp-mod-accept").click()
    wait(1200)
    ok("sovrascrivendo tiene la copia dell'altro", sha(root / (P + ".external.bak")) == other and not dirty())
    # report
    fr.locator("button", has_text="Crea report").click()
    dialog.locator("input").fill("../fuori.html")
    dialog.locator("button.jp-mod-accept").click()
    wait(500)
    ok("report: un percorso fuori dalla cartella e' rifiutato", not (root.parent / "fuori.html").exists() and "solo un nome" in fr.locator(".error").inner_text())
    for again in (False, True):
        fr.locator("button", has_text="Crea report").click()
        dialog.locator("button.jp-mod-accept").click()
        wait(1500)
        if again:
            ok("report: chiede prima di sostituire", dialog.count() == 1)
            dialog.locator("button.jp-mod-accept").click()
            wait(1500)
    r = root / "prova-parquet-edit-report.html"
    ok("report creato", r.exists() and "JupyterLab" in r.read_text("utf-8") and sha() in r.read_text("utf-8"))
    # confronto con un altro file
    fr.locator("button", has_text="Cerca doppioni in un altro file").click()
    dialog.locator(".jp-DirListing-item", has_text="test-di-confronto").click()
    n = int(fr.locator(".tile b").first.inner_text())
    dialog.locator("button.jp-mod-accept").click()
    wait(2000)
    ok("doppioni in un altro file", int(fr.locator(".tile b").first.inner_text()) > n)
    # chiusura
    s = sha()
    fix()
    pg.evaluate("jupyterapp.shell.currentWidget.close()")
    wait(500)
    dialog.locator("button.jp-mod-warn").last.click()
    wait(1000)
    show()
    ok("chiusura senza salvare: niente scritto, modifiche scartate", sha() == s and not dirty() and fixed() == 0)
    s = sha()
    fix()
    pg.evaluate("jupyterapp.shell.currentWidget.close()")
    wait(500)
    dialog.locator("button.jp-mod-reject").click()
    wait(5500)
    ok("chiusura annullata: niente scritto", sha() == s and dirty())
    pg.evaluate("jupyterapp.shell.currentWidget.close()")
    wait(500)
    dialog.locator("button.jp-mod-accept:not(.jp-mod-warn)").last.click()
    wait(1500)
    ok("chiusura salvando", sha() != s and pg.locator('iframe[src*="parquet-edit/view"]').count() == 0)
    # nome cambiato con modifiche in sospeso, salva con nome
    show()
    s = sha()
    fix()
    pg.evaluate("jupyterapp.shell.currentWidget.context.rename('nuovo.parquet')")
    wait(3500)
    ok("nome cambiato: le modifiche seguono il file", fixed() == 1 and dirty() and sha(root / "nuovo.parquet") == s)
    # piu' volte: la risposta a un'altra finestra non deve aprire la porta al salvataggio automatico
    for n in range(5):
        cmd("docmanager:save-as")
        wait(500)
        dialog.locator("input").fill(f"copia{n}.parquet")
        dialog.locator("button.jp-mod-accept").click()
        wait(700)
    ok("salva con nome: copia piena, originale intatto", (root / "copia4.parquet").exists() and (root / "copia4.parquet").stat().st_size > 1000 and sha(root / "nuovo.parquet") == s)
    ok("nessuna scrittura di JupyterLab sul dataset", [w for w in writes if w[0] != "PATCH"] == [])
    ok("nessuna copia in .ipynb_checkpoints", not list(root.rglob(".ipynb_checkpoints/*")))
    ok("nessun errore nella pagina", not errors)
    print(errors[:3], writes[:4])
    b.close()
print("MALE:" if bad else "TUTTO BENE", *bad, sep="\n  ")
sys.exit(bool(bad))
