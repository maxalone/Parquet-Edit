"""Comportamenti specifici di Linux: link simbolici, permessi, integrazione con il desktop."""
import os
import shutil
import stat
import subprocess
import sys
import time

import pyarrow.parquet as pq
import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from tests.test_safety import edit, write  # noqa: E402
from pqedit import desktop, jsonl  # noqa: E402
from pqedit.core import DataStore, EditorError  # noqa: E402
from pqedit.recovery import Recovery  # noqa: E402

pytestmark = pytest.mark.skipif(os.name != "posix", reason="solo Linux e macOS")
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def mode(p):
    return stat.S_IMODE(os.stat(p).st_mode)


def test_save_follows_symlink(tmp_path):
    real = write(tmp_path / "dati" / "vero.parquet")
    link = str(tmp_path / "link.parquet")
    os.symlink(real, link)
    st = DataStore.load(link)
    edit(st, 0, "nome", "nuovo").apply()
    st.save(link)
    assert os.path.islink(link)
    assert pq.read_table(real).column("nome")[0].as_py() == "nuovo"
    assert os.path.exists(link + ".bak") and not st.changed_on_disk()
    assert sorted(os.listdir(tmp_path / "dati")) == ["vero.parquet"]
    out, dst = str(tmp_path / "out.jsonl"), str(tmp_path / "dati" / "out.jsonl")
    open(dst, "w").close()
    os.symlink(dst, out)
    jsonl.export(st, out)
    assert os.path.islink(out) and "nuovo" in open(dst, encoding="utf-8").read()


@pytest.mark.parametrize("bits", [0o600, 0o664])
def test_save_keeps_permissions(tmp_path, bits):
    p = write(tmp_path / "a.parquet")
    os.chmod(p, bits)
    st = DataStore.load(p)
    edit(st, 0, "nome", "x").apply()
    st.save(p)
    assert mode(p) == bits and mode(p + ".bak") == bits


def test_private_file_is_never_readable_while_saving(tmp_path):
    p = write(tmp_path / "a.parquet")
    os.chmod(p, 0o600)
    st = DataStore.load(p)
    edit(st, 0, "nome", "x").apply()
    seen = []
    st.save(p, progress=lambda *_: seen.extend(mode(f) for f in tmp_path.glob(".a.parquet.*.tmp")))
    assert seen and set(seen) == {0o600}


def test_read_only_file_is_refused(tmp_path, monkeypatch):
    p = write(tmp_path / "a.parquet")
    before = open(p, "rb").read()
    st = DataStore.load(p)
    edit(st, 0, "nome", "x").apply()
    monkeypatch.setattr(os, "access", lambda *a, **k: False)
    with pytest.raises(EditorError, match="sola lettura"):
        st.save(p)
    assert open(p, "rb").read() == before and os.listdir(tmp_path) == ["a.parquet"]


def test_recovery_folder_is_private(tmp_path):
    r = Recovery(str(tmp_path / "rec"))
    r.snapshot(DataStore.load(write(tmp_path / "a.parquet")), None, None)
    r.wait()
    assert mode(tmp_path / "rec") == 0o700
    r.clear()


# ------------------------------------------------------------------ menu delle applicazioni

@pytest.fixture
def appimage(tmp_path, monkeypatch):
    appdir = tmp_path / "appdir"
    shutil.copytree(os.path.join(ROOT, "linux"), appdir)
    shutil.copyfile(os.path.join(ROOT, "assets", "icon.png"), appdir / (desktop.APP_ID + ".png"))
    monkeypatch.setenv("APPDIR", str(appdir))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    f = tmp_path / 'Le mie app' / 'Parquet "$x`.AppImage'
    f.parent.mkdir()
    f.write_text("#!/bin/sh\nprintf '%s|' \"$@\" > \"$OUT\"\n")
    f.chmod(0o755)
    monkeypatch.setenv("APPIMAGE", str(f))
    return f


