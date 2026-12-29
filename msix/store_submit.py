"""Invia il pacchetto MSIX al Microsoft Store con msstore, lo strumento ufficiale di Microsoft.

  python msix/store_submit.py --check [--tag v1.8.0]     controlla i testi delle quattro lingue, senza rete
  python msix/store_submit.py accesso                    entra in Partner Center e legge soltanto
  python msix/store_submit.py bozza   --msix file.msix   prepara la bozza, la verifica e la elimina
  python msix/store_submit.py invia   --msix file.msix   prepara la bozza, la verifica e la manda in certificazione

Lo usa .github/workflows/build-windows.yml. Non c'e' nessuna chiave salvata: ogni chiamata usa un'identita'
temporanea rilasciata da GitHub. "msstore publish" elimina senza chiedere un invio gia' aperto: per questo lo script
si ferma se ne trova uno, qualunque sia il suo stato.
I log sono pubblici e la bozza contiene un indirizzo con cui chiunque potrebbe sostituire il pacchetto: non stamparla.
"""
import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRODUCT = "9N03N290FCQT"
# lingua -> file, titolo della descrizione, titolo delle novita' (seguito dalla versione)
TEXTS = {
    "it": ("SCHEDA-STORE.md", "Descrizione", "Novità della"),
    "en": ("STORE-LISTING-EN.md", "Description", "What's new in"),
    "es": ("STORE-LISTING-ES.md", "Descripción", "Novedades de la"),
    "ru": ("STORE-LISTING-RU.md", "Описание", "Что нового в"),
}
MAX = {"Description": 10000, "ReleaseNotes": 1500}       # limiti di Partner Center
KEEP = ("Visibility", "ApplicationCategory", "TargetPublishMode")
DRAFT = "PendingCommit"
WAITING = ("CommitStarted", "PreProcessing")
ACCEPTED = ("Certification", "PendingPublication", "Release", "Publishing", "Published")


class StoreError(Exception):
    pass


def app_version(root=HERE.parent) -> str:
    m = re.search(r'^APP_VERSION = "(\d+\.\d+\.\d+)"', (Path(root) / "pqedit" / "ui.py").read_text(encoding="utf-8"), re.M)
    if not m:
        raise StoreError("APP_VERSION non trovata in pqedit/ui.py")
    return m.group(1)


def load_texts(version: str, folder=HERE) -> dict:
    out, err = {}, []
    for lang, (name, desc, news) in TEXTS.items():
        parts = re.split(r"^## (.+)$", (Path(folder) / name).read_text(encoding="utf-8-sig"), flags=re.M)
        sections = {h.strip(): b.strip() for h, b in zip(parts[1::2], parts[2::2])}
        out[lang] = {"Description": sections.get(desc, ""), "ReleaseNotes": sections.get(f"{news} {version}", "")}
        for key, title in (("Description", desc), ("ReleaseNotes", f"{news} {version}")):
            n = len(out[lang][key])
            if not n:
                err.append(f"{name}: manca «## {title}»")
            elif n > MAX[key]:
                err.append(f"{name}: «{title}» ha {n} caratteri, lo Store ne accetta {MAX[key]}")
    if err:
        raise StoreError("Testi per lo Store non pronti:\n  - " + "\n  - ".join(err))
    return out


def apply_texts(submission: dict, texts: dict) -> None:
    listings = submission.get("Listings") or {}
    langs = {code: code.lower().split("-")[0] for code in listings}
    missing, extra = set(texts) - set(langs.values()), set(langs.values()) - set(texts)
    if missing or extra:
        raise StoreError(f"Le lingue della scheda non corrispondono: mancano {sorted(missing)}, in piu' {sorted(extra)}. "
                         "Vanno allineate in Partner Center o in msix/store_submit.py.")
    for code, lang in langs.items():
        listings[code]["BaseListing"].update(texts[lang])


def same_text(a, b) -> bool:
    return (a or "").replace("\r\n", "\n").strip() == (b or "").replace("\r\n", "\n").strip()


