"""Crea il pacchetto MSIX per il Microsoft Store.

  python msix/make_msix.py --check
  python msix/make_msix.py --app <cartella exe> --work <cartella lavoro> --tools <cartella makeappx> --out <file.msix>

Il pacchetto non e' firmato: lo firma Microsoft dopo la certificazione.
"""
import argparse
import importlib.metadata as md
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
EXE = "ParquetEditor.exe"
LICENSED = ["PySide6", "PySide6_Essentials", "PySide6_Addons", "shiboken6", "pyarrow", "numpy", "pyinstaller"]
SCALES = (125, 150, 200, 400)
TARGETS = (16, 20, 24, 30, 32, 36, 40, 48, 60, 64, 72, 80, 96, 256)


class IdentityError(Exception):
    pass


def load_identity(path=HERE / "identita.json") -> dict:
    d = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    d = {k: str(v).strip() for k, v in d.items()}
    err = []
    if not re.fullmatch(r"[A-Za-z0-9.\-]{3,50}", d.get("name", "")):
        err.append('"name": manca o non valido (Package/Identity/Name, es. 12345MassimoCamplone.ParquetEdit)')
    if not re.match(r"CN=\S", d.get("publisher", "")):
        err.append('"publisher": manca o non valido (Package/Identity/Publisher, inizia con CN=)')
    for k in ("publisherDisplayName", "displayName"):
        if not d.get(k):
            err.append(f'"{k}": manca')
    if err:
        raise IdentityError("Completa msix\\identita.json con i valori di Partner Center > Product identity:\n  - "
                            + "\n  - ".join(err))
    return d


def store_version(v: str) -> str:
    parts = v.split(".")
    if len(parts) != 3 or not all(p.isdigit() and int(p) <= 65535 for p in parts) or int(parts[0]) == 0:
        raise ValueError(f"Versione non valida per lo Store: {v}")
    return v + ".0"            # la quarta cifra e' riservata allo Store


def manifest(ident: dict, version: str) -> str:
    name, disp = quoteattr(ident["name"]), ident["displayName"]
    return f'''<?xml version="1.0" encoding="utf-8"?>
<Package xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
         xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"
         xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"
         IgnorableNamespaces="uap rescap">
  <Identity Name={name} Publisher={quoteattr(ident["publisher"])} Version="{store_version(version)}" ProcessorArchitecture="x64" />
  <Properties>
    <DisplayName>{escape(disp)}</DisplayName>
    <PublisherDisplayName>{escape(ident["publisherDisplayName"])}</PublisherDisplayName>
    <Logo>Assets\\StoreLogo.png</Logo>
  </Properties>
  <Dependencies>
    <TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.19041.0" MaxVersionTested="10.0.26100.0" />
  </Dependencies>
  <Resources>
    <Resource Language="en-US" />
    <Resource Language="it-IT" />
    <Resource Language="es-ES" />
    <Resource Language="ru-RU" />
  </Resources>
  <Applications>
    <Application Id="ParquetEdit" Executable="{EXE}" EntryPoint="Windows.FullTrustApplication">
      <uap:VisualElements DisplayName={quoteattr(disp)} Description="Editor for Apache Parquet files, with CSV import"
                          BackgroundColor="transparent" Square150x150Logo="Assets\\Square150x150Logo.png"
                          Square44x44Logo="Assets\\Square44x44Logo.png">
        <uap:DefaultTile Wide310x150Logo="Assets\\Wide310x150Logo.png" />
      </uap:VisualElements>
      <Extensions>
        <uap:Extension Category="windows.fileTypeAssociation">
          <uap:FileTypeAssociation Name="parquet">
            <uap:DisplayName>Apache Parquet</uap:DisplayName>
            <uap:Logo>Assets\\Square44x44Logo.png</uap:Logo>
            <uap:SupportedFileTypes>
              <uap:FileType>.parquet</uap:FileType>
              <uap:FileType>.parq</uap:FileType>
              <uap:FileType>.pq</uap:FileType>
            </uap:SupportedFileTypes>
          </uap:FileTypeAssociation>
        </uap:Extension>
      </Extensions>
    </Application>
  </Applications>
  <Capabilities>
    <rescap:Capability Name="runFullTrust" />
  </Capabilities>
</Package>
'''


