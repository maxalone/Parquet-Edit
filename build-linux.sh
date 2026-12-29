#!/usr/bin/env bash
# Crea dist/ParquetEdit-VERSIONE-x86_64.AppImage. Uso: bash build-linux.sh [--skip-tests]
# Va eseguito su Ubuntu 22.04 (o Mint 21), cosi' il pacchetto funziona anche sulle distribuzioni piu' recenti.
# Servono: Python 3.12 (o successivo) con venv, binutils, curl e le librerie elencate nel README.
set -euo pipefail
cd "$(dirname "$0")"

TOOL_URL=https://github.com/AppImage/appimagetool/releases/download/1.9.1/appimagetool-x86_64.AppImage
TOOL_SHA=ed4ce84f0d9caff66f50bcca6ff6f35aae54ce8135408b3fa33abfc3cb384eb0
RUNTIME_URL=https://github.com/AppImage/type2-runtime/releases/download/20251108/runtime-x86_64
RUNTIME_SHA=2fca8b443c92510f1483a883f60061ad09b46b978b2631c807cd873a47ec260d

step() { printf '\n==> %s\n' "$1"; }
[ "$(uname -m)" = x86_64 ] || { echo "Per ora il pacchetto si crea solo su x86_64." >&2; exit 1; }
command -v objdump >/dev/null || { echo "Manca objdump: installa binutils." >&2; exit 1; }

WORK=${PARQUETEDIT_BUILD:-${XDG_CACHE_HOME:-$HOME/.cache}/parquetedit-build}
PY=${PYTHON:-python3}
mkdir -p "$WORK/tools"
"$PY" -c 'import sys; sys.exit(sys.version_info < (3, 10))' || { echo "Serve Python 3.10 o successivo." >&2; exit 1; }

step "Ambiente Python"
[ -x "$WORK/venv/bin/python" ] || "$PY" -m venv "$WORK/venv"
VPY="$WORK/venv/bin/python"
"$VPY" -m pip install --disable-pip-version-check -q -r requirements-dev.txt

if [ "${1:-}" != --skip-tests ]; then
  step "Test automatici"
  QT_QPA_PLATFORM=offscreen "$VPY" -m pytest -q tests -p no:cacheprovider
fi

step "Creazione eseguibile (PyInstaller)"
"$VPY" -m PyInstaller --noconfirm --clean --windowed --onedir --name ParquetEditor \
  --distpath "$WORK/dist" --workpath "$WORK/work" --specpath "$WORK" \
  --exclude-module pandas --exclude-module tkinter --exclude-module matplotlib --exclude-module IPython \
  run.py >"$WORK/pyinstaller.log" 2>&1 || { tail -30 "$WORK/pyinstaller.log" >&2; exit 1; }

step "Strumenti AppImage"
fetch() {   # url sha256 destinazione
  echo "$2  $3" | sha256sum -c --status 2>/dev/null || curl -fsSL --retry 3 -o "$3" "$1"
  echo "$2  $3" | sha256sum -c --quiet
}
fetch "$TOOL_URL" "$TOOL_SHA" "$WORK/tools/appimagetool"
fetch "$RUNTIME_URL" "$RUNTIME_SHA" "$WORK/tools/runtime"
chmod +x "$WORK/tools/appimagetool"

step "Creazione AppImage"
VERSION=$(sed -n 's/^APP_VERSION = "\(.*\)"$/\1/p' pqedit/ui.py)
NAME="ParquetEdit-$VERSION-x86_64.AppImage"
"$VPY" linux/make_appimage.py --app "$WORK/dist/ParquetEditor" --work "$WORK/appimage" \
  --tool "$WORK/tools/appimagetool" --runtime "$WORK/tools/runtime" --out "$WORK/$NAME"

step "Verifica (--selftest)"
APPIMAGE_EXTRACT_AND_RUN=1 "$WORK/$NAME" --selftest

step "Verifica (--check)"
printf '{"a": "x"}\n' >"$WORK/pulito.jsonl"
printf '{"a": "x"}\n{rotta\n' >"$WORK/rotto.jsonl"
APPIMAGE_EXTRACT_AND_RUN=1 "$WORK/$NAME" --check "$WORK/pulito.jsonl"
code=0; APPIMAGE_EXTRACT_AND_RUN=1 "$WORK/$NAME" --check "$WORK/rotto.jsonl" || code=$?
[ "$code" = 1 ] || { echo "--check: atteso 1, uscito $code" >&2; exit 1; }

mkdir -p dist
cp "$WORK/$NAME" "dist/$NAME"
printf '\nFatto: dist/%s\n' "$NAME"
