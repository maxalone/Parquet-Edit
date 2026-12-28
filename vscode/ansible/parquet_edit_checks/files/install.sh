#!/bin/bash
# Installa il plugin di code-server "Parquet Edit: controllo dataset" per tutti gli utenti, con il suo Python.
# Si puo' ripetere: se non c'e' niente da fare non cambia niente. L'ultima riga e' CHANGED oppure OK.
# Installs the extension for all users of code-server, with its own Python. Safe to repeat.
#
#   install.sh [--code-server CARTELLA]  dove si trova code-server (contiene lib/vscode); da solo cerca i posti usuali
#              [--prefix CARTELLA]       dove creare l'ambiente Python (predefinito /opt/parquet-edit)
#              [--python COMANDO]        Python 3.9+ da cui creare l'ambiente (predefinito: il primo adatto)
#              [--use-python PERCORSO]   usa questo Python, che ha gia' PyArrow e NumPy, senza creare niente
#              [--wheels CARTELLA]       pacchetti gia' scaricati, per server senza Internet
#              [--uninstall]
set -euo pipefail
umask 022
unset PYTHONPATH PYTHONHOME PIP_USER PIP_TARGET PIP_PREFIX

here=$(cd "$(dirname "$0")" && pwd)
vsix=$here/parquet-edit-checks.vsix
name=tangrampage.chat-dataset-checks
olds='tangram.parquet-edit-checks tangram-page.chat-dataset-checks'      # identificativi della 0.1.x e della 0.2.0
known=/etc/parquet-edit/python-path      # lo legge anche il plugin installato da un catalogo
root='' prefix=/opt/parquet-edit base='' use='' wheels='' remove=0 changed=0
die() { echo "ERRORE / ERROR: $*" >&2; exit 1; }
while [ $# -gt 0 ]; do
  case $1 in
    --uninstall) remove=1; shift; continue ;;
    --code-server|--prefix|--python|--use-python|--wheels) [ $# -ge 2 ] || die "$1: manca il valore / missing value" ;;
    *) die "opzione sconosciuta / unknown option: $1" ;;
  esac
  case $1 in
    --code-server) root=$2 ;; --prefix) prefix=$2 ;; --python) base=$2 ;; --use-python) use=$2 ;; --wheels) wheels=$2 ;;
  esac
  shift 2
done
case $prefix in /*/*) ;; *) die "--prefix: serve una cartella dedicata, per esempio /opt/parquet-edit" ;; esac

# ---- code-server
if [ -z "$root" ]; then
  bin=$(command -v code-server || true)
  for d in ${bin:+"$(dirname "$(dirname "$(readlink -f "$bin")")")"} /usr/lib/code-server /usr/local/lib/code-server /opt/code-server; do
    if [ -d "$d/lib/vscode/extensions" ]; then root=$d; break; fi
  done
  [ -n "$root" ] || die "code-server non trovato: indica la cartella con --code-server / code-server not found: use --code-server"
fi
ext=$root/lib/vscode/extensions
[ -d "$ext" ] || die "$ext non esiste / does not exist"
target=$ext/$name

if [ $remove = 1 ]; then
  if [ -e "$target" ]; then rm -rf "$target"; changed=1; fi
  if [ -e "$prefix/venv" ]; then rm -rf "$prefix/venv"; changed=1; fi
  if [ -e "$known" ]; then rm -f "$known"; rmdir /etc/parquet-edit 2>/dev/null || true; changed=1; fi
  for old in $olds; do if [ -e "$ext/$old" ]; then rm -rf "$ext/${old:?}"; changed=1; fi; done
  rmdir "$prefix" 2>/dev/null || true
  [ $changed = 1 ] && echo CHANGED || echo OK
  exit 0
fi

# ---- Python
works() { "$1" -c 'import sys; assert sys.version_info >= (3, 9); import numpy, pyarrow.parquet' >/dev/null 2>&1; }
if [ -n "$use" ]; then
  works "$use" || die "$use non e' un Python 3.9+ con PyArrow e NumPy / is not a Python 3.9+ with PyArrow and NumPy"
  python=$use
else
  python=$prefix/venv/bin/python
  if ! works "$python"; then
    if [ -z "$base" ]; then
      for p in python3 python3.12 python3.11 python3.13 python3.10 python3.9; do
        if "$p" -c 'import sys, venv, ensurepip; assert sys.version_info >= (3, 9)' >/dev/null 2>&1; then base=$p; break; fi
      done
      [ -n "$base" ] || die "serve Python 3.9 o successivo con il modulo venv (su Debian e Ubuntu: pacchetto python3-venv) / Python 3.9+ with venv is needed"
    fi
    mkdir -p "$prefix"
    rm -rf "$prefix/venv"
    "$base" -m venv "$prefix/venv"
    if ! "$python" -m pip install --disable-pip-version-check --no-cache-dir --only-binary=:all: \
         ${wheels:+--no-index --find-links "$wheels"} pyarrow numpy; then
      rm -rf "$prefix/venv"
      die "PyArrow non installato. Senza Internet usa --wheels / PyArrow not installed. Without Internet use --wheels"
    fi
    works "$python" || die "PyArrow installato ma non si carica / PyArrow installed but does not load"
    changed=1
  fi
fi

# ---- plugin: preparato accanto e messo al suo posto in un colpo solo
sum=$({ sha256sum < "$vsix"; echo "$python"; } | sha256sum | cut -d' ' -f1)
if [ "$(cat "$target/.installed" 2>/dev/null || true)" != "$sum" ]; then
  work=$(mktemp -d "$ext/.parquet-edit-XXXXXX")
  trap 'rm -rf "$work"' EXIT
  "$python" -m zipfile -e "$vsix" "$work"
  echo "$python" > "$work/extension/python-path"
  "$python" -m compileall -q "$work/extension/engine"
  echo "$sum" > "$work/extension/.installed"
  chmod -R u=rwX,go=rX "$work/extension"
  rm -rf "$target"
  mv "$work/extension" "$target"
  if command -v restorecon >/dev/null 2>&1; then restorecon -R "$target" || true; fi
  changed=1
fi

for old in $olds; do if [ -e "$ext/$old" ]; then rm -rf "$ext/${old:?}"; changed=1; fi; done
if [ "$(cat "$known" 2>/dev/null || true)" != "$python" ]; then
  mkdir -p "$(dirname "$known")"
  echo "$python" > "$known"
  chmod 755 "$(dirname "$known")"; chmod 644 "$known"
  changed=1
fi

# ---- prova: il motore parte e risponde
probe=$(printf '%s\n' '{"id":1,"method":"language","params":{"language":"en"}}' | "$python" "$target/engine/server.py")
case $probe in *'"result"'*) ;; *) die "il motore non risponde / the engine does not answer: $probe" ;; esac
echo "code-server: $root"
echo "python: $python"
[ $changed = 1 ] && echo CHANGED || echo OK
