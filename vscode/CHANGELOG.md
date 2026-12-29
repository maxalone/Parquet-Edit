# Changelog

## 0.4.0

- One “Check everything” with a list of all the checks: issues found, fixed, deleted, ignored and left.
- Keys and personal data are searched in every text column, not only in conversations. Duplicate rows are listed among the issues.
- “Create report”: an HTML page or a JSON file you can share, with what was found and what changed in the file. It never contains the values found.
- Reads tool calls written in the text inside `<tool_call>` and reports the ones that are not valid JSON. Python decorators and system services are no longer taken for emails.
- Un solo «Controlla tutto» con l'elenco di tutti i controlli: problemi trovati, corretti, eliminati, ignorati e rimasti.
- Chiavi e dati personali si cercano in tutte le colonne di testo, non solo nelle conversazioni. Le righe duplicate compaiono tra i problemi.
- «Crea report»: una pagina HTML o un file JSON da condividere, con ciò che è stato trovato e ciò che è cambiato nel file. Non contiene mai i valori trovati.
- Legge le chiamate a strumenti scritte nel testo dentro `<tool_call>` e segnala quelle che non sono JSON valido. I decoratori Python e i servizi di sistema non sono più presi per email.

## 0.3.0

- Finds duplicate rows inside the same file: choose the columns, see which rows are repeated, delete them keeping the first. The deletion can be undone.
- Spanish and Russian, in addition to English and Italian.
- Guide to all the issues, with explanations and examples, as in the Parquet Edit app.
- Errors in invalid JSONL lines are explained in your language, with the position.
- Trova le righe doppie dentro lo stesso file: scegli le colonne, vedi quali righe si ripetono, le elimini tenendo la prima. L'eliminazione si può annullare.
- Spagnolo e russo, oltre a italiano e inglese.
- Guida a tutti i problemi, con spiegazioni ed esempi, come nell'app Parquet Edit.
- Gli errori nelle righe JSONL non valide sono spiegati nella tua lingua, con la posizione.

## 0.2.2

- Far fewer false alarms, after a trial on public datasets: empty system prompts, prompts whose reply is in another column, more tool-call formats, placeholder and office addresses, numbers that are not phones or cards. A structural issue shared by more than half of the rows is listed once.
- Reads `role`/`text` conversations. Finds Python in the virtual and conda environments of your home folder.
- Molti meno falsi allarmi, dopo una prova su dataset pubblici: system vuoti, domande con la risposta in un'altra colonna, altri formati di chiamata agli strumenti, indirizzi segnaposto e d'ufficio, numeri che non sono telefoni o carte. Un problema di struttura comune a più di metà delle righe compare una volta sola.
- Legge le conversazioni `role`/`text`. Trova Python negli ambienti virtuali e conda della cartella personale.

## 0.2.1

- First version in the extension catalogs, as `Tangrampage.chat-dataset-checks`. It replaces the versions distributed on GitHub (0.1.x and 0.2.0), which it offers to remove.
- Prima versione nei cataloghi, come `Tangrampage.chat-dataset-checks`. Sostituisce le versioni distribuite su GitHub (0.1.x e 0.2.0) e propone di rimuoverle.