def make_assets(dest: Path):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QGuiApplication, QPainter, QPixmap
    from pqedit.ui import icon_pixmap
    _app = QGuiApplication.instance() or QGuiApplication([])
    dest.mkdir(parents=True, exist_ok=True)

    def save(name, w, h, frac):
        pm = QPixmap(w, h)
        pm.fill(Qt.GlobalColor.transparent)
        s = max(1, round(min(w, h) * frac))
        p = QPainter(pm)
        p.drawPixmap((w - s) // 2, (h - s) // 2, icon_pixmap(s))
        p.end()
        if not pm.save(str(dest / name), "PNG"):
            raise OSError(f"Impossibile scrivere {name}")

    for base, w, h, frac in (("Square44x44Logo", 44, 44, 1.0), ("Square150x150Logo", 150, 150, 0.6),
                             ("Wide310x150Logo", 310, 150, 0.6), ("StoreLogo", 50, 50, 1.0)):
        save(f"{base}.png", w, h, frac)          # senza qualificatore = scala 100
        for sc in SCALES:
            save(f"{base}.scale-{sc}.png", int(w * sc / 100 + 0.5), int(h * sc / 100 + 0.5), frac)
    for t in TARGETS:
        for suffix in ("", "_altform-unplated", "_altform-lightunplated"):
            save(f"Square44x44Logo.targetsize-{t}{suffix}.png", t, t, 1.0)


def copy_licenses(dest: Path):
    dest.mkdir(parents=True, exist_ok=True)
    shutil.copy2(HERE / "LICENZE-TERZE-PARTI.txt", dest)
    for lic in (Path(sys.base_prefix) / "LICENSE.txt", Path(sys.base_prefix) / "LICENSE"):
        if lic.is_file():
            (dest / "Python").mkdir(exist_ok=True)
            shutil.copy2(lic, dest / "Python" / "LICENSE.txt")
            break
    for pkg in LICENSED:
        try:
            files = md.files(pkg) or []
        except md.PackageNotFoundError:
            continue
        n = 0
        for f in files:
            if ".dist-info" in str(f) and re.search(r"licen|copying|notice", str(f), re.I):
                src = Path(f.locate())
                if src.is_file():
                    n += 1
                    (dest / pkg).mkdir(exist_ok=True)
                    shutil.copy2(src, dest / pkg / f"{n:02d}-{src.name}")


def stage(app: Path, work: Path, ident: dict, version: str) -> Path:
    if not (app / EXE).is_file() or not (app / "_internal").is_dir():
        raise FileNotFoundError(f"Cartella dell'eseguibile incompleta: {app}")
    if work.exists():
        shutil.rmtree(work)
    root = work / "stage"
    shutil.copytree(app, root)
    make_assets(root / "Assets")
    copy_licenses(root / "licenze")
    (root / "AppxManifest.xml").write_text(manifest(ident, version), encoding="utf-8")
    # cartella separata per makepri: nomi di file e cartelle di Qt non vanno letti come qualificatori
    pri = work / "pri"
    shutil.copytree(root / "Assets", pri / "Assets")
    shutil.copy2(root / "AppxManifest.xml", pri)
    return root


def run(cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, errors="replace")
    if r.returncode:
        raise RuntimeError(f"{Path(cmd[0]).name} fallito ({r.returncode}):\n{(r.stdout + r.stderr)[-3000:]}")


def pack(work: Path, root: Path, tools: Path, out: Path):
    cfg = work / "priconfig.xml"
    run([tools / "makepri.exe", "createconfig", "/cf", cfg, "/dq", "en-US", "/o"])
    raw = cfg.read_bytes()
    text = raw.decode("utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig")
    # senza <packaging> makepri produce un solo resources.pri invece di uno per scala
    text = re.sub(r"<packaging>.*?</packaging>", "", text, flags=re.S)
    text = re.sub(r"^<\?xml.*?\?>", '<?xml version="1.0" encoding="utf-8"?>', text)
    cfg.write_text(text, encoding="utf-8")
    run([tools / "makepri.exe", "new", "/pr", work / "pri", "/cf", cfg, "/mn", root / "AppxManifest.xml",
         "/of", root / "resources.pri", "/o"])
    out.parent.mkdir(parents=True, exist_ok=True)
    run([tools / "makeappx.exe", "pack", "/o", "/h", "SHA256", "/d", root, "/p", out])


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    for a in ("--app", "--work", "--tools", "--out"):
        ap.add_argument(a, type=Path)
    a = ap.parse_args()
    try:
        ident = load_identity()
        if a.check:
            return 0
        from pqedit.ui import APP_VERSION
        root = stage(a.app, a.work, ident, APP_VERSION)
        pack(a.work, root, a.tools, a.out)
    except (IdentityError, RuntimeError, OSError, ValueError) as e:
        print(f"ERRORE: {e}", file=sys.stderr)
        return 1
    print(f"Creato {a.out} (versione {store_version(APP_VERSION)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
