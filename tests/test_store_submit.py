import copy
import os
import sys

import pytest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, os.path.join(ROOT, "msix"))
import store_submit as ss  # noqa: E402

LINK = "https://x.blob.core.windows.net/a?sv=1&sig=SEGRETO"


class FakeStore(ss.Store):
    """Uno Store finto che risponde come msstore 0.4.5 (chiavi con l'iniziale maiuscola)."""

    def __init__(self, price="Free", pending=None, after=("CommitStarted", "Certification"), spoil=None):
        super().__init__(token=lambda: "a.eyJzdWIiOiJyZXBvOngifQ.c", sleep=lambda s: None)
        base = {"Title": "Parquet Edit", "ShortDescription": "s", "Description": "vecchia", "ReleaseNotes": "v", "Images": [1]}
        self.live = {"Status": "Published", "Visibility": "Hidden", "ApplicationCategory": "DeveloperTools",
                     "TargetPublishMode": "Immediate", "Pricing": {"PriceId": price}, "FileUploadUrl": None,
                     "Listings": {k: {"BaseListing": dict(base)} for k in ("it-it", "en-us", "es-es", "ru")},
                     "ApplicationPackages": [{"FileName": "ParquetEdit-1.7.0.msix", "FileStatus": "Uploaded"}]}
        self.draft = pending and {**copy.deepcopy(self.live), "Status": pending}
        self.after, self.spoil, self.calls = list(after), spoil, []

    def run(self, *args, quiet=False):
        import json
        self.calls.append(" ".join(args[:2]) if args[0] in ("submission", "apps") else args[0])
        name = self.calls[-1]
        if name == "publish":
            assert self.draft is None, "msstore avrebbe cancellato un invio aperto"
            self.draft = copy.deepcopy(self.live)
            self.draft.update(Status="PendingCommit", FileUploadUrl=LINK)
            for p in self.draft["ApplicationPackages"]:
                p["FileStatus"] = "PendingDelete"
            self.draft["ApplicationPackages"].append({"FileName": os.path.basename(args[1]), "FileStatus": "PendingUpload"})
            if "--priceId" in args:
                self.draft["Pricing"]["PriceId"] = args[args.index("--priceId") + 1]
        elif name == "submission update":
            with open(args[-1], encoding="utf-8") as f:
                self.draft = json.load(f)
            if self.spoil:
                self.spoil(self.draft)
        elif name == "submission delete":
            self.draft = None
        elif name == "submission publish":
            self.draft["Status"] = self.after.pop(0)
        elif name == "submission get":
            out = json.dumps(self.draft or self.live)
            if self.draft and self.draft["Status"] == "CommitStarted" and self.after:
                self.draft["Status"] = self.after.pop(0)
            return out
        elif name == "apps get":
            return json.dumps({"Id": ss.PRODUCT, "LastPublishedApplicationSubmission": {"Id": "1"},
                               "PendingApplicationSubmission": {"Id": "2"} if self.draft else None})
        return ""


@pytest.fixture(autouse=True)
def _ids(monkeypatch):
    for k in ("STORE_TENANT_ID", "STORE_SELLER_ID", "STORE_CLIENT_ID"):
        monkeypatch.setenv(k, "1")


@pytest.fixture
def msix(tmp_path):
    p = tmp_path / "ParquetEdit-1.8.0.msix"
    p.write_bytes(b"PK")
    return p


TEXTS = {k: {"Description": f"nuova {k}", "ReleaseNotes": f"novita {k}"} for k in ss.TEXTS}


def test_repository_texts_ready():
    texts = ss.load_texts(ss.app_version())
    assert set(texts) == {"it", "en", "es", "ru"}
    assert all(t["Description"].startswith("Parquet Edit") and "##" not in t["Description"] for t in texts.values())


def test_missing_news_and_wrong_tag(capsys):
    with pytest.raises(ss.StoreError) as e:
        ss.load_texts("99.0.0")
    assert str(e.value).count("99.0.0") == 4
    assert ss.main(["--check", "--tag", "v99.0.0"]) == 1 and "non corrisponde" in capsys.readouterr().out


@pytest.mark.parametrize("price", ["Free", "Base"])
def test_send(msix, price):
    s = FakeStore(price)
    assert "Certification" in s.send("invia", msix, TEXTS)
    assert s.draft["Listings"]["ru"]["BaseListing"]["Description"] == "nuova ru"
    assert s.draft["Pricing"]["PriceId"] == "Free" and s.draft["Visibility"] == "Hidden"
    assert "submission delete" not in s.calls


def test_draft_is_deleted_and_never_sent(msix):
    s = FakeStore()
    assert "Nulla" in s.send("bozza", msix, TEXTS)
    assert s.draft is None and "submission publish" not in s.calls


@pytest.mark.parametrize("status", ["Certification", "PendingCommit", "CommitFailed"])
@pytest.mark.parametrize("mode", ["bozza", "invia"])
def test_open_submission_is_never_touched(msix, status, mode):
    s = FakeStore(pending=status)
    with pytest.raises(ss.StoreError, match="gia' un invio aperto"):
        s.send(mode, msix, TEXTS)
    assert set(s.calls) == {"reconfigure", "apps get"}


def test_access_only_reads(msix):
    s = FakeStore(pending="Certification")
    assert "Certification" in s.send("accesso")
    assert set(s.calls) == {"reconfigure", "apps get", "submission get"}


def _visible(d):
    d["Visibility"] = "Public"


def _no_images(d):
    d["Listings"]["en-us"]["BaseListing"]["Images"] = []


def _old_text(d):
    d["Listings"]["es-es"]["BaseListing"]["Description"] = "vecchia"


@pytest.mark.parametrize("spoil", [_visible, _no_images, _old_text])
def test_unexpected_draft_is_not_sent(msix, spoil):
    s = FakeStore(spoil=spoil)
    with pytest.raises(ss.StoreError, match="non e' come previsto"):
        s.send("invia", msix, TEXTS)
    assert s.draft is None and "submission publish" not in s.calls


def test_paid_app_and_missing_language_stop(msix):
    with pytest.raises(ss.StoreError, match="pagamento"):
        FakeStore("Tier2").send("invia", msix, TEXTS)
    s = FakeStore()
    del s.live["Listings"]["ru"]
    with pytest.raises(ss.StoreError, match="lingue"):
        s.send("invia", msix, TEXTS)
    assert s.draft is None


def test_refused_submission_is_kept_for_a_person(msix, capsys):
    s = FakeStore(after=("CommitStarted", "CommitFailed"))
    with pytest.raises(ss.StoreError, match="CommitFailed"):
        s.send("invia", msix, TEXTS)
    assert s.draft and "submission delete" not in s.calls and "::warning::" in capsys.readouterr().out


def test_upload_link_never_reaches_the_log(tmp_path, capsys):
    real = ss.Store(sys.executable, token=lambda: "t")
    code = f"import sys; print('{LINK}'); print('carico su {LINK}', file=sys.stderr)"
    real.run("-c", code)
    shown = capsys.readouterr()
    assert "SEGRETO" not in shown.out + shown.err and "indirizzo nascosto" in shown.out
    with pytest.raises(ss.StoreError):
        real.run("-c", "import sys; sys.exit(255)")
