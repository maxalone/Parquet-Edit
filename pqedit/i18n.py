"""Lingua dell'interfaccia: italiano (testi nel codice), inglese (EN), spagnolo (lang_es) e russo (lang_ru).

tr("testo {0}", valore) cerca il testo italiano nella tabella della lingua in uso; se manca usa l'inglese.
Un test verifica che ogni testo passato a tr() abbia tutte le traduzioni, con gli stessi segnaposto.
"""
from __future__ import annotations

from .lang_es import ES
from .lang_ru import RU

LANGUAGES = {"it": "Italiano", "en": "English", "es": "Español", "ru": "Русский"}
_lang = "it"
_decimal_comma = True


def language() -> str:
    return _lang


def set_language(code: str, system_decimal: str = ","):
    """system_decimal conta solo per lo spagnolo: virgola in Spagna, punto in Messico e in altri Paesi."""
    global _lang, _decimal_comma
    if code not in LANGUAGES:
        raise ValueError(code)
    _lang = code
    _decimal_comma = system_decimal != "." if code == "es" else code != "en"


def decimal_comma() -> bool:
    """Vero se i numeri si scrivono 1234,5; falso se 1234.5."""
    return _decimal_comma


def pick_language(choice: str, system_languages) -> str:
    """choice: un codice di LANGUAGES oppure altro = automatico: la prima lingua del sistema, se c'e', o l'inglese."""
    if choice in LANGUAGES:
        return choice
    first = next(iter(system_languages), "").lower().replace("_", "-").split("-")[0]
    return first if first in LANGUAGES else "en"


def tr(text: str, *args) -> str:
    out = text if _lang == "it" else TABLES[_lang].get(text) or EN.get(text, text)
    return out.format(*args) if args else out


