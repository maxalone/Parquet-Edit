# Parquet Edit

[Italiano](README.md)

Desktop editor for Apache Parquet files. It works like a spreadsheet but preserves the file's types, schema and metadata. It also imports CSV and JSONL files.

![Parquet Edit](assets/screenshot-en.png)

Website: [parquetedit.tangram.page](https://parquetedit.tangram.page/en/) · Author: **Massimo Camplone** - [tangram.page](https://tangram.page) · License: [Apache 2.0](LICENSE)

## Run from source

Python 3.10 or later, on Windows, Linux or macOS:

```powershell
py -3 -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt; .\.venv\Scripts\python run.py
```

## Build on Windows

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

The script installs the dependencies, runs the tests, creates `dist\ParquetEditor\ParquetEditor.exe` and a portable zip, and checks the executable with `--selftest`. Add `-Msix` to create the Microsoft Store package, or `-OneFile` for a single `.exe`.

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

The interface is Italian when Italian is the first Windows language, English otherwise. You can change it in *View → Lingua / Language*.

In English, an ambiguous date such as `03/04/2026` is rejected instead of guessed. Type `2026-04-03`, or set the order in *View → Date order*. CSV import has its own setting, detected when the file contains a day after the 12th.

## Limits

- The whole file is loaded into memory. For files larger than your RAM use an engine such as DuckDB.
- One file at a time; partitioned datasets are not supported.
- Parquet has no unique keys: the key column is a check made by the editor, not a property of the file.

## License

Copyright 2026 Massimo Camplone. [Apache 2.0](LICENSE). Keep the credits in [NOTICE](NOTICE) when redistributing. Third-party components are listed in [msix/LICENZE-TERZE-PARTI.txt](msix/LICENZE-TERZE-PARTI.txt).
