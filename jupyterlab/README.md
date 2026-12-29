# Parquet Edit in JupyterLab

*Italiano più sotto.*

Finds and fixes problems in the conversations and embeddings of `.parquet` and `.jsonl` files, inside JupyterLab 4. The work happens on the server where JupyterLab runs, for example in an [Open OnDemand](https://openondemand.org) session. The checks and the panel are the same as in the [extension for VS Code](https://github.com/maxalone/Parquet-Edit/tree/main/vscode), where they are described.

![A fix in progress in JupyterLab: on the left the list of issues, on the right the conversation and the explanation](https://raw.githubusercontent.com/maxalone/Parquet-Edit/main/docs/jupyterlab/fix-en.png)

## How to use it

- Double-click a `.parquet` file. For a `.jsonl` file: right-click, **Parquet Edit: check and fix**.
- Choose an issue, read the explanation, fix it and press OK. The file changes only when you save.
- “Create report” writes an HTML page or a JSON file in the folder of the file. It never contains the values found.

The panel is in English, Italian, Spanish and Russian.

## Install

It needs JupyterLab 4 and Python 3.9 or later. No Node.js. In the environment of JupyterLab:

```
pip install parquet-edit-jupyterlab
```

Then restart JupyterLab. `pip` also installs PyArrow and NumPy in that environment if they are missing: about 50 MB to download. To keep the engine in another environment, install with `--no-deps`; on the first file the extension asks for the path of a Python that has them.

## What happens to the data

- JupyterLab's auto save does not write these files. They are written when you press “Save on the server”, press Ctrl+S, use a save command, or choose to save when closing the tab.
- On the first save after each opening, the file as it was stays next to it as `.bak`; an earlier `.bak` is replaced.
- If another program changed the file, saving stops and asks. If you overwrite it, its version stays as `.external.bak`.
- If the page reloads or the connection drops, you find everything as it was for 10 minutes. After that, or if the server stopped, the extension offers to recover the changes confirmed with “OK”.
- JupyterLab does not make its own checkpoint copies of these files, which could be very large.
- Files of Delta, Iceberg and Hudi tables can only be viewed.

## Privacy

The extension does not connect to external services, collects no data and has no telemetry. The rows to check travel from the server to your screen over the JupyterLab connection. While there are unsaved changes, a copy of the changed rows stays in `parquet-edit` in your Jupyter data folder, readable only by your user and deleted when you save or discard them. The language you choose and the path of Python, if you set it, stay in the same folder. If you install with `pip`, the packages come from PyPI, which has its own policy. [Full privacy notice](https://parquetedit.tangram.page/en/privacy.html).

## Limits

- Tested on Linux with JupyterLab 4.0, 4.1, 4.3 and 4.7. Not yet tested on Windows or on macOS. It does not work in JupyterLab 3.
- The whole file is read into memory: about 4.5 times the uncompressed size of a Parquet file, 6 times the size of a JSONL file. If that exceeds the available memory, the extension warns before opening.
- Only files in the folder JupyterLab has open on the server, not remote drives such as S3.
- There is no grid: the extension only shows rows with problems.

**For developers:** `python jupyterlab/build.py` copies engine and panel from `vscode/`, then `python -m pip wheel --no-deps -w jupyterlab/dist ./jupyterlab` builds the package. Tests: `python -m pytest jupyterlab/tests/test_host.py` for the server part, `jupyterlab/tests/test_lab.py` in the browser.

---

# Parquet Edit in JupyterLab

Trova e corregge i problemi nelle conversazioni e negli embedding dei file `.parquet` e `.jsonl`, dentro JupyterLab 4. Il lavoro avviene sul server dove gira JupyterLab, per esempio in una sessione di [Open OnDemand](https://openondemand.org). Controlli e pannello sono gli stessi del [plugin per VS Code](https://github.com/maxalone/Parquet-Edit/tree/main/vscode), dove sono descritti.

![Una correzione in corso in JupyterLab: a sinistra l'elenco dei problemi, a destra la conversazione e la spiegazione](https://raw.githubusercontent.com/maxalone/Parquet-Edit/main/docs/jupyterlab/fix-it.png)

## Come si usa

- Doppio clic su un file `.parquet`. Per un file `.jsonl`: tasto destro, **Parquet Edit: controlla e correggi**.
- Scegli un problema, leggi la spiegazione, correggi e premi OK. Il file cambia solo quando salvi.
- «Crea report» scrive una pagina HTML o un file JSON nella cartella del file. Non contiene mai i valori trovati.

Il pannello è in italiano, inglese, spagnolo e russo.

## Installazione

Servono JupyterLab 4 e Python 3.9 o successivo. Node.js non serve. Nell'ambiente di JupyterLab:

```
pip install parquet-edit-jupyterlab
```

Poi riavvia JupyterLab. `pip` installa nello stesso ambiente anche PyArrow e NumPy, se mancano: circa 50 MB da scaricare. Per tenere il motore in un altro ambiente, installa con `--no-deps`: al primo file l'estensione chiede il percorso di un Python che li contiene.

## Che cosa succede ai dati

- Il salvataggio automatico di JupyterLab non scrive questi file. Si scrivono quando premi «Salva sul server» o Ctrl+S, usi un comando di salvataggio o scegli di salvare chiudendo la scheda.
- Al primo salvataggio dopo ogni apertura il file com'era resta accanto come `.bak`; un `.bak` precedente viene sostituito.
- Se un altro programma ha cambiato il file, il salvataggio si ferma e chiede. Se sovrascrivi, l'altra versione resta come `.external.bak`.
- Se la pagina si ricarica o la connessione cade, per 10 minuti ritrovi tutto com'era. Dopo, o se il server si è fermato, l'estensione propone di recuperare le modifiche confermate con «OK».
- JupyterLab non crea le proprie copie di controllo di questi file, che potrebbero essere molto grandi.
- I file delle tabelle Delta, Iceberg e Hudi si possono solo guardare.

## Privacy

L'estensione non si collega a servizi esterni, non raccoglie dati e non ha telemetria. Le righe da controllare passano dal server al tuo schermo attraverso la connessione di JupyterLab. Mentre ci sono modifiche non salvate, una copia delle righe modificate resta in `parquet-edit` nella tua cartella dati di Jupyter, leggibile solo dal tuo utente; si elimina quando le salvi o le scarti. Nella stessa cartella restano la lingua scelta e il percorso di Python, se lo indichi. Se installi con `pip`, i pacchetti arrivano da PyPI, che ha la propria informativa. [Informativa completa](https://parquetedit.tangram.page/privacy.html).

## Limiti

- Provata su Linux con JupyterLab 4.0, 4.1, 4.3 e 4.7. Non ancora provata su Windows e su macOS. Non funziona in JupyterLab 3.
- Il file intero viene letto in memoria: circa 4,5 volte la dimensione non compressa di un Parquet, 6 volte quella di un JSONL. Se supera la memoria disponibile, l'estensione avvisa prima di aprire.
- Solo file nella cartella che JupyterLab tiene aperta sul server, non dischi remoti come S3.
- Non c'è una griglia: si vedono solo le righe con problemi.

**Per chi sviluppa:** `python jupyterlab/build.py` copia motore e pannello da `vscode/`, poi `python -m pip wheel --no-deps -w jupyterlab/dist ./jupyterlab` crea il pacchetto. Prove: `python -m pytest jupyterlab/tests/test_host.py` per la parte server, `jupyterlab/tests/test_lab.py` nel browser.