EN = {
    # ---- tipi
    "testo": "text",
    "booleano": "boolean",
    "intero": "integer",
    "numero (virgola mobile)": "number (floating point)",
    "numero decimale esatto": "exact decimal number",
    "data": "date",
    "data e ora": "date and time",
    "ora": "time",
    "durata ({0})": "duration ({0})",
    "binario": "binary",
    "struttura (JSON)": "struct (JSON)",
    "mappa (JSON)": "map (JSON)",
    "lista (JSON)": "list (JSON)",
    "solo NULL": "NULL only",
    "true / false (anche si / no, 1 / 0)": "true / false (also yes / no, 1 / 0)",
    "3.14 (anche 3,14)": "3.14",
    "123.45 (max {0} cifre, {1} decimali)": "123.45 (up to {0} digits, {1} decimals)",
    "2024-12-31 oppure 31/12/2024": "2024-12-31",
    "2024-12-31 23:59:59 oppure 31/12/2024 23:59": "2024-12-31 23:59:59",
    " (senza offset si assume {0}; con offset: +01:00)": " (without an offset, {0} is assumed; with an offset: +01:00)",
    "numero intero di {0}": "whole number of {0}",
    "0x48656c6c6f oppure testo semplice": "0x48656c6c6f or plain text",
    "JSON, es. ": "JSON, e.g. ",
    '{"chiave": valore}': '{"key": value}',
    "[[chiave, valore], ...]": "[[key, value], ...]",
    # ---- errori di conversione
    "La colonna è obbligatoria (NOT NULL): serve un valore.": "This column is required (NOT NULL): enter a value.",
    "formato ora": "time format",
    "ora fuori intervallo": "time out of range",
    "troppe cifre decimali per la precisione '{0}'": "too many decimal digits for precision '{0}'",
    "serve un oggetto JSON {...}": "a JSON object {...} is required",
    "campi non previsti: {0}": "unexpected fields: {0}",
    "serve un oggetto JSON o una lista di coppie": "a JSON object or a list of pairs is required",
    "ogni elemento della mappa deve essere [chiave, valore]": "each map item must be [key, value]",
    "serve una lista JSON [...]": "a JSON list [...] is required",
    "«{0}» è fuori intervallo per {1}: ammessi da {2} a {3}.": "“{0}” is out of range for {1}: allowed from {2} to {3}.",
    "JSON non valido ({0}, carattere {1}). Formato atteso: {2}": "Invalid JSON ({0}, character {1}). Expected format: {2}",
    " Troppe cifre per la precisione della colonna.": " Too many digits for the column precision.",
    " Fuso orario non risolvibile: indica l'offset, es. +01:00.": " Time zone cannot be resolved: add an offset, e.g. +01:00.",
    "«{0}» non è un valore valido per {1} ({2}).{3}\nEsempio: {4}": "“{0}” is not a valid {1} ({2}).{3}\nExample: {4}",
    "«{0}» è una data ambigua: può essere giorno/mese o mese/giorno. Scrivila come 2024-12-31, oppure scegli "
    "l'ordine in Vista > Ordine delle date.\nEsempio: 2024-12-31":
        "“{0}” is an ambiguous date: it could be day/month or month/day. Type it as 2024-12-31, or choose the order "
        "in View > Date order.\nExample: 2024-12-31",
    # ---- filtri
    "contiene": "contains",
    "non contiene": "does not contain",
    "è NULL": "is NULL",
    "non è NULL": "is not NULL",
    "Per le colonne annidate sono disponibili solo «contiene» e «è NULL».":
        "For nested columns only “contains” and “is NULL” are available.",
    "Valore del filtro non valido: {0}": "Invalid filter value: {0}",
    "Per cercare i NULL usa l'operatore «è NULL».": "To find NULLs use the “is NULL” operator.",
    "La colonna «{0}» ({1}) non è ordinabile.": "Column “{0}” ({1}) cannot be sorted.",
    # ---- colonne e salvataggio
    "colonna_1": "column_1",
    "colonna_{0}": "column_{0}",
    "Il nome della colonna non può essere vuoto.": "The column name cannot be empty.",
    "Esiste già una colonna «{0}».": "A column named “{0}” already exists.",
    "La colonna è obbligatoria (NOT NULL) ma la conversione produce valori NULL.":
        "The column is required (NOT NULL) but the conversion produces NULL values.",
    "  riga {0}: «{1}»": "  row {0}: “{1}”",
    "Conversione a {0} impossibile: alcuni valori non sono convertibili (o perderebbero dati).\n":
        "Cannot convert to {0}: some values cannot be converted (or would lose data).\n",
    "Conversione a {0} non supportata: {1}": "Conversion to {0} is not supported: {1}",
    "Il file deve avere almeno una colonna.": "The file must have at least one column.",
    "Nome di colonna duplicato: «{0}».": "Duplicate column name: “{0}”.",
    "Esiste una colonna senza nome.": "There is a column with no name.",
    "La colonna obbligatoria «{0}» ha {1} valori NULL (righe {2}{3}).":
        "Required column “{0}” has {1} NULL values (rows {2}{3}).",
    "Impossibile salvare:\n• ": "Cannot save:\n• ",
    "Verifica fallita: scritte {0} righe invece di {1}. Il file originale non è stato toccato.":
        "Verification failed: {0} rows written instead of {1}. The original file was not touched.",
    "Impossibile sostituire il file: probabilmente è aperto in un altro programma (Excel, Power BI, un altro "
    "editor...). Chiudilo e riprova.\nIl file originale non è stato modificato.":
        "Cannot replace the file: it is probably open in another program (Excel, Power BI, another editor...). "
        "Close it and try again.\nThe original file was not changed.",
    # ---- profilo
    "Righe": "Rows",
    "Valori distinti": "Distinct values",
    "Minimo": "Minimum",
    "Massimo": "Maximum",
    "Media": "Average",
    "Somma": "Sum",
    # ---- importazione CSV
    "{0} righe avevano meno campi delle intestazioni: completate con celle vuote.":
        "{0} rows had fewer fields than the header: filled with empty cells.",
    "{0} righe avevano campi in più, che sono stati ignorati (righe {1}{2}).":
        "{0} rows had extra fields, which were ignored (rows {1}{2}).",
    "«{0}»: {1} valori avevano zeri iniziali, persi nella conversione a numero. Se sono codici, reimporta la "
    "colonna come «Testo».":
        "“{0}”: {1} values had leading zeros, lost when converted to numbers. If they are codes, import the column "
        "again as “Text”.",
    "«{0}»: {1} valori non validi importati come NULL.": "“{0}”: {1} invalid values imported as NULL.",
    "Il file contiene caratteri non validi per la codifica scelta ({0}).\nNel dialogo di importazione prova un'altra "
    "codifica, di solito «Windows / ANSI (cp1252)».":
        "The file contains characters that are not valid in the chosen encoding ({0}).\nTry another encoding in the "
        "import dialog, usually “Windows / ANSI (cp1252)”.",
    "Il file non è leggibile come CSV con queste impostazioni:\n{0}":
        "The file cannot be read as CSV with these settings:\n{0}",
    "Seleziona almeno una colonna da importare.": "Select at least one column to import.",
    "riga {0}: ": "row {0}: ",
    "valore mancante in colonna obbligatoria": "missing value in a required column",
    "«{0}»": "“{0}”",
    "«{0}» → {1}, {2}{3}": "“{0}” → {1}, {2}{3}",
    "Importazione annullata: alcuni valori non sono convertibili nel tipo scelto.\n\n• ":
        "Import cancelled: some values cannot be converted to the chosen type.\n\n• ",
    "\n\nPer quelle colonne scegli il tipo «Testo», oppure attiva «Valori non validi → NULL».":
        "\n\nChoose the “Text” type for those columns, or turn on “Values that cannot be converted → NULL”.",
    # ---- scelta dei tipi
    "Testo (string)": "Text (string)",
    "Intero (int64)": "Integer (int64)",
    "Intero (int32)": "Integer (int32)",
    "Intero (int16)": "Integer (int16)",
    "Intero (int8)": "Integer (int8)",
    "Numero (double / float64)": "Number (double / float64)",
    "Numero (float / float32)": "Number (float / float32)",
    "Decimale esatto (decimal128)": "Exact decimal (decimal128)",
    "Booleano (bool)": "Boolean (bool)",
    "Data (date32)": "Date (date32)",
    "Data e ora (timestamp[us])": "Date and time (timestamp[us])",
    "Data e ora UTC (timestamp[us, UTC])": "Date and time UTC (timestamp[us, UTC])",
    "Data e ora (timestamp[ns])": "Date and time (timestamp[ns])",
    "Data e ora (timestamp[ms])": "Date and time (timestamp[ms])",
    "Ora (time64[us])": "Time (time64[us])",
    "Binario (binary)": "Binary (binary)",
    "Lista di testi (list<string>)": "List of texts (list<string>)",
    "Lista di interi (list<int64>)": "List of integers (list<int64>)",
    "cifre ": "digits ",
    "decimali ": "decimals ",
    # ---- griglia
    "NULL (nessun valore)": "NULL (no value)",
    "Tipo: <code>{0}</code> — {1}": "Type: <code>{0}</code> — {1}",
    "Obbligatoria (NOT NULL)": "Required (NOT NULL)",
    "Ammette NULL": "Allows NULL",
    "<i>Colonna nuova</i>": "<i>New column</i>",
    "<i>● modificata, non ancora salvata</i>": "<i>● changed, not saved yet</i>",
    "Riga {0} del file originale": "Row {0} of the original file",
    "Riga aggiunta": "Added row",
    "Modifica «{0}»": "Edit “{0}”",
    "Formato: {0}": "Format: {0}",
    "Ctrl+Invio": "Ctrl+Enter",
    "Imposta NULL": "Set to NULL",
    "Formatta JSON": "Format JSON",
    "JSON non valido: {0}": "Invalid JSON: {0}",
    # ---- aggiungi colonna
    "Aggiungi colonna": "Add column",
    "vuoto = NULL": "empty = NULL",
    "Nome:": "Name:",
    "Tipo:": "Type:",
    "Valore iniziale:": "Initial value:",
    "Una colonna obbligatoria (NOT NULL) richiede un valore iniziale per le righe esistenti.":
        "A required column (NOT NULL) needs an initial value for the existing rows.",
    # ---- trova
    "Trova e sostituisci": "Find and replace",
    "Maiuscole/minuscole": "Match case",
    "Solo colonna corrente": "Current column only",
    "Trova:": "Find:",
    "Sostituisci con:": "Replace with:",
    "Trova successivo": "Find next",
    "Precedente": "Previous",
    "Sostituisci tutto": "Replace all",
    "Solo colonne di testo, solo righe visibili (rispetta il filtro)": "Text columns and visible rows only (respects the filter)",
    "Questo file contiene conversazioni ed embedding: vuoi cercare i problemi?":
        "This file contains conversations and embeddings: do you want to look for issues?",
    "Questo file contiene conversazioni: vuoi cercare i problemi?":
        "This file contains conversations: do you want to look for issues?",
    "Questo file contiene embedding: vuoi cercare i problemi?":
        "This file contains embeddings: do you want to look for issues?",
    "Controlla adesso": "Check now",
    "Non mostrare più": "Don't show again",
    "Avviso all'apertura di file con conversazioni o embedding":
        "Notice when opening files with conversations or embeddings",
    "Propone il controllo quando apri uno di questi file": "Offers the check when you open one of these files",
    "Avviso attivo.": "Notice on.",
    "Avviso disattivato: si riattiva dalla scheda Controlli, con «{0}».":
        "Notice off: turn it back on in the Checks tab, with “{0}”.",
    "Chiudi": "Close",
    "Nessun risultato": "No results",
    "Risultato {0} di {1}": "Result {0} of {1}",
    "  (ricominciato dall'inizio)": "  (restarted from the top)",
    "  (ricominciato dalla fine)": "  (restarted from the bottom)",
    "Nessuna occorrenza nelle colonne di testo": "No matches in text columns",
    "Sostituisci «{0}»": "Replace “{0}”",
    "Sostituite {0} celle (Ctrl+Z per annullare)": "{0} cells replaced (Ctrl+Z to undo)",
    # ---- informazioni sul file
    "Informazioni sul file": "File information",
    "Stato:": "Status:",
    "File nuovo, non ancora salvato": "New file, not saved yet",
    "Percorso:": "Path:",
    "Dimensione:": "Size:",
    "byte": "bytes",
    "{0} (non compresso ≈ {1})": "{0} (uncompressed ≈ {1})",
    "Righe:": "Rows:",
    "Colonne:": "Columns:",
    "{0} (prima: {1} righe)": "{0} (first: {1} rows)",
    "Compressione:": "Compression:",
    "Versione formato:": "Format version:",
    "Creato da:": "Created by:",
    "Timestamp INT96:": "INT96 timestamps:",
    "sì (mantenuti al salvataggio)": "yes (kept when saving)",
    "sì": "yes",
    "no": "no",
    "Righe in memoria:": "Rows in memory:",
    "{0} (visibili {1})": "{0} ({1} visible)",
    "Generale": "General",
    "Nome": "Name",
    "Tipo": "Type",
    "Nessun metadato chiave/valore.": "No key/value metadata.",
    "Metadati": "Metadata",
    "chiave": "key",
    "valore": "value",
    # ---- dialogo CSV
    "UTF-8 con BOM": "UTF-8 with BOM",
    "Windows cirillico (cp1251)": "Windows Cyrillic (cp1251)",
    "UTF-16 (Excel «Testo Unicode»)": "UTF-16 (Excel “Unicode Text”)",
    "Virgola  ,": "Comma  ,",
    "Punto e virgola  ;": "Semicolon  ;",
    "Tabulazione": "Tab",
    "Barra verticale  |": "Vertical bar  |",
    "Importa CSV — {0}": "Import CSV — {0}",
    "<b>{0}</b> · {1} · formato rilevato automaticamente, puoi correggerlo qui sotto":
        "<b>{0}</b> · {1} · format detected automatically, you can correct it below",
    "Punto  (1234.56)": "Point  (1,234.56)",
    "Virgola  (1.234,56)": "Comma  (1.234,56)",
    "La prima riga contiene i nomi delle colonne": "The first row contains the column names",
    "Celle vuote nelle colonne di testo → NULL": "Empty cells in text columns → NULL",
    "Valori non convertibili → NULL (altrimenti l'importazione si ferma e indica le righe)":
        "Values that cannot be converted → NULL (otherwise the import stops and lists the rows)",
    "Codifica:": "Encoding:",
    "Separatore:": "Separator:",
    "Decimali:": "Decimals:",
    "Date:": "Dates:",
    "Giorno/mese/anno": "Day/month/year",
    "Mese/giorno/anno": "Month/day/year",
    "Non so: rifiuta le date ambigue": "Not sure: reject ambiguous dates",
    "Rifiuta le date ambigue": "Reject ambiguous dates",
    "Destinazione:": "Destination:",
    "Nuovo file": "New file",
    "Aggiungi le righe in fondo al file aperto": "Append the rows to the open file",
    " ({0} righe)": " ({0} rows)",
    "Importa": "Import",
    "Impossibile leggere il file con queste impostazioni: {0}": "Cannot read the file with these settings: {0}",
    "Colonna nel CSV": "CSV column",
    "Colonna di destinazione": "Destination column",
    "Nome nel Parquet": "Name in Parquet",
    "Esempi": "Examples",
    "(ignora)": "(ignore)",
    "Anteprima su {0} righe": "Preview of {0} rows",
    " (il file è più lungo: i tipi sono dedotti da queste)": " (the file is longer: types are inferred from these)",
    ". Durante l'importazione ogni valore viene comunque verificato.": ". Every value is still checked during the import.",
    " La riga iniziale «sep=» di Excel è stata riconosciuta e saltata.":
        " Excel's initial “sep=” line was recognized and skipped.",
    " I valori vengono convertiti nel tipo della colonna di destinazione; le colonne del file senza corrispondenza "
    "restano NULL.":
        " Values are converted to the type of the destination column; unmatched columns of the file stay NULL.",
    " Codifica incerta: se negli esempi i testi sono illeggibili, cambia «Codifica».":
        " The encoding is uncertain: if the texts in the examples are unreadable, change “Encoding”.",
    " Alcune date sono ambigue: scegli l'ordine in «Date» per importarle come date.":
        " Some dates are ambiguous: choose the order in “Dates” to import them as dates.",
    "La colonna «{0}» è assegnata a due colonne del CSV.": "Column “{0}” is assigned to two CSV columns.",
    "Colonne obbligatorie (NOT NULL) senza corrispondenza nel CSV: ": "Required columns (NOT NULL) with no match in the CSV: ",
    "La colonna {0} non ha un nome.": "Column {0} has no name.",
    "Nome di colonna ripetuto: «{0}».": "Repeated column name: “{0}”.",
    # ---- barra del filtro
    "Filtro:": "Filter:",
    "valore…  (Invio per filtrare)": "value…  (Enter to filter)",
    "Distingui maiuscole/minuscole": "Match case",
    "Filtra": "Filter",
    "Rimuovi filtro": "Clear filter",
    "Tutte le colonne": "All columns",
    # ---- azioni e menu
    "&Nuovo": "&New",
    "Crea un nuovo file Parquet": "Create a new Parquet file",
    "&Apri…": "&Open…",
    "Apri un file Parquet": "Open a Parquet file",
    "&Importa CSV…": "&Import CSV…",
    "Importa un CSV come nuovo file o in fondo a quello aperto": "Import a CSV as a new file or append it to the open one",
    "&Salva": "&Save",
    "Salva (con copia .bak dell'originale)": "Save (with a .bak copy of the original)",
    "Salva &con nome…": "Save &as…",
    "Salva in un altro file": "Save to another file",
    "&Esporta vista in CSV…": "&Export view to CSV…",
    "Esporta righe visibili in CSV": "Export visible rows to CSV",
    "&Informazioni sul file…": "File &information…",
    "Schema, compressione, metadati": "Schema, compression, metadata",
    "E&sci": "E&xit",
    "&Annulla": "&Undo",
    "&Ripeti": "&Redo",
    "&Copia": "&Copy",
    "Copia le celle (incollabili in Excel)": "Copy the cells (can be pasted into Excel)",
    "Copia con &intestazioni": "Copy with &headers",
    "I&ncolla": "&Paste",
    "Incolla da Excel o da altre celle": "Paste from Excel or other cells",
    "Imposta &NULL": "Set to &NULL",
    "Svuota le celle selezionate (NULL)": "Clear the selected cells (NULL)",
    "Modifica in &finestra…": "&Edit in window…",
    "&Trova e sostituisci…": "&Find and replace…",
    "Cerca in tutte le colonne": "Search all columns",
    "Trova precedente": "Find previous",
    "&Vai alla riga…": "&Go to row…",
    "Inserisci riga &sotto": "Insert row &below",
    "Inserisce righe vuote sotto la selezione": "Insert empty rows below the selection",
    "Inserisci riga s&opra": "Insert row &above",
    "&Duplica righe": "&Duplicate rows",
    "Duplica le righe selezionate": "Duplicate the selected rows",
    "&Elimina righe": "D&elete rows",
    "Elimina le righe selezionate": "Delete the selected rows",
    "Applica l'&ordinamento ai dati": "Apply &sort order to the data",
    "Salva le righe nell'ordine attualmente visualizzato": "Save the rows in the order currently shown",
    "&Aggiungi colonna…": "&Add column…",
    "Aggiunge una colonna": "Add a column",
    "&Rinomina colonna…": "&Rename column…",
    "Cambia &tipo colonna…": "Change column &type…",
    "&Elimina colonna": "&Delete column",
    "&Profilo colonna…": "Column &profile…",
    "Valori distinti, minimo, massimo, più frequenti": "Distinct values, minimum, maximum, most frequent",
    "Seleziona colonna": "Select column",
    "Seleziona riga": "Select row",
    "Adatta &larghezza colonne": "Fit column &widths",
    "&Filtro…": "&Filter…",
    "&Rimuovi filtro e ordinamento": "&Clear filter and sort",
    "Crea copia &.bak al salvataggio": "Create a &.bak copy when saving",
    "&Scorciatoie da tastiera": "&Keyboard shortcuts",
    "&Informazioni su ": "&About ",
    "Come il file originale": "Same as the original file",
    "nessuna": "none",
    "File &recenti": "&Recent files",
    "Compressione al salvataggio": "Compression when saving",
    "&File": "&File",
    "&Modifica": "&Edit",
    "&Righe": "&Rows",
    "&Colonne": "&Columns",
    "&Vista": "&View",
    "&Aiuto": "&Help",
    "Verifica &aggiornamenti…": "Check for &updates…",
    "Impossibile aprire la pagina degli aggiornamenti:\n{0}": "Could not open the updates page:\n{0}",
    "Principale": "Main",
    "Annulla: {0} (Ctrl+Z)": "Undo: {0} (Ctrl+Z)",
    "Annulla (Ctrl+Z)": "Undo (Ctrl+Z)",
    "Ripeti: {0} (Ctrl+Y)": "Redo: {0} (Ctrl+Y)",
    "Ripeti (Ctrl+Y)": "Redo (Ctrl+Y)",
    "&Ordine delle date": "&Date order",
    "Automatica (come il sistema)": "Automatic (same as the system)",
    "Il file è in sola lettura: cambiane i permessi o usa «Salva con nome».":
        "The file is read-only: change its permissions or use “Save as”.",
    "&Menu delle applicazioni…":
        "&Applications menu…",
    "Aggiunge Parquet Edit al menu delle applicazioni, oppure lo toglie":
        "Adds Parquet Edit to the applications menu, or removes it",
    "Aggiunta al menu delle applicazioni…":
        "Adding to the applications menu…",
    "Rimozione dal menu delle applicazioni…":
        "Removing from the applications menu…",
    "Parquet Edit è già nel menu delle applicazioni. Vuoi toglierlo?\n\nIl file AppImage e i tuoi dati "
        "restano dove sono.":
        "Parquet Edit is already in the applications menu. Do you want to remove it?\n\nThe AppImage file "
        "and your data stay where they are.",
    "Togli dal menu":
        "Remove from menu",
    "Parquet Edit è nel menu delle applicazioni e apre i file .parquet con un doppio clic.\n\nSe "
        "sposti o rinomini il file AppImage, aprilo una volta dalla nuova posizione: la voce si aggiorna "
        "da sola.":
        "Parquet Edit is in the applications menu and opens .parquet files with a double click.\n\nIf you "
        "move or rename the AppImage file, open it once from the new location: the entry updates itself.",
    "Voce rimossa dal menu delle applicazioni.": "Removed from the applications menu.",
    "La nuova lingua sarà attiva al prossimo avvio.": "The new language will be active the next time you start the app.",
    "Ordine delle date: {0}": "Date order: {0}",
    # ---- stato
    " (non salvato)": " (not saved)",
    "Senza titolo": "Untitled",
    "Righe: <b>{0}</b>": "Rows: <b>{0}</b>",
    " di {0} <span style='color:#b26a00'>(filtrate)</span>": " of {0} <span style='color:#b26a00'>(filtered)</span>",
    " · Colonne: {0}": " · Columns: {0}",
    " · Ordinate per «{0}» ({1})": " · Sorted by “{0}” ({1})",
    "decrescente": "descending",
    "crescente": "ascending",
    # ---- file
    "Impossibile leggere «{0}» come file Parquet.\n\n{1}": "Cannot read “{0}” as a Parquet file.\n\n{1}",
    "Il file occupa circa {0} in memoria; ne sono disponibili {1}.\nL'apertura potrebbe rallentare molto il PC. Continuare?":
        "The file needs about {0} of memory; {1} is available.\nOpening it could slow the PC down a lot. Continue?",
    "Apertura di {0}…": "Opening {0}…",
    "Aperto: {0} righe, {1} colonne, {2}": "Opened: {0} rows, {1} columns, {2}",
    "Importa CSV": "Import CSV",
    "CSV e testo delimitato (*.csv *.tsv *.txt *.tab);;Tutti i file (*)":
        "CSV and delimited text (*.csv *.tsv *.txt *.tab);;All files (*)",
    "Impossibile leggere «{0}» come CSV.\n\n{1}": "Cannot read “{0}” as CSV.\n\n{1}",
    "Importazione di {0}…": "Importing {0}…",
    "Importa {0} righe da {1}": "Import {0} rows from {1}",
    "Importate {0} righe e {1} colonne da {2}": "Imported {0} rows and {1} columns from {2}",
    ". Salva (Ctrl+S) per creare il file Parquet": ". Save (Ctrl+S) to create the Parquet file",
    "(nessuno)": "(none)",
    "dati.parquet": "data.parquet",
    "dati.csv": "data.csv",
    "Salva con nome": "Save as",
    "Salvataggio di {0}…": "Saving {0}…",
    "Salvato: {0} righe, {1}, compressione {2}": "Saved: {0} rows, {1}, {2} compression",
    "Salvare le modifiche a «{0}»?": "Save changes to “{0}”?",
    "CSV standard, virgola, UTF-8 (*.csv)": "Standard CSV, comma, UTF-8 (*.csv)",
    "CSV per Excel italiano, punto e virgola (*.csv)": "CSV for European Excel, semicolon and decimal comma (*.csv)",
    "Esporta vista in CSV": "Export view to CSV",
    "Esportazione CSV…": "Exporting CSV…",
    "Esportate {0} righe in {1}": "Exported {0} rows to {1}",
    # ---- selezione e appunti
    "Celle: {0}": "Cells: {0}",
    "Somma: {0}": "Sum: {0}",
    "Media: {0}": "Average: {0}",
    "Min: {0}": "Min: {0}",
    "Max: {0}": "Max: {0}",
    "Copiare {0} celle? L'operazione può richiedere tempo.": "Copy {0} cells? This may take a while.",
    "Copiate {0} celle": "Copied {0} cells",
    "«{0}»: {1}": "“{0}”: {1}",
    "Incolla": "Paste",
    "Ignorate {0} colonne in eccesso": "{0} extra columns ignored",
    "I dati incollati superano la fine della tabella.\nAggiungere {0} righe in fondo?":
        "The pasted data goes past the end of the table.\nAdd {0} rows at the bottom?",
    "Riga {0}, «{1}»: {2}": "Row {0}, “{1}”: {2}",
    "Incolla annullato, alcuni valori non sono validi:\n\n": "Paste cancelled, some values are not valid:\n\n",
    "Incollate {0} celle": "Pasted {0} cells",
    "Colonne obbligatorie (NOT NULL) non svuotate: {0}": "Required columns (NOT NULL) not cleared: {0}",
    # ---- righe e colonne
    "Inserisci righe": "Insert rows",
    "Duplica {0} righe": "Duplicate {0} rows",
    "Duplicate {0} righe": "Duplicated {0} rows",
    "Elimina {0} righe": "Delete {0} rows",
    "Eliminate {0} righe (Ctrl+Z per annullare)": "Deleted {0} rows (Ctrl+Z to undo)",
    "Nessun ordinamento attivo: clicca un'intestazione di colonna per ordinare.":
        "No active sort: click a column header to sort.",
    "Applica ordinamento": "Apply sort order",
    "Le righe verranno salvate nell'ordine visualizzato.": "The rows will be saved in the order shown.",
    "Vai alla riga": "Go to row",
    "Riga (1 – {0}):": "Row (1 – {0}):",
    "Aggiungi colonna «{0}»": "Add column “{0}”",
    "Rinomina colonna": "Rename column",
    "Nuovo nome per «{0}»:": "New name for “{0}”:",
    "Rinomina «{0}»": "Rename “{0}”",
    "Cambia tipo di «{0}»": "Change type of “{0}”",
    "Tipo attuale:": "Current type:",
    "Nuovo tipo:": "New type:",
    "I valori vengono convertiti senza perdita di dati; se qualche valore non è convertibile l'operazione viene "
    "annullata e ti mostro quali righe correggere.\nDal testo sono accettati anche formati come 31/12/2024 e 3,14.":
        "Values are converted without losing data; if a value cannot be converted the operation is cancelled and the "
        "rows to fix are listed.",
    "Cambia tipo «{0}» in {1}": "Change type of “{0}” to {1}",
    "«{0}» ora è {1}": "“{0}” is now {1}",
    "Un file Parquet deve avere almeno una colonna.": "A Parquet file must have at least one column.",
    "Elimina colonna «{0}»": "Delete column “{0}”",
    "Colonna «{0}» eliminata (Ctrl+Z per annullare)": "Column “{0}” deleted (Ctrl+Z to undo)",
    "Sposta «{0}»": "Move “{0}”",
    "<h4>Valori più frequenti</h4><table cellspacing='0' cellpadding='3'>":
        "<h4>Most frequent values</h4><table cellspacing='0' cellpadding='3'>",
    "Profilo di «{0}»": "Profile of “{0}”",
    "{0} righe corrispondono al filtro": "{0} rows match the filter",
    # ---- menu contestuali
    "Ordina crescente ↑": "Sort ascending ↑",
    "Ordina decrescente ↓": "Sort descending ↓",
    "Rimuovi ordinamento": "Clear sort",
    "Filtra su questa colonna…": "Filter this column…",
    "Inserisci colonna a sinistra…": "Insert column to the left…",
    "Inserisci colonna a destra…": "Insert column to the right…",
    "Sposta a sinistra": "Move left",
    "Sposta a destra": "Move right",
    "Filtra per questo valore": "Filter by this value",
    "Escludi questo valore": "Exclude this value",
    # ---- aiuto
    "Importa CSV (nuovo file o righe in fondo al file aperto)": "Import CSV (new file or append to the open file)",
    "Doppio clic, F2 o digitare": "Double-click, F2 or type",
    "Modifica la cella (Invio conferma e scende, Esc annulla)": "Edit the cell (Enter confirms and moves down, Esc cancels)",
    "Modifica in finestra (testi lunghi, JSON)": "Edit in a window (long text, JSON)",
    "Canc": "Del",
    "Imposta NULL nelle celle selezionate": "Set the selected cells to NULL",
    "Copia / copia con intestazioni / incolla (compatibile Excel)": "Copy / copy with headers / paste (Excel compatible)",
    "Annulla / Ripeti (illimitato fino a 150 passi, anche dopo il salvataggio)": "Undo / Redo (up to 150 steps, even after saving)",
    "Ctrl++ o Ins / Ctrl+Maiusc+Ins": "Ctrl++ or Ins / Ctrl+Shift+Ins",
    "Inserisci righe sotto / sopra": "Insert rows below / above",
    "Duplica righe": "Duplicate rows",
    "Ctrl+- o Ctrl+Canc": "Ctrl+- or Ctrl+Del",
    "Elimina righe": "Delete rows",
    "Clic sull'intestazione": "Click a column header",
    "Ordina (crescente → decrescente → nessuno)": "Sort (ascending → descending → none)",
    "Trascina l'intestazione": "Drag a column header",
    "Sposta la colonna": "Move the column",
    "Filtro / rimuovi filtro e ordinamento": "Filter / clear filter and sort",
    "Trova e sostituisci, successivo, precedente": "Find and replace, next, previous",
    "Profilo della colonna": "Column profile",
    "Informazioni sul file (schema, compressione, metadati)": "File information (schema, compression, metadata)",
    "Ctrl+Spazio / Maiusc+Spazio": "Ctrl+Space / Shift+Space",
    "Seleziona colonna / riga": "Select column / row",
    "<p style='color:gray'>Colori: <span style='background:#ffd36b'>&nbsp;giallo&nbsp;</span> cella modificata non "
    "salvata, <span style='background:#9fd8a6'>&nbsp;verde&nbsp;</span> riga nuova, <i>NULL</i> in grigio corsivo. "
    "● sull'intestazione: colonna modificata.</p>":
        "<p style='color:gray'>Colors: <span style='background:#ffd36b'>&nbsp;yellow&nbsp;</span> cell changed and not "
        "saved, <span style='background:#9fd8a6'>&nbsp;green&nbsp;</span> new row, <i>NULL</i> in gray italics. "
        "● in the header: column changed.</p>",
    "Scorciatoie da tastiera": "Keyboard shortcuts",
    "<h3>{0} {1}</h3><p>Editor di file Apache Parquet, con importazione CSV.</p><p>Autore: <b>{2}</b><br>"
    "Sito professionale: <a href='{3}'>Tangram.page</a></p><p>Apache Arrow {4} · Qt (PySide6), licenza LGPLv3</p>"
    "<p>Il file viene riscritto per intero a ogni salvataggio, in modo atomico: prima un file temporaneo verificato, "
    "poi la sostituzione.</p>":
        "<h3>{0} {1}</h3><p>Editor for Apache Parquet files, with CSV import.</p><p>Author: <b>{2}</b><br>"
        "Professional website: <a href='{3}'>Tangram.page</a></p><p>Apache Arrow {4} · Qt (PySide6), LGPLv3 license</p>"
        "<p>Every save rewrites the whole file atomically: first a verified temporary file, then the replacement.</p>",
    "Si è verificato un errore imprevisto:\n{0}\n\nI dati in memoria non sono stati persi: se possibile salva con nome "
    "in un nuovo file.":
        "An unexpected error occurred:\n{0}\n\nThe data in memory has not been lost: if possible, save it as a new file.",
    # ---- protezione dei file
    "Il file è cambiato durante la lettura: un altro programma lo sta scrivendo. Riprova.":
        "The file changed while it was being read: another program is writing it. Try again.",
    "Il file è stato modificato da un altro programma dopo l'apertura. Non è stato sovrascritto.":
        "The file was changed by another program after it was opened. It was not overwritten.",
    "Questa cartella è una tabella {0}: scrivere qui un file può danneggiarla. Scegli un'altra cartella.":
        "This folder is a {0} table: writing a file here can damage it. Choose another folder.",
    "Il file fa parte di una tabella {0} ed è aperto in sola lettura. Usa «Modifica una copia».":
        "The file is part of a {0} table and is open read-only. Use “Edit a copy”.",
    "<b>Sola lettura.</b> Questo file fa parte di una tabella {0}: modificarlo qui può danneggiarla. Per cambiare i "
    "dati usa il motore della tabella.":
        "<b>Read-only.</b> This file is part of a {0} table: editing it here can damage the table. To change the data, "
        "use the table's own engine.",
    "Modifica una copia": "Edit a copy",
    "-copia": "-copy",
    "Ora modifichi una copia: al salvataggio scegli una cartella fuori dalla tabella.":
        "You are now editing a copy: when saving, choose a folder outside the table.",
    "Attenzione: «{0}» è stato modificato da un altro programma.": "Warning: “{0}” was changed by another program.",
    "«{0}» è stato modificato da un altro programma. Ricaricarlo?": "“{0}” was changed by another program. Reload it?",
    "«{0}» è stato modificato da un altro programma dopo l'apertura.\n\nSe sovrascrivi, le sue modifiche vengono "
    "sostituite dalle tue.":
        "“{0}” was changed by another program after it was opened.\n\nIf you overwrite it, those changes are replaced "
        "by yours.",
    " Una copia resta in .external.bak.": " A copy is kept in .external.bak.",
    " · versione iniziale in .bak": " · starting version in .bak",
    "Salva con nome…": "Save as…",
    "Sovrascrivi": "Overwrite",
    # ---- recupero
    "&Recupero dopo un'interruzione": "&Recovery after an interruption",
    "L'app si è chiusa senza salvare le modifiche a «{0}».\nUltima copia: {1}, {2} righe.":
        "The app closed without saving the changes to “{0}”.\nLast copy: {1}, {2} rows.",
    "Recupera": "Recover",
    "Elimina la copia": "Delete the copy",
    "Recupero di {0}…": "Recovering {0}…",
    "Modifiche recuperate. Salva per conservarle.": "Changes recovered. Save to keep them.",
    # ---- colonna chiave
    "Colonna c&hiave": "&Key column",
    "Blocca NULL e duplicati nella colonna corrente": "Reject NULLs and duplicates in the current column",
    "Colonna chiave: niente NULL né duplicati": "Key column: no NULLs or duplicates",
    "Colonna chiave «{0}»: {1}.": "Key column “{0}”: {1}.",
    "{0} valori NULL (righe {1}{2})": "{0} NULL values (rows {1}{2})",
    "«{0}» ripetuto {1} volte (righe {2}{3})": "“{0}” repeated {1} times (rows {2}{3})",
    "... e altri {0} valori ripetuti": "... and {0} more repeated values",
    "Modifica annullata: «{0}» è la colonna chiave e non ammette NULL o duplicati.\n\n• ":
        "Change cancelled: “{0}” is the key column and does not allow NULLs or duplicates.\n\n• ",
    "«{0}» non può essere la chiave:\n\n• ": "“{0}” cannot be the key:\n\n• ",
    "«{0}» è la colonna chiave: NULL e duplicati verranno rifiutati":
        "“{0}” is the key column: NULLs and duplicates will be rejected",
    "«{0}» non è più la colonna chiave": "“{0}” is no longer the key column",
    "Una struttura o una lista non può essere una chiave.": "A struct or a list cannot be a key.",
    "La colonna chiave «{0}» ora contiene NULL o duplicati: controllo disattivato.":
        "Key column “{0}” now contains NULLs or duplicates: the check is off.",
    # ---- JSONL
    "Importa &JSONL…": "Import &JSONL…",
    "Importa JSONL": "Import JSONL",
    "Importa un file con un oggetto JSON per riga": "Import a file with one JSON object per line",
    "Esporta vista in J&SONL…": "Export view to J&SONL…",
    "Esporta vista in JSONL": "Export view to JSONL",
    "Esporta le righe visibili, un oggetto JSON per riga": "Export the visible rows, one JSON object per line",
    "Esportazione JSONL…": "Exporting JSONL…",
    "JSONL (*.jsonl *.ndjson *.json);;Tutti i file (*)": "JSONL (*.jsonl *.ndjson *.json);;All files (*)",
    "dati.jsonl": "data.jsonl",
    "Dove vuoi importare «{0}»?": "Where do you want to import “{0}”?",
    "Importa le altre righe": "Import the other lines",
    "Il file è in UTF-16: i file JSONL devono essere in UTF-8.": "The file is UTF-16: JSONL files must be UTF-8.",
    "Il file non contiene righe da importare.": "The file has no rows to import.",
    "non è un oggetto JSON {...}": "not a JSON object {...}",
    "  riga {0}: {1}": "  line {0}: {1}",
    "{0} righe non sono oggetti JSON validi:\n{1}": "{0} lines are not valid JSON objects:\n{1}",
    "{0} righe non valide saltate.": "{0} invalid lines skipped.",
    "Colonne con tipi misti o senza un tipo Parquet, importate come testo JSON: {0}.":
        "Columns with mixed types or no Parquet type, imported as JSON text: {0}.",
    "Campi senza una colonna corrispondente, ignorati: {0}.": "Fields with no matching column, ignored: {0}.",
    "Nessun campo del file corrisponde a una colonna aperta.": "No field in the file matches an open column.",
    "Colonne obbligatorie (NOT NULL) assenti nel file: {0}": "Required columns (NOT NULL) missing from the file: {0}",
    "riga {0}, «{1}»: valore mancante in colonna obbligatoria": "line {0}, “{1}”: missing value in a required column",
    "riga {0}, «{1}»: {2}": "line {0}, “{1}”: {2}",
    "Importazione annullata: alcuni valori non sono convertibili nel tipo della colonna.\n\n• ":
        "Import cancelled: some values cannot be converted to the column type.\n\n• ",
    " · {0} valori NaN o infiniti scritti come null": " · {0} NaN or infinite values written as null",
    # ---- pannello di lettura
    "Lettura": "Reading",
    "Pannello di &lettura": "&Reading pane",
    "Mostra per intero la cella o la riga corrente (F7)": "Show the current cell or row in full (F7)",
    "Pannello di lettura: cella o riga intera": "Reading pane: cell or whole row",
    "Cella": "Cell",
    "Riga intera": "Whole row",
    "Modifica…": "Edit…",
    "riga {0}": "row {0}",
    "… (altri {0} caratteri)": "… ({0} more characters)",
    "{0} caratteri": "{0} characters",
    "{0} caratteri · {1} parole · {2} righe": "{0} characters · {1} words · {2} lines",
    "conversazione · {0} messaggi · {1} caratteri": "conversation · {0} messages · {1} characters",
    "vettore · {0} valori": "vector · {0} values",
    "Valori": "Values",
    "Norma": "Norm",
    "NULL, NaN o infiniti": "NULL, NaN or infinite",
    "Primi valori": "First values",
    # ---- controllo del dataset
    "Controllo del &dataset…": "Check &dataset…",
    "Controllo del dataset": "Dataset check",
    "Controllo del dataset…": "Checking the dataset…",
    "Controllo del dataset: duplicati, vuoti, lunghezze": "Dataset check: duplicates, empty values, lengths",
    "Righe duplicate, valori vuoti, lunghezze": "Duplicate rows, empty values, lengths",
    "Due righe sono duplicate se coincidono in tutte le colonne spuntate. Togli la spunta, per esempio, a un "
    "identificativo.":
        "Two rows are duplicates if they match in every checked column. Uncheck an identifier, for example.",
    "Colonna": "Column",
    "Testi vuoti": "Empty texts",
    "Lunghezza (min / mediana / max)": "Length (min / median / max)",
    "95% entro": "95% within",
    "Ricalcola duplicati": "Recalculate duplicates",
    "Mostra righe duplicate": "Show duplicate rows",
    "Elimina duplicati (tieni la prima)": "Delete duplicates (keep the first)",
    "Elimina duplicati": "Delete duplicates",
    "Mostra NULL e vuoti della colonna": "Show NULL and empty in the column",
    "<b>{0}</b> righe. ": "<b>{0}</b> rows. ",
    "<b>1</b> è la ripetizione di un'altra.": "<b>1</b> repeats another one.",
    "<b>{0}</b> sono ripetizioni di altre, in 1 gruppo.": "<b>{0}</b> repeat other rows, in 1 group.",
    "<b>{0}</b> sono ripetizioni di altre, in {1} gruppi.": "<b>{0}</b> repeat other rows, in {1} groups.",
    "Nessuna riga duplicata.": "No duplicate rows.",
    "righe duplicate": "duplicate rows",
    "NULL o vuoti in «{0}»": "NULL or empty in “{0}”",
    "{0} righe mostrate: {1}. «Rimuovi filtro» per tornare a tutte.": "{0} rows shown: {1}. “Clear filter” to see all rows.",
    # ---- conversazioni ed embedding
    "Ordine dei ruoli": "Role order",
    "Messaggio vuoto": "Empty message",
    "Risposta mancante": "Missing reply",
    "Chiamata a strumento": "Tool call",
    "Formato": "Format",
    "Embedding anomalo": "Abnormal embedding",
    "Chiave o token": "Key or token",
    "Dato personale": "Personal data",
    "Presente anche in un altro file":
        "Also in another file",
    "Possibile email: {0}": "Possible email: {0}",
    "Possibile telefono: {0}": "Possible phone number: {0}",
    "Possibile codice fiscale: {0}": "Possible Italian tax code: {0}",
    "Possibile IBAN: {0}": "Possible IBAN: {0}",
    "Possibile carta di pagamento: {0}": "Possible payment card: {0}",
    "Possibile chiave privata": "Possible private key",
    "Possibile chiave {0}: {1}": "Possible {0} key: {1}",
    "Conversazione vuota o NULL": "Conversation is empty or NULL",
    "Il contenuto non è una conversazione JSON valida": "The content is not a valid JSON conversation",
    "Il messaggio non ha un ruolo": "The message has no role",
    "Ruolo sconosciuto: «{0}»": "Unknown role: “{0}”",
    "Il messaggio «{0}» è vuoto": "The “{0}” message is empty",
    "«{0}» dopo l'inizio della conversazione": "“{0}” after the start of the conversation",
    "Due messaggi «{0}» di seguito": "Two “{0}” messages in a row",
    "La conversazione inizia con «{0}» invece che con l'utente":
        "The conversation starts with “{0}” instead of the user",
    "L'ultimo messaggio è «{0}»: manca la risposta finale": "The last message is “{0}”: the final reply is missing",
    "Chiamata a «{0}» senza risposta": "Call to “{0}” without a reply",
    "Risposta di uno strumento senza una chiamata corrispondente": "Tool reply without a matching call",
    "Chiamata senza il nome della funzione": "Call without a function name",
    "La chiamata scritta tra <tool_call> e </tool_call> non è JSON valido": "The call written between <tool_call> and </tool_call> is not valid JSON",
    "Argomenti di «{0}» non validi: serve un oggetto JSON": "Invalid arguments for “{0}”: a JSON object is needed",
    "Identificativo di chiamata ripetuto: {0}": "Repeated call id: {0}",
    "«{0}» non contiene conversazioni.": "“{0}” contains no conversations.",
    "Conversazione identica alla riga {0} di «{1}»": "Same conversation as row {0} of “{1}”",
    "Stessa domanda della riga {0} di «{1}»": "Same question as row {0} of “{1}”",
    "Dimensione {0} invece di {1}": "Dimension {0} instead of {1}",
    "Valori NULL, NaN o infiniti: {0}": "NULL, NaN or infinite values: {0}",
    "Norma zero: tutti i valori sono 0": "Zero norm: every value is 0",
    "Riga": "Row",
    "Messaggio": "Message",
    "Problema": "Issue",
    "Dettaglio": "Detail",
    "Riga nascosta dal filtro: selezionandola il filtro viene tolto":
        "Row hidden by the filter: selecting it clears the filter",
    "C&ontrolli": "C&hecks",
    "Prima apri un file.": "Open a file first.",
    "Serve solo per i file in sola lettura.": "Only needed for read-only files.",
    "Prima premi «{0}» nella scheda Controlli.": "First press “{0}” in the Checks tab.",
    "Prima scegli un problema nell'elenco in basso.": "Select an issue in the list below first.",
    "Il file è in sola lettura: usa «Modifica una copia».": "The file is read-only: use “Edit a copy”.",
    "La conversazione è anche nell'altro file: si può eliminare la riga.":
        "The conversation is also in the other file: you can delete the row.",
    "Nessun problema nell'elenco.": "No issues in the list.",
    "Nel file non ci sono conversazioni da confrontare.": "The file has no conversations to compare.",
    "[rimosso]": "[removed]",
    "Perché è un problema:": "Why it is a problem:",
    "Come si corregge:": "How to fix it:",
    "Esempio:": "Example:",
    "Cambia in {0}": "Change to {0}",
    "Sposta all'inizio": "Move to the top",
    "Sostituisci con {0}": "Replace with {0}",
    "Guida ai problemi": "Issue guide",
    "&Guida ai problemi…": "Issue &guide…",
    "Correggi…": "Fix…",
    "Ignora": "Ignore",
    "Elimina la riga": "Delete the row",
    "Cerca doppioni in un altro file…":
        "Find duplicates in another file…",
    "Trova le conversazioni di questo file che ci sono anche in un altro: file di addestramento e file di test non devono averne in comune.\nPer i doppioni dentro questo file usa «{0}».":
        "Finds the conversations of this file that are also in another one: training and test files must not share any.\nFor duplicates inside this file use “{0}”.",
    "Nessun problema trovato dai controlli.": "The checks found no issues.",
    "Nessun controllo eseguito.": "No check has been run.",
    "Succede in {0} righe su {1}: forse il file è fatto così apposta. Compare una volta sola; «Ignora» vale per "
    "tutte.":
        "It happens in {0} rows out of {1}: the file may be made this way on purpose. It is listed once; “Ignore” "
        "applies to all.",
    "Confronto con «{0}».": "Compared with “{0}”.",
    "Aggiungi sotto": "Add below",
    "Elimina messaggio": "Delete message",
    "Sposta su": "Move up",
    "Sposta giù": "Move down",
    "Ruolo:": "Role:",
    "Altri campi del messaggio (JSON):": "Other message fields (JSON):",
    "Contenuto in più parti: si modifica qui sotto come JSON.": "Content in several parts: edit it below as JSON.",
    "Scegli il ruolo del messaggio.": "Choose the role of the message.",
    "serve un oggetto JSON, per esempio {0}": "a JSON object is needed, for example {0}",
    "Problema successivo": "Next issue",
    "Problema precedente": "Previous issue",
    "Problema successivo / precedente": "Next / previous issue",
    "Scegli il file in cui cercare i doppioni":
        "Choose the file to search for duplicates",
    "Parquet e JSONL (*.parquet *.parq *.pq *.jsonl *.ndjson *.json);;Tutti i file (*)":
        "Parquet and JSONL (*.parquet *.parq *.pq *.jsonl *.ndjson *.json);;All files (*)",
    "Lettura di {0}…": "Reading {0}…",
    "Filtro tolto per mostrare la riga {0}.": "Filter cleared to show row {0}.",
    "Correggi la conversazione · riga {0}": "Fix the conversation · row {0}",
    # ---- apertura
    "Apri file Parquet, CSV o JSONL": "Open a Parquet, CSV or JSONL file",
    "Apri (Parquet, CSV, JSONL) / Salva / Salva con nome": "Open (Parquet, CSV, JSONL) / Save / Save as",
    "Tutti i formati (*.parquet *.parq *.pq *.csv *.tsv *.txt *.jsonl *.ndjson *.json);;File Parquet (*.parquet *.parq "
    "*.pq);;CSV (*.csv *.tsv *.txt);;JSONL (*.jsonl *.ndjson *.json);;Tutti i file (*)":
        "All formats (*.parquet *.parq *.pq *.csv *.tsv *.txt *.jsonl *.ndjson *.json);;Parquet files (*.parquet *.parq "
        "*.pq);;CSV (*.csv *.tsv *.txt);;JSONL (*.jsonl *.ndjson *.json);;All files (*)",
    # ---- struttura del file
    "Row group:": "Row group:",
    "Schema": "Schema",
    # ---- JSONL come documento
    "Verifica fallita: il file originale non è stato toccato.":
        "Verification failed: the original file was not touched.",
    "Una riga JSONL deve essere un solo oggetto JSON {...}.":
        "A JSONL line must be a single JSON object {...}.",
    "Le righe JSONL non valide non possono entrare in un file Parquet: correggile o eliminale.":
        "Invalid JSONL lines cannot go into a Parquet file: fix them or delete them.",
    "La riga non è un oggetto JSON valido: {0}":
        "The line is not a valid JSON object: {0}",
    "Riga non valida":
        "Invalid line",
    "Riga non valida: doppio clic per correggerla":
        "Invalid line: double-click to fix it",
    "Righe non valide:":
        "Invalid lines:",
    "Righe non valide in questo file: {0}. Restano nel file come sono finché non le correggi o le elimini.":
        "Invalid lines in this file: {0}. They stay in the file as they are until you fix or delete them.",
    "(riga intera)":
        "(whole line)",
    "Togli la correzione proposta":
        "Remove the suggested fix",
    "la correzione è già qui sotto. Controllala e premi OK. Con Annulla non cambia niente.":
        "the fix is already below. Check it and press OK. With Cancel nothing changes.",
    "Correzione tolta: la conversazione è di nuovo com'era. Correggila qui sotto.":
        "Suggested fix removed: the conversation is back as it was. Correct it below.",
    "La riga {0} non è valida: prima correggila per intero (doppio clic).":
        "Line {0} is invalid: fix the whole line first (double-click).",
    " · {0} righe non valide lasciate come sono":
        " · {0} invalid lines left as they are",
    " · {0} righe non valide lasciate fuori":
        " · {0} invalid lines left out",
    "Questa riga non è testo UTF-8: si può solo eliminare.":
        "This line is not UTF-8 text: it can only be deleted.",
    "Correggi la riga {0}":
        "Fix line {0}",
    "File Parquet (*.parquet)":
        "Parquet files (*.parquet)",
    "Tutti i file (*)":
        "All files (*)",
    "Questo file non viene da un JSONL: per crearne uno usa «{0}» nella scheda File.":
        "This file does not come from a JSONL file: to create one, use “{0}” in the File tab.",
    "{0} righe non sono JSON valido e non possono entrare in un file Parquet.":
        "{0} lines are not valid JSON and cannot go into a Parquet file.",
    "Mostrale nell'elenco dei problemi":
        "Show them in the list of issues",
    "Salva senza quelle righe":
        "Save without those lines",
    "Salvato: {0} righe, {1}":
        "Saved: {0} rows, {1}",
    # ---- errori JSON
    "manca una virgola o una parentesi di chiusura": "a comma or a closing bracket is missing",
    "mancano i due punti dopo il nome di un campo": "the colon after a field name is missing",
    "serve il nome di un campo tra virgolette doppie": "a field name in double quotes is needed",
    "manca un valore": "a value is missing",
    "virgolette aperte e mai chiuse": "quotation marks opened and never closed",
    "c'è altro testo dopo la fine": "there is more text after the end",
    "virgola di troppo prima della parentesi di chiusura": "extra comma before the closing bracket",
    "a capo o tabulazione dentro un testo: si scrivono \\n e \\t": "line break or tab inside a text: write them as \\n and \\t",
    "barra rovesciata seguita da un carattere non ammesso": "backslash followed by a character that is not allowed",
    "codice \\u incompleto: servono quattro cifre esadecimali": "incomplete \\u code: four hexadecimal digits are needed",
    "{0} (riga {1}, colonna {2})": "{0} (line {1}, column {2})",
    "{0} (carattere {1})": "{0} (character {1})",
    "non è testo UTF-8": "it is not UTF-8 text",
    "troppi livelli di parentesi": "too many nested brackets",
    # ---- audit e report
    "Controlla &tutto": "Check every&thing",
    "Tutti i controlli insieme: chiavi, dati personali, righe duplicate, conversazioni, embedding": "All the checks at once: keys, personal data, duplicate rows, conversations, embeddings",
    "Crea re&port…": "Create re&port…",
    "Che cosa è stato trovato, corretto e cambiato, in un file da condividere: senza i dati trovati": "What was found, fixed and changed, in a file you can share: without the data that was found",
    "Controllo del file…": "Checking the file…",
    "Prima premi «{0}».": "First press “{0}”.",
    "Prima salva il file: il report descrive il file salvato.": "Save the file first: the report describes the saved file.",
    "Crea report": "Create report",
    "Pagina da leggere (*.html);;Dati per i programmi (*.json)": "Page to read (*.html);;Data for programs (*.json)",
    "Confronto con il file di partenza…": "Comparing with the original file…",
    "Report creato: {0}": "Report created: {0}",
    "Il file è cambiato dopo il salvataggio: salvalo di nuovo e rifai il report.": "The file changed after it was saved: save it again and redo the report.",
    "Controlla tutto: elenco dei problemi": "Check everything: list of issues",
    "Impossibile scrivere «{0}».\n\n{1}": "Cannot write “{0}”.\n\n{1}",
    "Riga duplicata": "Duplicate row",
    "Problemi del file": "Issues in the file",
    "Controllo": "Check",
    "Righe con problemi: {0} su {1}.": "Rows with issues: {0} of {1}.",
    "Trovati": "Found",
    "Corretti": "Fixed",
    "Eliminati": "Deleted",
    "Andati via con la loro riga o la loro colonna": "Gone with their row or their column",
    "Ignorati": "Ignored",
    "Visti e lasciati come sono": "Seen and left as they are",
    "Rimasti": "Left",
    "I dati sono cambiati: premi «Controlla tutto».": "The data has changed: press “Check everything”.",
    "Tutti i problemi": "All issues",
    "Celle vuote": "Empty cells",
    "La riga è uguale a un'altra: si può eliminare.": "The row is the same as another one: you can delete it.",
    "non eseguito": "not run",
    "Da sapere: non sono contate come problemi.": "For your information: not counted as issues.",
    "il file non ne contiene": "the file has none",
    "non richiesto": "not requested",
    "Nessun problema trovato": "No issues found",
    "Problemi trovati: {0}, rimasti: {1}": "Issues found: {0}, left: {1}",
    "Non certifica che il file sia privo di dati personali: cerca email, telefoni, codici fiscali, IBAN e carte di pagamento con regole automatiche. Nomi, indirizzi e dati sanitari non vengono cercati.": "It does not certify that the file is free of personal data: it looks for emails, phone numbers, Italian tax codes, IBANs and payment cards with automatic rules. Names, addresses and health data are not searched for.",
    "Chiavi e dati personali sono cercati nelle colonne di testo, non in quelle di numeri, date o dati binari.": "Keys and personal data are searched for in text columns, not in columns of numbers, dates or binary data.",
    "Non giudica se i contenuti sono giusti.": "It does not judge whether the content is right.",
    "Non è firmato: le impronte legano il report al file, ma non provano chi lo ha scritto.": "It is not signed: the fingerprints tie the report to the file, but do not prove who wrote it.",
    "Memoria insufficiente per confrontare i due file.": "Not enough memory to compare the two files.",
    "il file non contiene conversazioni": "the file has no conversations",
    "Confronto non disponibile: il documento non viene da un file aperto in questa sessione.": "Comparison not available: the document does not come from a file opened in this session.",
    "Confronto non disponibile: il file è stato salvato in un formato diverso da quello di partenza.": "Comparison not available: the file was saved in a different format from the original.",
    "Confronto non disponibile: manca la copia .bak del file com'era all'apertura.": "Comparison not available: the .bak copy of the file as it was when opened is missing.",
    "righe: {0} prima, {1} dopo": "rows: {0} before, {1} after",
    "Colonna aggiunta": "Column added",
    "Colonna eliminata": "Column deleted",
    "Colonna rinominata": "Column renamed",
    "Colonna convertita o riscritta: valori non confrontati": "Column converted or rewritten: values not compared",
    "Colonne in un altro ordine": "Columns in a different order",
    "Corretto": "Fixed",
    "Eliminato": "Deleted",
    "Uguale alla riga {0}": "Same as row {0}",
    "Report di controllo": "Check report",
    "«Eliminati»: il problema è andato via con la sua riga o la sua colonna. «Ignorati»: una persona ha visto la segnalazione e ha scelto di lasciare il dato com'è.": "“Deleted”: the issue went away with its row or its column. “Ignored”: a person saw the issue and chose to leave the data as it is.",
    "Che cosa è stato controllato": "What was checked",
    "Totale": "Total",
    "Che cosa è cambiato nel file": "What changed in the file",
    "Celle modificate": "Cells changed",
    "di cui senza un problema segnalato": "of which without a reported issue",
    "di cui non previste dal programma": "of which not expected by the program",
    "Righe eliminate": "Rows deleted",
    "Righe aggiunte": "Rows added",
    "Righe rimaste identiche": "Rows left identical",
    "non indicate": "not listed",
    "Esito": "Outcome",
    "Quanti": "How many",
    "Righe nel file di partenza": "Rows in the original file",
    "Queste impronte SHA-256 cambiano se nel file cambia anche un solo byte. Chi ha il file può ricalcolarle, in Windows con {0} e in Linux con {1}.": "These SHA-256 fingerprints change if even a single byte of the file changes. Anyone who has the file can recalculate them, on Windows with {0} and on Linux with {1}.",
    "Creato con {0} sulla macchina dove sta il file. Il programma non invia il file a nessuno.": "Created with {0} on the machine that holds the file. The program does not send the file to anyone.",
    "Righe duplicate: confrontate tutte le colonne tranne gli identificativi ({0}).": "Duplicate rows: all columns compared except the identifiers ({0}).",
    "Il file com'era all'apertura e quello salvato sono stati riletti dal disco e confrontati.": "The file as it was when opened and the saved one were read again from disk and compared.",
    "Altre celle confrontate, tutte uguali": "Other cells compared, all equal",
    "Ordine delle righe": "Row order",
    "Nomi e ordine delle colonne": "Column names and order",
    "Le righe che contenevano chiavi o dati personali non sono indicate: in una vecchia copia del file porterebbero dritto al dato.": "Rows that contained keys or personal data are not listed: in an old copy of the file they would lead straight to the data.",
    "Come verificare questo report": "How to verify this report",
    "Prima": "Before",
    "Dopo": "After",
    "Che cosa questo report non dice": "What this report does not say",
    "Non eseguiti:": "Not run:",
    "Celle vuote, non contate come problemi:": "Empty cells, not counted as issues:",
    "cambiato": "changed",
    "uguali": "same",
}

TABLES = {"en": EN, "es": ES, "ru": RU}