def test_install_and_uninstall(appimage, tmp_path):
    assert desktop.available() and not desktop.installed()
    desktop.install()
    assert desktop.installed()
    entry = tmp_path / "share" / "applications" / (desktop.APP_ID + ".desktop")
    text = entry.read_text(encoding="utf-8")
    assert "application/vnd.apache.parquet" in text
    desktop.uninstall()
    assert not desktop.installed()
    left = [p for p in (tmp_path / "share").rglob("*") if p.is_file() and desktop.APP_ID in p.name]
    assert left == []


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="serve GLib")
def test_desktop_entry_really_starts(appimage, tmp_path):
    gio = shutil.which("gio")
    if not gio:
        pytest.skip("gio non installato")
    desktop.install()
    out = tmp_path / "out.txt"
    entry = tmp_path / "share" / "applications" / (desktop.APP_ID + ".desktop")
    subprocess.run([gio, "launch", str(entry), str(tmp_path / "a b.parquet")], check=True,
                   env={**os.environ, "OUT": str(out)}, timeout=20)
    for _ in range(50):
        if out.exists() and out.read_text():
            break
        time.sleep(0.1)
    assert out.read_text() == str(tmp_path / "a b.parquet") + "|"


def test_entry_names_the_icon_file(appimage, tmp_path):
    """Con il solo nome GNOME puo' mostrare un'icona generica fino al nuovo accesso."""
    desktop.install()
    text = (tmp_path / "share" / "applications" / (desktop.APP_ID + ".desktop")).read_text(encoding="utf-8")
    icon = next(x[5:] for x in text.splitlines() if x.startswith("Icon="))
    assert os.path.isabs(icon) and os.path.getsize(icon) > 0
    assert desktop._exec_target(text) == str(appimage)


def test_repair_updates_only_our_or_orphan_entries(appimage, tmp_path, monkeypatch):
    entry = tmp_path / "share" / "applications" / (desktop.APP_ID + ".desktop")
    desktop.repair()
    assert not entry.exists()                                   # non aggiunge la voce da solo
    desktop.install()
    good = entry.read_text(encoding="utf-8")
    entry.write_text(good.replace("Icon=" + str(tmp_path), "Icon=vecchia"), encoding="utf-8")
    desktop.repair()
    assert entry.read_text(encoding="utf-8") == good            # voce della 1.5.0
    other = tmp_path / "altra.AppImage"
    other.write_text("")
    foreign = good.replace(desktop._exec_line(str(appimage)), desktop._exec_line(str(other)))
    entry.write_text(foreign, encoding="utf-8")
    desktop.repair()
    assert entry.read_text(encoding="utf-8") == foreign         # avvia un'altra copia che esiste
    other.unlink()
    desktop.repair()
    assert entry.read_text(encoding="utf-8") == good            # AppImage spostato


def test_slow_system_command_does_not_block_install(appimage, monkeypatch):
    def slow(cmd, **k):
        raise subprocess.TimeoutExpired(cmd, 20)
    monkeypatch.setattr(desktop.shutil, "which", lambda c: "/bin/" + c)
    monkeypatch.setattr(desktop.subprocess, "run", slow)
    desktop.install()
    assert desktop.installed()


def test_every_click_answers(appimage, tmp_path, monkeypatch):
    """Il pulsante non ha uno stato acceso o spento: aggiunge e conferma, poi chiede se togliere."""
    from PySide6.QtWidgets import QApplication, QMessageBox
    from pqedit import ui
    app = QApplication.instance() or QApplication([])
    said, answers = [], [-1, 0]
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: said.append(a[2]))
    monkeypatch.setattr(ui.MainWindow, "_ask", lambda self, text, b, *a: (said.append(text), answers.pop(0))[1])
    monkeypatch.setattr(ui.MainWindow, "SETTINGS", ("ParquetEditorTest", "ParquetEditorTest"))
    monkeypatch.setattr(ui.MainWindow, "RECOVERY_DIR", str(tmp_path / "rec"))
    w = ui.MainWindow()
    try:
        assert not w.a_desktop.isCheckable()
        state = []
        for _ in range(3):
            w.a_desktop.trigger()
            app.processEvents()
            state.append(desktop.installed())
        assert state == [True, True, False] and len(said) == 4
    finally:
        w.close()


def test_percent_is_escaped():
    assert desktop._exec_line("/a/100%.AppImage") == 'Exec="/a/100%%.AppImage" %f'


def test_child_processes_get_the_system_libraries():
    env = {"LD_LIBRARY_PATH": "/tmp/.mount/_internal", "LD_LIBRARY_PATH_ORIG": "/opt/lib", "A": "1"}
    desktop.restore_env(env)
    assert env == {"LD_LIBRARY_PATH": "/opt/lib", "A": "1"}
    env = {"LD_LIBRARY_PATH": "/tmp/.mount/_internal"}
    desktop.restore_env(env)
    assert env == {}
