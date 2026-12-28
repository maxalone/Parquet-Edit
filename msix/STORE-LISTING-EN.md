# English listing for Partner Center

## Short description
Check and fix AI datasets: find problems in the conversations and embeddings of Parquet and JSONL files, and edit them in a grid.

## Description
Parquet Edit checks and fixes the datasets used to train and evaluate AI models. It opens Parquet and JSONL files in a grid, lists the issues in conversations and embeddings, and explains each one. Everything happens on your computer: your data is not sent anywhere.

DATASET CHECKS
- Conversations in role/content, role/text and from/value format: unknown or misplaced roles, empty messages, missing final reply
- Incomplete tool calls: with no result, no name or invalid arguments
- Possible access keys and personal data: emails, phone numbers, Italian tax codes, IBANs, cards
- Embeddings: all-zero vectors, missing or invalid values, different sizes
- Overlaps between two files, such as training and test
- Duplicate rows, empty values and text lengths

FIXING
- One click takes you to the conversation, at the point of the issue
- Every issue has an explanation; where there is only one solution, the app proposes it and changes nothing until you confirm
- Conversations are edited one message at a time
- When you export a JSONL file again, the rows and fields you did not edit stay as they were

PARQUET EDITOR
- Edit cells directly, with every value checked against the column type
- Rows and columns: insert, duplicate, delete, rename, move, change type
- Filters, sorting, find and replace, undo and redo, copy and paste with Excel
- CSV import with detection of encoding, separator, number and date formats; CSV and JSONL export
- Nested structures (struct, list, map) editable as JSON
- Types, schema and metadata preserved; optional key column with no NULLs or duplicates
- Atomic saving with a .bak copy, a warning if another program changes the file, recovery after a crash

The checks look for patterns: there can be false alarms and missed cases, so an empty list does not prove that a file is free of personal data. The whole file is loaded into memory: files larger than your RAM need a different tool. Files of Delta, Iceberg and Hudi tables open read-only.

Interface in English, Italian, Spanish and Russian, chosen from the Windows language. Author: Massimo Camplone - https://tangram.page

## Search terms
parquet, jsonl, dataset, LLM, embedding, csv, editor

## What's new in 1.5.1
Far fewer false alarms in the conversation check. It also recognizes the role/text format and more tool-call formats. An issue shared by more than half of the file is listed once, with the number of rows. When you export a JSONL file again, only what you edited changes, and if you replace the file a .bak copy is kept. For an empty conversation, two messages are ready for you to write.

## Links
- Website: https://parquetedit.tangram.page/en/
- Privacy: https://parquetedit.tangram.page/en/privacy.html
- Support: https://github.com/maxalone/Parquet-Edit/issues