def verify(draft: dict, published: dict, texts: dict, package: str) -> None:
    """La bozza riletta dallo Store deve avere il nuovo pacchetto e i nuovi testi, e nient'altro di diverso."""
    err = [f"{k}: era {published.get(k)}, ora {draft.get(k)}" for k in KEEP if draft.get(k) != published.get(k)]
    if (draft.get("Pricing") or {}).get("PriceId") != "Free":
        err.append("il prezzo non e' Free")
    new = [p.get("FileName") for p in draft.get("ApplicationPackages") or [] if p.get("FileStatus") != "PendingDelete"]
    if new != [package]:
        err.append(f"pacchetti attivi: {new}, atteso {package}")
    old_listings, listings = published.get("Listings") or {}, draft.get("Listings") or {}
    if set(old_listings) != set(listings):
        err.append("le lingue della scheda sono cambiate")
    for code, listing in listings.items():
        base, old = listing["BaseListing"], (old_listings.get(code) or {}).get("BaseListing") or {}
        for key, value in texts[code.lower().split("-")[0]].items():
            if not same_text(base.get(key), value):
                err.append(f"{code}: {key} non e' quello del repository")
        if len(base.get("Images") or []) != len(old.get("Images") or []):
            err.append(f"{code}: il numero di immagini e' cambiato")
        for key in ("Title", "ShortDescription"):
            if not same_text(base.get(key), old.get(key)):
                err.append(f"{code}: {key} e' cambiato")
    if err:
        raise StoreError("La bozza non e' come previsto:\n  - " + "\n  - ".join(err))


def clean(text: str) -> str:
    return re.sub(r"https?://\S*[?&]sig=\S*", "[indirizzo nascosto]", text)


def github_token() -> str:
    url = os.environ.get("ACTIONS_ID_TOKEN_REQUEST_URL")
    if not url:
        raise StoreError("Identita' di GitHub non disponibile: serve «id-token: write» nel workflow.")
    req = urllib.request.Request(url + "&audience=api://AzureADTokenExchange",
                                 headers={"Authorization": "Bearer " + os.environ["ACTIONS_ID_TOKEN_REQUEST_TOKEN"]})
    with urllib.request.urlopen(req, timeout=30) as r:
        token = json.load(r)["value"]
    print(f"::add-mask::{token}", flush=True)
    return token


def subject(token: str) -> str:
    body = token.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))["sub"]


