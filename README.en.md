# Parquet Edit

[Italiano](README.md)

Desktop editor for Apache Parquet files. It works like a spreadsheet but preserves the file's types, schema and metadata. It also imports CSV and JSONL files.

![Parquet Edit](assets/screenshot-en.png)

Website: [parquetedit.tangram.page](https://parquetedit.tangram.page/en/) · Author: **Massimo Camplone** - [tangram.page](https://tangram.page) · License: [Apache 2.0](LICENSE)

## Linux

Download `ParquetEdit-VERSION-x86_64.AppImage` from the [releases](https://github.com/maxalone/Parquet-Edit/releases/latest), then:

```bash
chmod +x ParquetEdit-*.AppImage && ./ParquetEdit-*.AppImage
```

- Needs an x86_64 processor and glibc 2.34 or later: Ubuntu 22.04, Linux Mint 21, Debian 12, Fedora 36 and newer. Works on X11 and Wayland.
- *Help → Show in the applications menu* (or `--install`) adds the menu entry and opens `.parquet` files with a double click. The same item, or `--uninstall`, removes it.
- If the system cannot mount the AppImage (no FUSE), start it with `--appimage-extract-and-run`.
- Saving through a symbolic link updates the file it points to. Permissions and group are kept, and a read-only file is not replaced.
- Recovery copies and the error log are in `~/.local/share/ParquetEditor`.

To build it, use Ubuntu 22.04 or Mint 21 with Python 3.12: `bash build-linux.sh`. The system libraries it needs are listed in `.github/workflows/build-linux.yml`.

## Run from source

Python 3.10 or later, on Windows or Linux (macOS is untested):

```powershell
py -3 -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt; .\.venv\Scripts\python run.py
```

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/python run.py
```

## Build on Windows

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

The script installs the dependencies, runs the tests, creates `dist\ParquetEditor\ParquetEditor.exe` and the portable `dist\ParquetEditor-<version>-win64.zip`, and checks the executable with `--selftest`. Add `-Msix` to create the Microsoft Store package `dist\ParquetEdit-<version>.msix`, `-Force` to replace packages of the same version already in `dist`, or `-OneFile` for a single `.exe`.

## What it does

- Edits cells in a grid that handles millions of rows. Every value is checked against the column type.
- Inserts, duplicates and deletes rows. Adds, renames, moves, converts and deletes columns.
- Filters, sorts, finds and replaces. Undo works even after saving.
- Copies and pastes with Excel. Imports and exports CSV.
- Edits struct, list and map values as JSON.
- Saves atomically: it writes a temporary file, checks it, keeps the previous version as `.bak`, then replaces the original.
- Preserves schema, `NOT NULL` columns, metadata, compression, row group size, dictionary columns and INT96 timestamps.

## Data protection

- Warns if another program rewrote the file while it was open, and never overwrites it without asking.
- Opens files that belong to Delta, Iceberg or Hudi tables read-only, and refuses to save inside a table folder.
- Keeps the version from the start of the session as `.bak`.
- Recovers unsaved changes after a crash. The recovery copy is stored unencrypted in `%LOCALAPPDATA%\ParquetEditor\recovery`, deleted when you save or discard, and can be turned off in the File menu.
- Optional key column that rejects NULLs and duplicates.

## AI datasets

- Imports and exports JSONL without reinterpreting text values.
- Reading pane (F7) for long texts and `role`/`content` or `from`/`value` conversations.
- Shows embeddings as "vector · 1,536 values", with norm and range in the pane.
- Dataset check (Ctrl+Shift+D): duplicate rows on the columns you choose, empty values, text lengths.

## Dates and numbers

The interface is Italian when Italian is the first system language, English otherwise. You can change it in *View → Lingua / Language*.

In English, an ambiguous date such as `03/04/2026` is rejected instead of guessed. Type `2026-04-03`, or set the order in *View → Date order*. CSV import has its own setting, detected when the file contains a day after the 12th.

## Limits

- The whole file is loaded into memory. For files larger than your RAM use an engine such as DuckDB.
- One file at a time; partitioned datasets are not supported.
- Parquet has no unique keys: the key column is a check made by the editor, not a property of the file.

## License

Copyright 2026 Massimo Camplone. [Apache 2.0](LICENSE). Keep the credits in [NOTICE](NOTICE) when redistributing. Third-party components are listed in [msix/LICENZE-TERZE-PARTI.txt](msix/LICENZE-TERZE-PARTI.txt).
