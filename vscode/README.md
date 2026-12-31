# Parquet Edit: dataset checks

*Italiano più sotto.*

Finds and fixes problems in the conversations and embeddings of `.parquet` and `.jsonl` files, inside VS Code. The work happens where the files are: with code-server (including Open OnDemand) or Remote-SSH, on the server.

![A .jsonl file open in VS Code: the list of issues on the left, the conversation and the explanation on the right](https://raw.githubusercontent.com/maxalone/Parquet-Edit/main/docs/vscode/issues-en.png)

## What it checks

- **Conversations** in `role`/`content` (OpenAI), `role`/`text` and `from`/`value` (ShareGPT) format: unknown or misplaced roles, empty messages, missing final reply, incomplete or unreadable tool calls, invalid JSON.
- **Keys and personal data:** possible access keys, emails, phone numbers, Italian tax codes, IBANs, payment cards, in conversations and in every other text column.
- **Embeddings:** different sizes, missing values, all-zero vectors.
- **Duplicates** inside a file, and between two files such as training and test.

The same checks also run [in the browser](https://parquetedit.tangram.page/en/browser.html), on [public Hugging Face datasets](https://huggingface.co/spaces/MaxAlone/parquet-edit) and in [JupyterLab](https://pypi.org/project/parquet-edit-jupyterlab/).

Every issue comes with an explanation. Where there is only one solution, a button proposes it; nothing changes without your confirmation.

![A fix in progress: the wrong role has been replaced and OK confirms the change](https://raw.githubusercontent.com/maxalone/Parquet-Edit/main/docs/vscode/fix-en.png)

**False alarms:** the checks were tuned on more than 100,000 conversations from public datasets. Some remain, because a made-up name and a real one look the same: “Ignore” hides them. When more than half of the rows have the same structural issue, the file is probably made that way on purpose, so it is listed once, with the number of rows. Placeholder addresses (`you@example.com`), office mailboxes (`info@…`, `support@…`) and North American 555 numbers are not reported as personal data. No tool finds everything: an empty list does not prove that a file is free of personal data.

## How to use it

1. Click a `.parquet` file. For a `.jsonl` file: right-click, **Check dataset (Parquet Edit)**.
   ![The right-click menu on a .jsonl file, with Check dataset (Parquet Edit) selected](https://raw.githubusercontent.com/maxalone/Parquet-Edit/main/docs/vscode/menu-en.png)

2. If VS Code asks whether you trust the folder, the answer must be yes: the extension starts Python and writes files.

**Duplicates in the same file:** press “Find duplicates in this file” and check the columns to compare. If the rows have an identifier, uncheck it: otherwise no two rows are equal. You see which rows are repeated before deleting them; the first one of each group stays, and “Undo change” brings the others back.

**Report:** after saving, “Create report” writes an HTML page, or a JSON file for programs, where you choose. It says which issues were found, fixed, deleted, ignored or are left, and what changed between the file as it was when opened and the saved one, both read back from disk. You can share it: it does not contain the values found and does not point to the rows with keys or personal data. It contains the file name, the column names and the SHA-256 hashes of the two files. It is not signed. On a server, download the page to open it.

**Languages:** the panel is in English, Italian, Spanish and Russian. It follows VS Code, or the choice at the top right.

**Python:** the machine that holds the files needs Python 3.9 or later, PyArrow and NumPy. The extension looks for them by itself: the Python set up by the administrator, the one selected in the Python extension, `python3`, then the virtual and conda environments in your home folder (such as `~/venvs`, `~/.virtualenvs`, `~/miniconda3`). If it cannot find them, it says so and lets you choose another Python. In a Linux terminal: `python3 -m venv ~/venvs/parquet-edit && ~/venvs/parquet-edit/bin/pip install pyarrow numpy`; that environment is found automatically. If the server has no Internet access, use a cluster module or environment that includes them and give its path (`which python`).

**For all users:** the server administrator can install the extension and Python in one go, with the [Ansible role for Open OnDemand](https://github.com/maxalone/Parquet-Edit/releases).

## What happens to the data

- “OK” applies the fix in memory, and so do “Delete the row” and “Delete duplicates”. The file changes when it is saved.
- **In code-server auto save is usually on:** each “OK” or deletion then writes the file after about a second. The panel says so. To turn it off, set `files.autoSave` to `off`.
- On the first save after each opening, the file as it was stays next to it as `.bak`; an earlier `.bak` is replaced.
- If another program changed the file, saving stops and asks.
- In JSONL only the fixed field changes and only the rows you delete go away: everything else stays identical, byte for byte. A Parquet file is rewritten in full, with the same schema and metadata.
- Files of Delta, Iceberg and Hudi tables can only be viewed.
- If the session is cut off, when you reopen the file the extension offers to recover the changes confirmed with “OK”. A fix still being edited is lost.

## Privacy

The extension does not use the network, collects no data and has no telemetry. It reads the file you open and the one you choose for comparison. To find Python, it looks at the names of the environment folders in your home folder and starts the Python it finds there. It writes the file, the `.bak` and `.external.bak` copies and, while there are unsaved changes, a copy of the changed rows in the VS Code data folder on the server, readable only by your user and deleted on saving. “Create report” writes only the file you choose, and sends it to no one. If you install PyArrow with the suggested command, `pip` downloads it from PyPI. VS Code, code-server and the extension catalogs have their own policies. [Full privacy notice](https://parquetedit.tangram.page/en/privacy.html).

## Limits

- Tested on Linux, in code-server. Not yet tested on Windows and macOS.
- The whole file is read into memory: about 4.5 times the uncompressed size of a Parquet file, 6 times the size of a JSONL file. If that exceeds the job's memory, the extension warns before opening.
- There is no grid: the extension only shows rows with problems.
- Do not open the same folder in two windows with unsaved changes.

Apache Parquet is a trademark of the Apache Software Foundation. This project is not affiliated with the foundation.

---

# Parquet Edit: controllo dataset

Trova e corregge i problemi di conversazioni ed embedding nei file `.parquet` e `.jsonl`, dentro VS Code. Il lavoro sui dati avviene dove si trovano i file: con code-server (anche da Open OnDemand) o Remote-SSH, sul server.

![Un file .jsonl aperto in VS Code: a sinistra l'elenco dei problemi, a destra la conversazione e la spiegazione](https://raw.githubusercontent.com/maxalone/Parquet-Edit/main/docs/vscode/issues-it.png)

## Che cosa controlla

- **Conversazioni** nei formati `role`/`content` (OpenAI), `role`/`text` e `from`/`value` (ShareGPT): ruoli sconosciuti o fuori ordine, messaggi vuoti, risposta finale mancante, chiamate a strumenti incomplete o non leggibili, JSON non valido.
- **Chiavi e dati personali:** possibili chiavi di accesso, email, telefoni, codici fiscali, IBAN, carte, nelle conversazioni e in tutte le altre colonne di testo.
- **Embedding:** dimensioni diverse, valori mancanti, vettori a zero.
- **Doppioni** dentro un file, e tra due file come addestramento e test.

Gli stessi controlli girano anche [nel browser](https://parquetedit.tangram.page/browser.html), sui [dataset pubblici di Hugging Face](https://huggingface.co/spaces/MaxAlone/parquet-edit) e in [JupyterLab](https://pypi.org/project/parquet-edit-jupyterlab/).

Ogni problema ha una spiegazione. Dove la soluzione è una sola, un pulsante la propone; niente cambia senza la tua conferma.

![Una correzione in corso: il ruolo sbagliato è stato sostituito e OK conferma la modifica](https://raw.githubusercontent.com/maxalone/Parquet-Edit/main/docs/vscode/fix-it.png)

**Falsi allarmi:** i controlli sono stati regolati su più di 100.000 conversazioni di dataset pubblici. Qualcuno resta, perché un nome inventato e uno vero si somigliano: «Ignora» lo nasconde. Se più di metà delle righe ha lo stesso problema di struttura, probabilmente il file è fatto così apposta: compare una volta sola, con il numero di righe. Gli indirizzi segnaposto (`you@example.com`), le caselle di un ufficio (`info@…`, `support@…`) e i numeri nordamericani con 555 non sono segnalati come dati personali. Nessuno strumento trova tutto: un elenco vuoto non prova che il file sia privo di dati personali.

## Come si usa

1. Clic su un file `.parquet`. Per un `.jsonl`: clic destro, **Controlla dataset (Parquet Edit)**.
   ![Il menu del tasto destro su un file .jsonl, con Controlla dataset (Parquet Edit) selezionato](https://raw.githubusercontent.com/maxalone/Parquet-Edit/main/docs/vscode/menu-it.png)

2. Se VS Code chiede se ti fidi della cartella, serve il sì: il plugin avvia Python e scrive file.

**Doppioni nello stesso file:** premi «Cerca doppioni in questo file» e spunta le colonne da confrontare. Se le righe hanno un identificativo, togli la spunta: altrimenti nessuna riga risulta uguale a un'altra. Vedi quali righe si ripetono prima di eliminarle; la prima di ogni gruppo resta e «Annulla modifica» riporta le altre.

**Report:** dopo il salvataggio, «Crea report» scrive dove vuoi una pagina HTML, o un file JSON per i programmi. Dice quali problemi sono stati trovati, corretti, eliminati, ignorati o restano, e che cosa è cambiato tra il file com'era all'apertura e quello salvato, riletti entrambi dal disco. Si può condividere: non contiene i valori trovati e non indica le righe con chiavi o dati personali. Contiene il nome del file, i nomi delle colonne e le impronte SHA-256 dei due file. Non è firmato. Se il file è su un server, scarica la pagina per aprirla.

**Lingue:** il pannello è in italiano, inglese, spagnolo e russo. Segue VS Code, oppure la scelta in alto a destra.

**Python:** sulla macchina dove stanno i file servono Python 3.9 o successivo, PyArrow e NumPy. Il plugin li cerca da solo: il Python preparato dall'amministratore, quello scelto nell'estensione Python, `python3`, poi gli ambienti virtuali e conda nella tua cartella personale (per esempio `~/venvs`, `~/.virtualenvs`, `~/miniconda3`). Se non li trova, lo dice e fa scegliere un altro Python. In un terminale Linux: `python3 -m venv ~/venvs/parquet-edit && ~/venvs/parquet-edit/bin/pip install pyarrow numpy`; quell'ambiente viene trovato da solo. Se il server non ha Internet, usa un modulo o un ambiente del cluster che li contiene, e indica il suo percorso (`which python`).

**Per tutti gli utenti:** chi amministra il server può installare plugin e Python in una volta sola, con il [ruolo Ansible per Open OnDemand](https://github.com/maxalone/Parquet-Edit/releases).

## Che cosa succede ai dati

- «OK» applica la correzione in memoria; lo stesso vale per «Elimina la riga» ed «Elimina duplicati». Il file cambia al salvataggio.
- **In code-server il salvataggio automatico è di solito acceso:** in quel caso ogni «OK» o eliminazione scrive il file dopo circa un secondo. Il pannello lo dice. Per spegnerlo: impostazione `files.autoSave` su `off`.
- Al primo salvataggio dopo ogni apertura, il file com'era resta accanto in `.bak`; un `.bak` precedente viene sostituito.
- Se un altro programma ha cambiato il file, il salvataggio si ferma e chiede.
- Nei JSONL cambia solo il campo corretto e spariscono solo le righe che elimini: tutto il resto resta identico, byte per byte. Un Parquet viene riscritto per intero, con lo stesso schema e gli stessi metadati.
- I file delle tabelle Delta, Iceberg e Hudi si possono solo guardare.
- Se la sessione si interrompe, alla riapertura del file il plugin propone di recuperare le modifiche confermate con «OK». Una correzione ancora aperta va persa.

## Privacy

Il plugin non usa la rete, non raccoglie dati e non ha telemetria. Legge il file che apri, e quello scelto per il confronto. Per trovare Python guarda i nomi delle cartelle degli ambienti nella tua cartella personale e avvia il Python che ci trova. Scrive il file, le copie `.bak` ed `.external.bak` e, finché ci sono modifiche non salvate, una copia delle righe modificate nella cartella dati di VS Code sul server, leggibile solo dal tuo utente e cancellata al salvataggio. «Crea report» scrive solo il file che scegli e non lo invia a nessuno. Se installi PyArrow con il comando proposto, `pip` lo scarica da PyPI. VS Code, code-server e i cataloghi delle estensioni hanno le proprie regole. [Informativa completa](https://parquetedit.tangram.page/privacy.html).

## Limiti

- Provato su Linux, in code-server. Non ancora provato su Windows e macOS.
- Il file viene letto tutto in memoria: serve circa 4,5 volte la dimensione non compressa di un Parquet, 6 volte quella di un JSONL. Se supera la memoria del job, il plugin avvisa prima di aprire.
- Non c'è la griglia: il plugin mostra solo le righe con problemi.
- Non aprire la stessa cartella in due finestre con modifiche non salvate.

Apache Parquet è un marchio della Apache Software Foundation. Questo progetto non è affiliato alla fondazione.