class Store:
    def __init__(self, exe="msstore", token=github_token, sleep=time.sleep):
        self.exe, self.token, self.sleep = exe, token, sleep

    def run(self, *args, quiet=False) -> str:
        # l'identita' di GitHub dura pochi minuti: una nuova per ogni chiamata
        env = {**os.environ, "MSSTORE_CLIENT_ASSERTION": self.token()}
        p = subprocess.run([self.exe, *args], env=env, stdin=subprocess.DEVNULL, capture_output=True)
        out, msg = (b.decode("utf-8-sig", "replace") for b in (p.stdout, p.stderr))
        if msg.strip() and (p.returncode or not quiet):
            print(clean(msg.strip()), flush=True)
        if p.returncode:
            raise StoreError(f"msstore {' '.join(args[:2])} non riuscito (codice {p.returncode})")
        return out

    def json(self, *args) -> dict:
        try:
            return json.loads(self.run(*args, quiet=True))
        except ValueError:
            raise StoreError(f"msstore {' '.join(args[:2])}: risposta non leggibile") from None

    def login(self) -> None:
        print("Identita' presentata da GitHub (subject):", subject(self.token()), flush=True)
        ids = [os.environ.get(k, "").strip() for k in ("STORE_TENANT_ID", "STORE_SELLER_ID", "STORE_CLIENT_ID")]
        if not all(ids):
            raise StoreError("Mancano STORE_TENANT_ID, STORE_SELLER_ID o STORE_CLIENT_ID nell'ambiente GitHub.")
        # --verbose: senza, un rifiuto di Microsoft non dice il motivo
        self.run("reconfigure", "--tenantId", ids[0], "--sellerId", ids[1], "--clientId", ids[2],
                 "--clientAssertion", "--verbose")

    def pending(self):
        app = self.json("apps", "get", PRODUCT)
        if app.get("Id") != PRODUCT or not (app.get("LastPublishedApplicationSubmission") or {}).get("Id"):
            raise StoreError("La risposta dello Store non contiene l'app e la versione pubblicata.")
        return (app.get("PendingApplicationSubmission") or {}).get("Id")

    def submission(self) -> dict:
        return self.json("submission", "get", PRODUCT)

    def drop_draft(self) -> None:
        """Elimina la bozza appena creata qui. Tutto cio' che e' gia' stato inviato non si tocca."""
        if not self.pending():
            return
        s = self.submission()
        if s.get("Status") != DRAFT or not s.get("FileUploadUrl"):
            print(f"::warning::In Partner Center resta un invio nello stato {s.get('Status')}: non viene eliminato.")
            return
        self.run("submission", "delete", PRODUCT, "--no-confirm")
        print("Bozza eliminata.")

    def prepare(self, msix: Path, texts: dict) -> None:
        published = self.submission()
        price = (published.get("Pricing") or {}).get("PriceId")
        if price not in ("Free", "Base", None, ""):
            raise StoreError(f"L'app risulta a pagamento ({price}): questo script gestisce solo app gratuite.")
        # "Base" e' cio' che risponde lo Store con i prezzi per mercato, ma poi non lo riaccetta
        free = () if price == "Free" else ("--priceId", "Free")
        self.run("publish", str(msix), "--appId", PRODUCT, "--noCommit", "--replacePackages", *free)
        draft = self.submission()
        if draft.get("Status") != DRAFT:
            raise StoreError(f"Attesa una bozza, trovato lo stato {draft.get('Status')}")
        apply_texts(draft, texts)
        with tempfile.TemporaryDirectory() as tmp:
            payload = Path(tmp) / "bozza.json"
            payload.write_text(json.dumps(draft), encoding="utf-8")
            self.run("submission", "update", PRODUCT, "--payload", str(payload), quiet=True)
        verify(self.submission(), published, texts, msix.name)
        print(f"Bozza verificata: {msix.name}, testi in {len(texts)} lingue, visibilita' {published.get('Visibility')}.")

    def commit(self) -> str:
        self.run("submission", "publish", PRODUCT)
        status = ""
        for _ in range(60):
            s = self.submission()
            status = s.get("Status") or ""
            if status in ACCEPTED:
                return status
            if status not in (DRAFT, *WAITING):
                errors = [f"{e.get('Code')}: {e.get('Details')}" for e in (s.get("StatusDetails") or {}).get("Errors") or []]
                raise StoreError(clean(f"Lo Store ha rifiutato l'invio ({status}): " + "; ".join(errors)))
            self.sleep(20)
        if status == DRAFT:
            raise StoreError("L'invio e' rimasto una bozza.")
        return status

    def send(self, mode: str, msix=None, texts=None) -> str:
        self.login()
        open_id = self.pending()
        if mode == "accesso":
            s = self.submission()
            return (f"Accesso riuscito. {'Invio aperto' if open_id else 'Ultima versione pubblicata'}: stato "
                    f"{s.get('Status')}, prezzo {(s.get('Pricing') or {}).get('PriceId')}, visibilita' {s.get('Visibility')}, "
                    f"lingue {', '.join(sorted(s.get('Listings') or {}))}.")
        if open_id:
            raise StoreError("In Partner Center c'e' gia' un invio aperto, forse in certificazione. Non e' stato toccato: "
                             "attendi che finisca, poi rilancia questo passaggio.")
        try:
            if mode == "bozza":
                # nome diverso: la versione puo' essere gia' nello Store con lo stesso nome di file
                with tempfile.TemporaryDirectory() as tmp:
                    copy = Path(tmp) / f"{msix.stem}-prova.msix"
                    shutil.copyfile(msix, copy)
                    self.prepare(copy, texts)
                self.drop_draft()
                return "Prova riuscita: bozza creata, verificata ed eliminata. Nulla e' stato inviato."
            self.prepare(msix, texts)
            status = self.commit()
        except BaseException:
            try:
                self.drop_draft()
            except StoreError as e:
                print(f"::warning::Controlla Partner Center, la bozza potrebbe essere rimasta: {e}")
            raise
        return f"{msix.name} inviato alla certificazione (stato {status})."


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", nargs="?", choices=("accesso", "bozza", "invia"))
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--tag", default="")
    ap.add_argument("--msix", type=Path)
    a = ap.parse_args(argv)
    if not a.check and not a.mode:
        ap.error("indica accesso, bozza, invia oppure --check")
    try:
        version = app_version()
        if a.tag and a.tag != f"v{version}":
            raise StoreError(f"Il tag {a.tag} non corrisponde alla versione {version}")
        texts = None if a.mode == "accesso" else load_texts(version)
        if a.check:
            print(f"Testi per lo Store pronti: {version}, {len(texts)} lingue.")
            return 0
        if a.mode != "accesso" and (not a.msix or a.msix.name != f"ParquetEdit-{version}.msix" or not a.msix.is_file()):
            raise StoreError(f"Pacchetto ParquetEdit-{version}.msix non trovato")
        done = Store().send(a.mode, a.msix and a.msix.resolve(), texts)
    except StoreError as e:
        print("::error::" + str(e).replace("%", "%25").replace("\n", "%0A"))
        return 1
    print(done)
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(f"### Microsoft Store\n\n{done}\n")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
