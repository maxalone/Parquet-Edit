import json
import os
import sys
import xml.etree.ElementTree as ET

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path[:0] = [ROOT, os.path.join(ROOT, "msix")]
import make_msix as mm  # noqa: E402
from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

IDENT = {"name": "123Prova.ParquetEdit", "publisher": "CN=AB-12, O=\"X & Y\"", "publisherDisplayName": "Massimo Camplone",
         "displayName": "Parquet Edit"}
F = "{http://schemas.microsoft.com/appx/manifest/foundation/windows10}"


def test_identity_validation(tmp_path):
    p = tmp_path / "i.json"
    p.write_text(json.dumps({**IDENT, "name": "", "publisher": "Massimo"}), encoding="utf-8-sig")
    with pytest.raises(mm.IdentityError) as e:
        mm.load_identity(p)
    assert "Identity/Name" in str(e.value) and "CN=" in str(e.value)
    p.write_text(json.dumps(IDENT), encoding="utf-8")
    assert mm.load_identity(p) == IDENT


def test_version():
    assert mm.store_version("1.2.0") == "1.2.0.0"
    for bad in ("0.1.0", "1.2", "1.2.x"):
        with pytest.raises(ValueError):
            mm.store_version(bad)


def test_manifest_is_valid_xml_and_escaped():
    r = ET.fromstring(mm.manifest(IDENT, "1.2.0").encode())
    i = r.find(F + "Identity")
    assert i.get("Publisher") == IDENT["publisher"] and i.get("Version") == "1.2.0.0"
    assert r.find(f"{F}Properties/{F}DisplayName").text == "Parquet Edit"
    assert [x.get("Language") for x in r.iter(F + "Resource")] == ["en-US", "it-IT", "es-ES", "ru-RU"]


def test_stage(tmp_path):
    _app = QApplication.instance() or QApplication([])
    app = tmp_path / "app"
    (app / "_internal").mkdir(parents=True)
    (app / mm.EXE).write_bytes(b"MZ")
    root = mm.stage(app, tmp_path / "work", IDENT, "1.2.0")
    text = (root / "AppxManifest.xml").read_text(encoding="utf-8")
    import re
    for ref in set(re.findall(r"Assets\\[\w.]+", text)):
        assert (root / ref.replace("\\", "/")).is_file(), ref
    sizes = {n: (QImage(str(root / "Assets" / n)).width(), QImage(str(root / "Assets" / n)).height())
             for n in os.listdir(root / "Assets")}
    assert sizes["Square150x150Logo.scale-200.png"] == (300, 300) and sizes["Wide310x150Logo.png"] == (310, 150)
    assert sizes["Square44x44Logo.targetsize-256_altform-unplated.png"] == (256, 256)
    assert (root / "licenze" / "LICENZE-TERZE-PARTI.txt").is_file() and (root / "licenze" / "pyarrow").is_dir()
    assert not (tmp_path / "work" / "pri" / "_internal").exists()
