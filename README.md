# Parquet Edit

[Italiano](#italiano) · [English](#english)

## Italiano

Editor desktop per file Apache Parquet: si apre e si usa come un foglio di calcolo, ma rispetta tipi, schema e metadati del file. Apre e salva anche file JSONL e importa CSV.

![Parquet Edit](assets/screenshot.png)

Sito: [parquetedit.tangram.page](https://parquetedit.tangram.page) · Autore: **Massimo Camplone** - [tangram.page](https://tangram.page) · Licenza: [Apache 2.0](LICENSE)

Python 3.10+, PySide6 (Qt 6), PyArrow 24+. Pacchetti per Windows e Linux; dai sorgenti dovrebbe funzionare anche su macOS, dove non è stato provato.

### Provare nel browser

Senza installare niente, con file fino a 100 MB: [apri un file dal computer](https://parquetedit.tangram.page/browser.html), oppure [scrivi il nome di un dataset pubblico di Hugging Face](https://huggingface.co/spaces/MaxAlone/parquet-edit). Trova i problemi, li spiega e permette di correggerli e scaricare una copia. I controlli girano nel browser.

### Installare su Windows

Si installa dal [Microsoft Store](https://apps.microsoft.com/detail/9N03N290FCQT). Windows 10 versione 2004 o successiva. Lo Store aggiorna l'app; *Aiuto → Verifica aggiornamenti…* apre la sua pagina degli aggiornamenti.

### Installare su Linux

Scarica `ParquetEdit-VERSIONE-x86_64.AppImage` dalle [release](https://github.com/maxalone/Parquet-Edit/releases/latest), rendilo eseguibile e avvialo:

```bash
chmod +x ParquetEdit-*.AppImage && ./ParquetEdit-*.AppImage
```

- Richiede un processore x86_64 e glibc 2.35 o successiva: Ubuntu 22.04, Linux Mint 21, Debian 12, Fedora 36 e versioni più recenti. Funziona con X11 e Wayland.
- *Aiuto → Menu delle applicazioni* (oppure `--install`) aggiunge la voce di menu e apre i `.parquet` con un doppio clic. La stessa voce, o `--uninstall`, la toglie.
- Se il sistema non può montare l'AppImage (FUSE assente), avvialo con `--appimage-extract-and-run`.
- Salvando attraverso un link simbolico viene aggiornato il file a cui punta. Permessi e gruppo del file si mantengono; un file in sola lettura non viene sostituito.
- L'AppImage non si aggiorna da solo: *Aiuto → Verifica aggiornamenti…* apre la pagina dell'ultima versione.
- Copie di recupero e log degli errori sono in `~/.local/share/ParquetEditor`.

Per creare il pacchetto serve Ubuntu 22.04 o Mint 21, con Python 3.12: `bash build-linux.sh` scrive l'AppImage in `dist/`. Le librerie di sistema necessarie sono elencate in `.github/workflows/build-linux.yml`, che fa la stessa build su GitHub Actions. Lo script si ferma se manca una libreria o se il pacchetto richiede una glibc troppo recente.

### Plugin per VS Code e code-server

![Il plugin in VS Code: elenco dei problemi, conversazione e spiegazione](docs/vscode/issues-it.png)

Gli stessi controlli si possono usare anche dentro VS Code, senza installare l'app. Serve quando i file sono su un server: con Remote-SSH, con code-server e quindi dal browser con [Open OnDemand](https://openondemand.org).

- Apre `.parquet` e `.jsonl`, elenca i problemi, li spiega e permette di correggerli. Non è una griglia: mostra solo le righe con problemi.
- I dati si elaborano sulla macchina dove stanno i file. Servono Python 3.9 o successivo, PyArrow e NumPy; il plugin cerca da solo gli ambienti che li contengono.
- **Usare:** clic su un file Parquet; su un JSONL, tasto destro e «Controlla dataset (Parquet Edit)», come nell'immagine qui sotto. Trova anche i doppioni nello stesso file ed è in italiano, inglese, spagnolo e russo.
- **Installare:** cerca «Parquet Edit: dataset checks» tra le estensioni. È su [Visual Studio Marketplace](https://marketplace.visualstudio.com/items?itemName=Tangrampage.chat-dataset-checks), per VS Code, e su [Open VSX](https://open-vsx.org/extension/Tangrampage/chat-dataset-checks), per code-server.
- **Per tutti gli utenti di un cluster:** un ruolo Ansible installa plugin e Python. Si scarica dalle [release](https://github.com/maxalone/Parquet-Edit/releases) che cominciano con «plugin-vscode». È stato provato in ambienti di test con Ubuntu e Rocky Linux 9.
- Provato su Linux, in code-server. Non ancora provato su Windows e macOS.

![Il menu del tasto destro su un file JSONL](docs/vscode/menu-it.png)

**Per chi sviluppa:** i sorgenti sono in `vscode/`. I controlli sono gli stessi dell'app e si modificano solo in `pqedit/`: `python vscode/build.py` li copia nel plugin, `python -m pytest vscode/tests` lo prova. Un tag `plugin-vscode-X.Y.Z` avvia la pubblicazione nei due cataloghi, che aspetta un'approvazione su GitHub.

### Estensione per JupyterLab

![Una correzione in corso in JupyterLab: elenco dei problemi, spiegazione e conversazione](docs/jupyterlab/fix-it.png)

Lo stesso pannello del plugin, dentro JupyterLab 4: doppio clic su un file Parquet; su un JSONL, tasto destro e «Parquet Edit: controlla e correggi». Il salvataggio automatico di JupyterLab non scrive questi file: si salva solo quando lo chiedi.

```bash
pip install parquet-edit-jupyterlab
```

Va installata nell'ambiente di JupyterLab, che poi si riavvia. È su [PyPI](https://pypi.org/project/parquet-edit-jupyterlab/). Provata su Linux, non ancora su Windows e macOS. Uso, dati e limiti sono in [jupyterlab/README.md](jupyterlab/README.md).

### Creare l'eseguibile Windows

Serve Python 3.10 o successivo (`winget install Python.Python.3.12`). Dalla cartella del progetto:

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

Lo script crea `.venv`, installa le dipendenze, esegue i test, produce `dist\ParquetEditor\ParquetEditor.exe`, verifica l'eseguibile con `--selftest` e crea `dist\ParquetEditor-<versione>-win64.zip`, che è portatile e non richiede installazione.

Opzioni:
- `-OneFile` crea un unico `.exe`, più comodo da distribuire ma più lento ad avviarsi;
- `-SkipTests` salta i test;
- `-Msix` crea anche `dist\ParquetEdit-<versione>.msix` per il Microsoft Store;
- `-Force` sostituisce i pacchetti della stessa versione già presenti in `dist`. Senza, lo script si ferma prima di iniziare.

#### Pacchetto per il Microsoft Store

1. `msix\identita.json` contiene i valori di Partner Center → *Product identity*: devono coincidere esattamente.
2. Lancia `powershell -ExecutionPolicy Bypass -File .\build.ps1 -Msix`. Se manca il Windows SDK, lo script scarica gli strumenti Microsoft da NuGet.
3. Prova locale (serve la Modalità sviluppatore di Windows): `Add-AppxPackage -Register "$env:LOCALAPPDATA\ParquetEditor-build\msix\stage\AppxManifest.xml"`.
4. Carica `dist\ParquetEdit-<versione>.msix` in Partner Center. Non va firmato: lo firma Microsoft.

I testi per la scheda e la privacy sono in `msix\SCHEDA-STORE.md` (italiano) e `msix\STORE-LISTING-EN.md` (inglese); la scheda in spagnolo e in russo è in `msix\STORE-LISTING-ES.md` e `msix\STORE-LISTING-RU.md`. A ogni invio la versione (`APP_VERSION` in `pqedit\ui.py`) deve aumentare.

In alternativa il workflow `.github/workflows/build-windows.yml` fa la stessa build su GitHub Actions (avvio manuale o tag `v*`), con il pacchetto per lo Store, e pubblica lo zip e il `.msix` come artifact.

Per aprire i `.parquet` con doppio clic: tasto destro su un file → *Apri con* → *Scegli un'altra app* → seleziona `ParquetEditor.exe` → *Usa sempre*.

Avvio dai sorgenti, senza build:

```powershell
py -3 -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt; .\.venv\Scripts\python run.py
```

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/python run.py
```

### Importare un CSV

Si può fare da *File → Importa CSV…* (Ctrl+Shift+O), da *Apri*, trascinando il file nella finestra oppure con `ParquetEditor.exe file.csv`. Si apre un'anteprima che mostra il formato rilevato automaticamente; ogni impostazione si può correggere:
- **codifica**: UTF-8, UTF-8 con BOM, Windows-1252 o UTF-16 (il «Testo Unicode» di Excel);
- **separatore**: virgola, punto e virgola, tabulazione o barra verticale;
- **separatore decimale**: punto o virgola, con le migliaia (`1.234,56`);
- **intestazione**: se la prima riga contiene i nomi delle colonne;
- **riga `sep=;`** che Excel mette in testa: riconosciuta e saltata.

Per ogni colonna l'anteprima mostra il nome, il tipo dedotto (modificabile) e alcuni esempi. Le colonne si possono escludere.

Il tipo viene dedotto con alcune regole pensate per i dati italiani:
- i valori con zeri iniziali (CAP, codici) restano testo;
- `NA` in una colonna di testo resta `NA` (es. la provincia di Napoli). `-`, `N/D` e `NULL` valgono NULL solo nelle colonne numeriche e di data;
- sono riconosciuti date `gg/mm/aaaa`, booleani `sì/no` e timestamp con fuso orario.

Destinazione:
- **Nuovo file**: crea un nuovo file da salvare come `.parquet`. Chiudendo senza salvare, l'editor lo chiede.
- **Aggiungi in fondo al file aperto**: le colonne del CSV vengono abbinate per nome (senza distinguere maiuscole e minuscole) e l'abbinamento si può cambiare. I valori vengono convertiti nel tipo della colonna di destinazione. Le righe aggiunte sono in verde e un Ctrl+Z le toglie tutte.

Durante l'importazione ogni valore viene verificato. Se uno non è convertibile, l'importazione si ferma e indica riga e valore. In alternativa si attiva «Valori non convertibili → NULL», e il riepilogo finale dice quanti sono stati annullati.

Le righe con meno campi vengono completate con celle vuote. I campi in più compaiono come colonne aggiuntive nell'anteprima; se vanno oltre il campione vengono ignorati, e il riepilogo lo segnala.

Prestazioni: 1 milione di righe con virgola decimale e date italiane si importano in un paio di secondi.

### Protezione dei dati

- **Modifiche esterne.** Se un altro programma riscrive il file mentre è aperto, l'editor avvisa e non lo sovrascrive senza conferma. Se si sceglie di sovrascrivere, la versione dell'altro programma resta in `nome.parquet.external.bak`.
- **Tabelle Delta, Iceberg e Hudi.** I loro file si aprono in sola lettura, perché modificarli può danneggiare la tabella. *Modifica una copia* permette di lavorarci fuori dalla tabella. L'editor rifiuta anche di salvare un file dentro la cartella di una tabella. Il riconoscimento si basa sulle cartelle (`_delta_log`, `.hoodie`, `metadata/*.metadata.json`) e sui metadati del file.
- **Copia `.bak`.** Contiene il file com'era all'apertura: i salvataggi successivi della stessa sessione non la toccano.
- **Recupero dopo un'interruzione.** Ogni 30 secondi, se ci sono modifiche nuove, ne viene scritta una copia in `%LOCALAPPDATA%\ParquetEditor\recovery`. Se l'app si chiude in modo anomalo, al riavvio propone di recuperarle. La copia viene eliminata quando si salva o si scartano le modifiche. Contiene i dati in chiaro: si disattiva dalla scheda File. La cronologia di Annulla non viene recuperata.
- **Colonna chiave.** *Colonne → Colonna chiave* fa rifiutare NULL e duplicati in quella colonna. Le righe nuove possono restare senza chiave fino al salvataggio. Parquet non prevede chiavi: la scelta è ricordata nelle preferenze, non nel file.

### Dataset per l'AI

![Pannello di lettura con una conversazione](assets/screenshot-dataset.png)

- **JSONL.** Apre file con un oggetto JSON per riga e *Salva* riscrive lo stesso file: cambiano solo i valori modificati, il resto resta uguale byte per byte. *Salva con nome* permette di passare a Parquet. Le righe che non sono JSON valido restano nel file, compaiono in rosso nella griglia e nell'elenco dei problemi, e si correggono con un doppio clic; un Parquet non può contenerle, quindi l'app chiede prima di toglierle. *Importa JSONL* aggiunge le righe al file aperto. Legge anche un `.json` con un array di oggetti. I testi restano testi, anche se sembrano date o numeri. Le colonne che mescolano tipi diversi diventano testo JSON, e il riepilogo le elenca. In esportazione decimali esatti, date e binari diventano testo; NaN e infinito diventano `null`. Se i dati vengono da un JSONL, le righe e i campi non modificati si riscrivono com'erano. La prima volta che l'esportazione sostituisce un file, ne resta una copia `.bak`. Dopo un recupero da interruzione vale lo stesso.
- **Pannello di lettura (F7).** Mostra per intero la cella o tutta la riga. Le conversazioni `role`/`content`, `role`/`text` e `from`/`value` sono divise per messaggio.
- **Embedding.** Le liste di almeno 16 numeri con la virgola compaiono come «vettore · 1.536 valori»; il pannello ne mostra norma, minimo, massimo e media. Il contenuto resta completo in copia, modifica ed esportazione. La ricerca su tutte le colonne li salta.
- **Controllo del dataset (Ctrl+Maiusc+D).** Conta NULL, testi vuoti, valori distinti e lunghezze, e trova le righe duplicate sulle colonne scelte. Le duplicate si possono mostrare o eliminare.
- **Controlla tutto (Ctrl+Maiusc+K).** Un solo comando fa tutti i controlli, su qualsiasi file. Il pannello dice quanti problemi ha trovato e quanti sono stati corretti, eliminati, ignorati o restano; un clic, o F8, porta al punto giusto.
  - Chiavi e dati personali: possibili chiavi API, email, telefoni, codici fiscali, IBAN e carte, nelle conversazioni e in tutte le altre colonne di testo.
  - Righe duplicate: se il file contiene conversazioni, gli identificativi non contano nel confronto. Le celle vuote si contano a parte e non sono problemi.
  - Conversazioni: ruoli fuori ordine o sconosciuti, messaggi vuoti, risposta finale mancante, chiamate a strumenti incomplete o non leggibili, anche quando sono scritte nel testo dentro `<tool_call>`.
  - Embedding: norma zero, valori NULL, NaN o infiniti, dimensione diversa da quella prevalente nella colonna.
  - *Cerca doppioni in un altro file* trova le conversazioni, o le sole domande, presenti anche in un altro file Parquet o JSONL: file di addestramento e file di test non devono averne in comune.
  - Per ogni problema il pannello spiega perché è un problema e come si corregge. *Aiuto → Guida ai problemi* li elenca tutti, con un esempio.
  - *Correggi* modifica un messaggio alla volta. Dove la soluzione è una sola la propone con un pulsante: ruolo scritto male, istruzioni fuori posto, chiave o dato personale. La modifica vale solo dopo OK. I problemi risolti spariscono dall'elenco e tornano con Annulla.
  - Chiavi e dati personali sono cercati per forma: possono esserci falsi allarmi, da nascondere con *Ignora*, e casi non trovati. Un problema di struttura comune a più di metà delle righe compare una volta sola, con il numero di righe. Il controllo avviene sul computer, senza rete.
- **Crea report.** Dopo il salvataggio scrive una pagina HTML, o un file JSON per i programmi, con i problemi trovati e risolti. Rilegge dal disco il file com'era all'apertura e quello salvato, li confronta e dice quante celle e righe sono cambiate.
  - Il report si può condividere: non contiene i valori trovati e non indica le righe con chiavi o dati personali. Contiene il nome del file, i nomi delle colonne e le impronte SHA-256 dei due file.
  - Non è firmato e non certifica che il file sia privo di dati personali. Copre le modifiche fatte da quando il file è aperto; senza la copia `.bak` il confronto non c'è, e il report lo dice.
- **Riga di comando.** Fa gli stessi controlli senza aprire finestre, per esempio in uno script. Dai sorgenti: `python run.py --check dati.jsonl --html report.html --json report.json`; bastano PyArrow e NumPy. Su Linux anche con l'AppImage: `./ParquetEdit-1.7.0-x86_64.AppImage --check dati.jsonl`. Il programma per Windows non ha un terminale: lì usa i sorgenti.
  - Legge soltanto: il file controllato non viene modificato. Sul terminale scrive i conteggi, mai i valori trovati.
  - Codice di uscita: 0 nessun problema, 1 problemi trovati, 2 controllo non riuscito.
  - `--lang it|en|es|ru` sceglie la lingua. Un report che esiste già si sostituisce solo con `--force`.

### Lingua, date e numeri

L'interfaccia è in italiano, inglese, spagnolo o russo, secondo la prima lingua del sistema; per tutte le altre lingue è in inglese. Si può scegliere da *Vista → Lingua / Language*; il cambio vale dal riavvio.

La lingua cambia anche il modo di leggere i valori digitati, incollati o convertiti:

| | Italiano, spagnolo, russo | Inglese |
|---|---|---|
| `03/04/2026` | 3 aprile | rifiutata perché ambigua |
| `31/12/2026`, `12/31/2026` | solo la prima | entrambe, perché non ambigue |
| `3,14` | 3.14 | rifiutato |
| `1,234` | 1.234 | 1234 |

L'ordine delle date si può fissare da *Vista → Ordine delle date*. L'importazione CSV ha un'impostazione propria, che riconosce l'ordine quando nel file c'è almeno un giorno oltre il 12. Le date con i punti (`31.12.2026`) sono sempre giorno.mese.anno.

In spagnolo, su un sistema in spagnolo, il separatore decimale è quello impostato in Windows: con il punto, come in Messico, `1,234` vale 1234 e `3,14` è rifiutato. Per Stati Uniti e Porto Rico le date ambigue sono rifiutate. In russo anche gli spazi separano le migliaia (`1 234,5`).

I testi inglesi sono in `pqedit/i18n.py`, quelli spagnoli e russi in `pqedit/lang_es.py` e `pqedit/lang_ru.py`: un test verifica che ogni testo abbia tutte le traduzioni.

### Cosa fa

**Visualizzazione**
- Griglia virtualizzata: milioni di righe scorrono senza rallentamenti.
- `NULL` è mostrato in grigio corsivo, distinto dalla stringa vuota.
- I numeri sono allineati a destra.
- Testi lunghi e JSON hanno un tooltip con il valore completo.

**Modifica**
- Doppio clic, F2 o si digita direttamente nella cella. Invio conferma e scende.
- Ogni valore è validato sul tipo della colonna. Se non è valido, l'editor resta aperto e mostra cosa non va e un esempio di formato corretto.
- Formati accettati oltre a quelli standard:
  - date `31/12/2024`;
  - decimali con la virgola (`3,14`);
  - booleani `sì/no/vero/falso/1/0`;
  - timestamp con fuso orario: senza offset si usa il fuso della colonna, oppure si indica l'offset (`+01:00`).
- I tipi annidati (struct, list, map) si modificano come JSON in una finestra dedicata (Ctrl+E), con un pulsante *Formatta JSON*. Nella stessa finestra si modificano i testi lunghi o su più righe.
- `Canc` imposta NULL. Sulle colonne `NOT NULL` è bloccato.

**Colori**
- Celle modificate e non ancora salvate: giallo.
- Righe nuove (inserite, duplicate o importate): verde.
- Colonne modificate: `●` nell'intestazione.
- Dopo il salvataggio gli evidenziatori spariscono. L'undo resta disponibile (150 passi) e, se si torna indietro oltre il punto di salvataggio, le celle tornano evidenziate.

**Righe e colonne**
- Righe: inserisci sopra o sotto, duplica, elimina.
- Colonne: aggiungi (tipo a scelta, valore iniziale), rinomina, sposta (anche trascinando l'intestazione), elimina.
- *Cambia tipo* converte la colonna. Se qualche valore non è convertibile senza perdita, l'operazione si ferma e indica le righe da correggere. Dal testo accetta anche date italiane e virgola decimale.

**Excel**
- Copia/incolla compatibile con Excel, valori multilinea compresi.
- Un singolo valore incollato su più celle le riempie tutte.
- Se l'incolla supera la fine della tabella, propone di aggiungere le righe mancanti. Se un valore incollato non è valido, l'incolla viene annullato per intero, con l'elenco degli errori.

**Schede e pulsanti**
- Il menu è una fila di schede: ognuna mostra i suoi pulsanti, con icona e nome. Ogni funzione ha il suo. Se un pulsante è spento, il suggerimento dice perché.
- La scheda *Controlli* riunisce *Controlla tutto*, *Crea report* e i comandi per correggere.
- Se apri un file con conversazioni o embedding, una fascia propone il controllo. Non parte da solo; l'avviso si toglie e si rimette da *Controlli → Avviso all'apertura*.

**Analisi**
- Clic sull'intestazione per ordinare (crescente, decrescente, nessuno). Il testo è ordinato senza distinzione maiuscole/minuscole.
- Filtri per colonna: contiene, =, ≠, >, ≥, <, ≤, è NULL. Dalla scheda *Vista* o con il clic destro: *Filtra per questo valore* / *Escludi questo valore*.
- Trova e sostituisci. La sostituzione agisce sulle sole righe visibili e solo sulle colonne di testo.
- Nella barra di stato: somma, media, minimo e massimo della selezione, come in Excel.
- *Profilo colonna* mostra valori distinti, minimo, massimo e valori più frequenti.

**File**
- *Informazioni sul file* mostra schema ad albero, compressione, row group, versione del formato e metadati chiave/valore.
- *Esporta vista in CSV* produce il formato standard oppure quello per l'Excel italiano (`;`, virgola decimale, BOM UTF-8).

### Salvataggio: cosa viene preservato

Parquet non si modifica sul posto: a ogni salvataggio il file viene riscritto per intero. Il salvataggio è atomico:
1. scrittura in un file temporaneo nella stessa cartella;
2. rilettura per verificare il numero di righe;
3. copia del file com'era all'apertura in `nome.parquet.bak` (disattivabile dalla scheda File);
4. sostituzione del file.

Se qualcosa fallisce, l'originale non viene toccato. Se il file è aperto in un altro programma (Power BI, Excel, …) l'editor lo segnala invece di corrompere qualcosa.

Si mantengono:
- schema, nullabilità (`NOT NULL`) e metadati dei campi;
- metadati chiave/valore del file;
- colonne dictionary (es. categorie pandas);
- codec di compressione, oppure se ne sceglie un altro in *File → Compressione al salvataggio*;
- dimensione dei row group e versione del formato;
- timestamp INT96 (file Spark, Databricks, Synapse).

I metadati `pandas` vengono rimossi solo se cambi la struttura delle colonne (rinomina, aggiunta, tipo), perché non sarebbero più coerenti. Le statistiche di colonna vengono ricalcolate.

Prima di salvare l'editor controlla che le colonne `NOT NULL` non contengano NULL, ad esempio nelle righe appena aggiunte, e indica le righe da completare.

### Limiti da conoscere

- Il file viene caricato interamente in memoria. Su un file compresso la RAM necessaria è spesso 3–10 volte la dimensione su disco. All'apertura l'editor stima la memoria necessaria e avvisa se supera quella disponibile. Per file più grandi della RAM questo non è lo strumento giusto: serve un motore SQL come DuckDB.
- L'ordinamento con clic sull'intestazione riguarda solo la vista. Per salvare le righe in quell'ordine usa *Righe → Applica l'ordine ai dati*.
- Una modifica che tocca più di 20.000 celle di una colonna (sostituisci tutto, NULL su una colonna intera, incolla massivo) viene registrata come sostituzione della colonna. Le singole celle non vengono evidenziate in giallo: compare il `●` sull'intestazione. L'undo funziona normalmente.
- L'importazione CSV legge un file alla volta. Il CSV viene letto tutto in memoria, come il Parquet.
- Un solo file alla volta. I dataset partizionati (cartelle con molti `.parquet`) non sono supportati.
- I tipi union e i tipi extension non standard si leggono ma non si modificano.

### Prestazioni misurate

File di 3 milioni di righe e 4 colonne, macchina virtuale a 2 core:

| Operazione | Tempo |
|---|---|
| Apertura | 0,2 s |
| Ordinamento | 0,6 s |
| Filtro | 0,2 s |
| Sostituzione di 600.000 celle | 0,5 s |
| Statistiche su una colonna intera | 0,1 s |
| Salvataggio | 0,5 s |

### Struttura del codice

- `pqedit/core.py`: modello dati, senza Qt. Tipi, parsing e formattazione, modifiche come oggetti `Change` con `apply()`/`revert()`, viste ordinate/filtrate, salvataggio.
- `pqedit/safety.py`, `pqedit/recovery.py`: modifiche esterne, tabelle, copie di recupero.
- `pqedit/jsonl.py`, `pqedit/quality.py`: JSONL e controllo del dataset.
- `pqedit/extras.py`: pannello di lettura e finestra di controllo.
- `pqedit/chatcheck.py`, `pqedit/chatui.py`: ricerca dei problemi (senza Qt), loro elenco e correzione.
- `pqedit/audit.py`: conteggi, confronto tra file di partenza e file salvato, report (senza Qt).
- `pqedit/cli.py`: riga di comando (senza Qt).
- `pqedit/desktop.py`, `linux/`: integrazione con il desktop Linux e creazione dell'AppImage.
- `pqedit/i18n.py`, `lang_es.py`, `lang_ru.py`: scelta della lingua e testi inglesi, spagnoli e russi.
- `pqedit/csvimport.py`: importazione CSV (rilevamento del formato, inferenza dei tipi, conversione verificata).
- `pqedit/ui.py`: interfaccia PySide6.
- `pqedit/selftest.py`: autodiagnosi dell'eseguibile (`ParquetEditor.exe --selftest`, esito in `%TEMP%\parquet-editor-selftest.log`).
- `tests/`: 450 test (core, CSV, JSONL, protezione dei dati, lingue, MSIX e interfaccia in modalità offscreen). Si eseguono con `$env:QT_QPA_PLATFORM='offscreen'; .\.venv\Scripts\python -m pytest -q tests`.

Gli errori imprevisti vengono mostrati con i dettagli e registrati in `%TEMP%\parquet-editor-errori.log`.

### Licenza

Copyright 2026 Massimo Camplone. Distribuito con licenza [Apache 2.0](LICENSE): puoi usarlo, modificarlo e ridistribuirlo conservando i crediti contenuti in [NOTICE](NOTICE). I componenti di terze parti sono elencati in [msix/LICENZE-TERZE-PARTI.txt](msix/LICENZE-TERZE-PARTI.txt).

---

## English

Desktop editor for Apache Parquet files. It opens and works like a spreadsheet, but respects the file's types, schema and metadata. It also opens and saves JSONL files and imports CSV.

![Parquet Edit](assets/screenshot-en.png)

Website: [parquetedit.tangram.page](https://parquetedit.tangram.page/en/) · Author: **Massimo Camplone** - [tangram.page](https://tangram.page) · License: [Apache 2.0](LICENSE)

Python 3.10+, PySide6 (Qt 6), PyArrow 24+. Packages for Windows and Linux; from source it should also work on macOS, where it is untested.

### Try it in the browser

Nothing to install, with files up to 100 MB: [open a file from your computer](https://parquetedit.tangram.page/en/browser.html), or [type the name of a public Hugging Face dataset](https://huggingface.co/spaces/MaxAlone/parquet-edit). It finds the issues, explains them and lets you fix them and download a copy. The checks run in the browser.

### Install on Windows

Install it from the [Microsoft Store](https://apps.microsoft.com/detail/9N03N290FCQT). Windows 10 version 2004 or later. The Store updates the app; *Help → Check for updates…* opens its updates page.

### Install on Linux

Download `ParquetEdit-VERSION-x86_64.AppImage` from the [releases](https://github.com/maxalone/Parquet-Edit/releases/latest), make it executable and start it:

```bash
chmod +x ParquetEdit-*.AppImage && ./ParquetEdit-*.AppImage
```

- Needs an x86_64 processor and glibc 2.35 or later: Ubuntu 22.04, Linux Mint 21, Debian 12, Fedora 36 and newer. Works on X11 and Wayland.
- *Help → Applications menu* (or `--install`) adds the menu entry and opens `.parquet` files with a double click. The same item, or `--uninstall`, removes it.
- If the system cannot mount the AppImage (no FUSE), start it with `--appimage-extract-and-run`.
- Saving through a symbolic link updates the file it points to. The file's permissions and group are kept, and a read-only file is not replaced.
- The AppImage does not update itself: *Help → Check for updates…* opens the page of the latest version.
- Recovery copies and the error log are in `~/.local/share/ParquetEditor`.

To build the package you need Ubuntu 22.04 or Mint 21, with Python 3.12: `bash build-linux.sh` writes the AppImage to `dist/`. The system libraries it needs are listed in `.github/workflows/build-linux.yml`, which does the same build on GitHub Actions. The script stops if a library is missing or if the package needs a glibc that is too recent.

### Extension for VS Code and code-server

![The extension in VS Code: list of issues, conversation and explanation](docs/vscode/issues-en.png)

The conversation and embedding checks also work inside VS Code, without installing the app. This helps when the files are on a server: with Remote-SSH, or with code-server and therefore from the browser with [Open OnDemand](https://openondemand.org).

- It opens `.parquet` and `.jsonl`, lists the issues, explains them and lets you fix them. It is not a grid: it only shows rows with issues.
- The data is processed on the machine that holds the files. It needs Python 3.9 or later, PyArrow and NumPy; the extension looks for environments that include them.
- **Use:** click a Parquet file; on a JSONL file, right-click and choose “Check dataset (Parquet Edit)”, as in the picture below. It also finds duplicates in the same file, and it speaks English, Italian, Spanish and Russian.
- **Install:** search for “Parquet Edit: dataset checks” among the extensions. It is on the [Visual Studio Marketplace](https://marketplace.visualstudio.com/items?itemName=Tangrampage.chat-dataset-checks), for VS Code, and on [Open VSX](https://open-vsx.org/extension/Tangrampage/chat-dataset-checks), for code-server.
- **For all users of a cluster:** an Ansible role installs the extension and Python. Download it from the [releases](https://github.com/maxalone/Parquet-Edit/releases) whose name starts with “plugin-vscode”. It was tested in test environments with Ubuntu and Rocky Linux 9.
- Tested on Linux, in code-server. Not yet tested on Windows and macOS.

![The right-click menu on a JSONL file](docs/vscode/menu-en.png)

**For developers:** the source is in `vscode/`. The checks are the same as in the app and are edited only in `pqedit/`: `python vscode/build.py` copies them into the extension, `python -m pytest vscode/tests` tests it. A `plugin-vscode-X.Y.Z` tag starts publishing to both catalogs, which waits for an approval on GitHub.

### Extension for JupyterLab

![A fix in progress in JupyterLab: list of issues, explanation and conversation](docs/jupyterlab/fix-en.png)

The same panel as the VS Code extension, inside JupyterLab 4: double-click a Parquet file; for a JSONL file, right-click and choose “Parquet Edit: check and fix”. JupyterLab's auto save does not write these files: they are saved only when you ask.

```bash
pip install parquet-edit-jupyterlab
```

Install it in the environment of JupyterLab, then restart JupyterLab. It is on [PyPI](https://pypi.org/project/parquet-edit-jupyterlab/). Tested on Linux, not yet on Windows and macOS. Use, data and limits are in [jupyterlab/README.md](jupyterlab/README.md).

### Build the Windows executable

You need Python 3.10 or later (`winget install Python.Python.3.12`). From the project folder:

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

The script creates `.venv`, installs the dependencies, runs the tests, produces `dist\ParquetEditor\ParquetEditor.exe`, checks the executable with `--selftest` and creates `dist\ParquetEditor-<version>-win64.zip`, which is portable and needs no installation.

Options:
- `-OneFile` creates a single `.exe`, easier to distribute but slower to start;
- `-SkipTests` skips the tests;
- `-Msix` also creates `dist\ParquetEdit-<version>.msix` for the Microsoft Store;
- `-Force` replaces packages of the same version already in `dist`. Without it, the script stops before starting.

#### Microsoft Store package

1. `msix\identita.json` holds the values from Partner Center → *Product identity*: they must match exactly.
2. Run `powershell -ExecutionPolicy Bypass -File .\build.ps1 -Msix`. If the Windows SDK is missing, the script downloads Microsoft's tools from NuGet.
3. Local test (needs Windows Developer Mode): `Add-AppxPackage -Register "$env:LOCALAPPDATA\ParquetEditor-build\msix\stage\AppxManifest.xml"`.
4. Upload `dist\ParquetEdit-<version>.msix` to Partner Center. Do not sign it: Microsoft does.

The listing and privacy texts are in `msix\SCHEDA-STORE.md` (Italian) and `msix\STORE-LISTING-EN.md` (English); the Spanish and Russian listings are in `msix\STORE-LISTING-ES.md` and `msix\STORE-LISTING-RU.md`. The version (`APP_VERSION` in `pqedit\ui.py`) must increase with every submission.

Alternatively, the `.github/workflows/build-windows.yml` workflow does the same build on GitHub Actions (started by hand or by a `v*` tag), including the Store package, and publishes the zip and the `.msix` as artifacts.

To open `.parquet` files with a double click: right-click a file → *Open with* → *Choose another app* → select `ParquetEditor.exe` → *Always*.

Run from source, without building:

```powershell
py -3 -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt; .\.venv\Scripts\python run.py
```

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/python run.py
```

### Import a CSV

Use *File → Import CSV…* (Ctrl+Shift+O), *Open*, drag the file into the window, or run `ParquetEditor.exe file.csv`. A preview shows the format that was detected; every setting can be corrected:
- **encoding**: UTF-8, UTF-8 with BOM, Windows-1252 or UTF-16 (Excel's "Unicode Text");
- **separator**: comma, semicolon, tab or vertical bar;
- **decimal separator**: point or comma, with thousands (`1.234,56`);
- **header**: whether the first row holds the column names;
- **`sep=;` line** that Excel puts at the top: recognized and skipped.

For each column the preview shows the name, the detected type (which you can change) and some examples. Columns can be excluded.

Types are detected with some rules designed for Italian data:
- values with leading zeros (postcodes, codes) stay text;
- `NA` in a text column stays `NA` (for example the province of Naples). `-`, `N/D` and `NULL` count as NULL only in numeric and date columns;
- `dd/mm/yyyy` dates, `sì/no` booleans and timestamps with a time zone are recognized.

Destination:
- **New file**: creates a new file to save as `.parquet`. If you close without saving, the editor asks.
- **Append to the open file**: CSV columns are matched by name (ignoring case) and you can change the matching. Values are converted to the type of the target column. Added rows are green, and one Ctrl+Z removes them all.

Every value is checked during the import. If one cannot be converted, the import stops and reports the row and value. Otherwise you can turn on the option that converts such values to NULL, and the final summary says how many there were.

Rows with fewer fields are completed with empty cells. Extra fields appear as additional columns in the preview; if they fall beyond the sample they are ignored, and the summary says so.

Performance: 1 million rows with decimal commas and Italian dates are imported in a couple of seconds.

### Data protection

- **External changes.** If another program rewrites the file while it is open, the editor warns you and does not overwrite it without confirmation. If you choose to overwrite it, the other program's version is kept in `name.parquet.external.bak`.
- **Delta, Iceberg and Hudi tables.** Their files open read-only, because editing them can damage the table. *Edit a copy* lets you work on them outside the table. The editor also refuses to save a file inside a table's folder. Detection is based on folders (`_delta_log`, `.hoodie`, `metadata/*.metadata.json`) and on the file's metadata.
- **`.bak` copy.** It holds the file as it was when opened: later saves in the same session do not touch it.
- **Recovery after a crash.** Every 30 seconds, if there are new changes, a copy is written to `%LOCALAPPDATA%\ParquetEditor\recovery`. If the app closes unexpectedly, it offers to recover them at the next start. The copy is deleted when you save or discard the changes. It holds the data unencrypted: you can turn it off in the File tab. The Undo history is not recovered.
- **Key column.** *Columns → Key column* makes the editor reject NULLs and duplicates in that column. New rows can stay without a key until you save. Parquet has no keys: the choice is remembered in the preferences, not in the file.

### AI datasets

![Reading pane with a conversation](assets/screenshot-dataset.png)

- **JSONL.** Opens files with one JSON object per line, and *Save* rewrites the same file: only the values you edited change, everything else stays the same byte for byte. *Save as* lets you switch to Parquet. Lines that are not valid JSON stay in the file, are shown in red in the grid and in the list of issues, and can be fixed with a double-click; a Parquet file cannot hold them, so the app asks before removing them. *Import JSONL* appends the rows to the open file. It also reads a `.json` file with an array of objects. Text stays text, even if it looks like a date or a number. Columns that mix different types become JSON text, and the summary lists them. On export, exact decimals, dates and binary values become text; NaN and infinity become `null`. If the data comes from a JSONL file, rows and fields you did not edit are written back as they were. The first time an export replaces a file, a `.bak` copy is kept. The same holds after crash recovery.
- **Reading pane (F7).** Shows the whole cell or the whole row. `role`/`content`, `role`/`text` and `from`/`value` conversations are split by message.
- **Embeddings.** Lists of at least 16 floating-point numbers appear as "vector · 1,536 values"; the pane shows their norm, minimum, maximum and mean. The content stays complete when you copy, edit or export. Searching all columns skips them.
- **Dataset check (Ctrl+Shift+D).** Counts NULLs, empty texts, distinct values and lengths, and finds duplicate rows on the columns you choose. Duplicates can be shown or deleted.
- **Check everything (Ctrl+Shift+K).** One command runs every check, on any file. The pane shows how many issues were found and how many were fixed, deleted, ignored or are left; a click, or F8, takes you to the right point.
  - Keys and personal data: possible API keys, emails, phone numbers, Italian tax codes, IBANs and cards, in conversations and in every other text column.
  - Duplicate rows: if the file contains conversations, identifiers do not count in the comparison. Empty cells are counted separately and are not issues.
  - Conversations: roles out of order or unknown, empty messages, missing final reply, incomplete or unreadable tool calls, including those written in the text inside `<tool_call>`.
  - Embeddings: zero norm, NULL, NaN or infinite values, a dimension different from the prevailing one in the column.
  - *Find duplicates in another file* finds conversations, or just questions, that are also in another Parquet or JSONL file: training and test files must not share any.
  - For each issue the pane explains why it is a problem and how to fix it. *Help → Issue guide* lists them all, with an example.
  - *Fix* edits one message at a time. Where there is only one solution it suggests it with a button: misspelled role, misplaced instructions, key or personal data. The change applies only after OK. Solved issues leave the list and come back with Undo.
  - Keys and personal data are found by their shape: there can be false alarms, which *Ignore* hides, and missed cases. A structural issue shared by more than half of the rows is listed once, with the number of rows. The check runs on your computer, without a network.
- **Create report.** After saving, it writes an HTML page, or a JSON file for programs, with the issues found and solved. It reads the file as it was when opened and the saved one back from disk, compares them and says how many cells and rows changed.
  - The report can be shared: it does not contain the values found and does not point to the rows with keys or personal data. It contains the file name, the column names and the SHA-256 hashes of the two files.
  - It is not signed and does not certify that the file is free of personal data. It covers the changes made since the file was opened; without the `.bak` copy there is no comparison, and the report says so.
- **Command line.** Runs the same checks without opening windows, for example in a script. From source: `python run.py --check data.jsonl --html report.html --json report.json`; PyArrow and NumPy are enough. On Linux also with the AppImage: `./ParquetEdit-1.7.0-x86_64.AppImage --check data.jsonl`. The Windows program has no terminal: use the source there.
  - It only reads: the file being checked is not changed. The terminal shows the counts, never the values found.
  - Exit code: 0 no issues, 1 issues found, 2 the check failed.
  - `--lang it|en|es|ru` chooses the language. An existing report is replaced only with `--force`.

### Language, dates and numbers

The interface is in Italian, English, Spanish or Russian, depending on the first system language; for any other language it is in English. You can choose it in *View → Lingua / Language*; the change applies at the next start.

The language also changes how typed, pasted or converted values are read:

| | Italian, Spanish, Russian | English |
|---|---|---|
| `03/04/2026` | 3 April | rejected as ambiguous |
| `31/12/2026`, `12/31/2026` | only the first | both, because they are not ambiguous |
| `3,14` | 3.14 | rejected |
| `1,234` | 1.234 | 1234 |

You can set the order of dates in *View → Date order*. CSV import has its own setting, which recognizes the order when the file contains at least one day after the 12th. Dates with dots (`31.12.2026`) are always day.month.year.

In Spanish, on a Spanish system, the decimal separator is the one set in Windows: with a point, as in Mexico, `1,234` is 1234 and `3,14` is rejected. For the United States and Puerto Rico ambiguous dates are rejected. In Russian, spaces also separate thousands (`1 234,5`).

The English texts are in `pqedit/i18n.py`, the Spanish and Russian ones in `pqedit/lang_es.py` and `pqedit/lang_ru.py`: a test checks that every text has all its translations.

### What it does

**Display**
- Virtualized grid: millions of rows scroll without slowing down.
- `NULL` is shown in grey italics, distinct from the empty string.
- Numbers are aligned to the right.
- Long texts and JSON have a tooltip with the full value.

**Editing**
- Double click, press F2 or type directly in the cell. Enter confirms and moves down.
- Every value is checked against the column type. If it is not valid, the editor stays open and shows what is wrong and an example of the right format.
- Accepted formats, besides the standard ones:
  - dates such as `31/12/2024`;
  - decimals with a comma (`3,14`), with the Italian interface;
  - `sì/no/vero/falso/1/0` booleans;
  - timestamps with a time zone: without an offset the column's zone is used, or you can give the offset (`+01:00`).
- Nested types (struct, list, map) are edited as JSON in a dedicated window (Ctrl+E), with a *Format JSON* button. The same window edits long or multi-line texts.
- `Del` sets NULL. It is blocked on `NOT NULL` columns.

**Colors**
- Cells changed and not yet saved: yellow.
- New rows (inserted, duplicated or imported): green.
- Changed columns: `●` in the header.
- The highlights disappear after saving. Undo is still available (150 steps) and, if you go back past the save point, cells are highlighted again.

**Rows and columns**
- Rows: insert above or below, duplicate, delete.
- Columns: add (with a type and an initial value of your choice), rename, move (also by dragging the header), delete.
- *Change type* converts the column. If some values cannot be converted without loss, the operation stops and reports the rows to fix. From text it also accepts Italian dates and decimal commas.

**Excel**
- Copy and paste compatible with Excel, including multi-line values.
- A single value pasted onto several cells fills them all.
- If the pasted data goes past the end of the table, the editor offers to add the missing rows. If a pasted value is not valid, the whole paste is cancelled, with a list of the errors.

**Tabs and buttons**
- The menu is a row of tabs: each one shows its buttons, with an icon and a name. Every function has its own. When a button is off, its tooltip says why.
- The *Checks* tab gathers *Check everything*, *Create report* and the commands to fix issues.
- When you open a file with conversations or embeddings, a bar offers the check. It never starts by itself; turn the notice off or on with *Checks → Notice on opening*.

**Analysis**
- Click the header to sort (ascending, descending, none). Text is sorted ignoring case.
- Column filters: contains, =, ≠, >, ≥, <, ≤, is NULL. From the *View* tab or with a right click: *Filter by this value* / *Exclude this value*.
- Find and replace. Replacing acts only on visible rows and only on text columns.
- Status bar: sum, average, minimum and maximum of the selection, as in Excel.
- *Column profile* shows distinct values, minimum, maximum and the most frequent values.

**File**
- *File information* shows the schema as a tree, compression, row groups, format version and key/value metadata.
- *Export view to CSV* produces the standard format or the one for Italian Excel (`;`, decimal comma, UTF-8 BOM).

### Saving: what is preserved

Parquet files are not edited in place: every save rewrites the whole file. Saving is atomic:
1. write to a temporary file in the same folder;
2. read it back to check the number of rows;
3. copy the file as it was when opened to `name.parquet.bak` (can be turned off in the File tab);
4. replace the file.

If something fails, the original is not touched. If the file is open in another program (Power BI, Excel, …) the editor tells you instead of damaging it.

These are kept:
- schema, nullability (`NOT NULL`) and field metadata;
- the file's key/value metadata;
- dictionary columns (such as pandas categories);
- the compression codec, unless you choose another one in *File → Compression when saving*;
- row group size and format version;
- INT96 timestamps (Spark, Databricks and Synapse files).

`pandas` metadata is removed only if you change the structure of the columns (rename, add, type), because it would no longer match. Column statistics are recalculated.

Before saving, the editor checks that `NOT NULL` columns contain no NULLs, for example in rows you have just added, and reports the rows to complete.

### Known limits

- The whole file is loaded into memory. For a compressed file, the RAM needed is often 3–10 times the size on disk. When opening a file the editor estimates the memory needed and warns you if it exceeds what is available. For files larger than your RAM this is not the right tool: use an SQL engine such as DuckDB.
- Sorting by clicking the header affects only the view. To save the rows in that order use *Rows → Apply order to data*.
- A change that touches more than 20,000 cells of a column (replace all, NULL on a whole column, large paste) is recorded as a replacement of the column. Single cells are not highlighted in yellow: the `●` appears in the header. Undo works as usual.
- CSV import reads one file at a time. The CSV is read entirely into memory, like Parquet files.
- One file at a time. Partitioned datasets (folders with many `.parquet` files) are not supported.
- Union types and non-standard extension types can be read but not edited.

### Measured performance

File with 3 million rows and 4 columns, on a 2-core virtual machine:

| Operation | Time |
|---|---|
| Open | 0.2 s |
| Sort | 0.6 s |
| Filter | 0.2 s |
| Replace 600,000 cells | 0.5 s |
| Statistics on a whole column | 0.1 s |
| Save | 0.5 s |

### Code structure

- `pqedit/core.py`: data model, without Qt. Types, parsing and formatting, changes as `Change` objects with `apply()`/`revert()`, sorted and filtered views, saving.
- `pqedit/safety.py`, `pqedit/recovery.py`: external changes, tables, recovery copies.
- `pqedit/jsonl.py`, `pqedit/quality.py`: JSONL and dataset check.
- `pqedit/extras.py`: reading pane and dataset check window.
- `pqedit/chatcheck.py`, `pqedit/chatui.py`: search for issues (without Qt), their list and editing.
- `pqedit/audit.py`: counts, comparison between the original and the saved file, report (without Qt).
- `pqedit/cli.py`: command line (without Qt).
- `pqedit/desktop.py`, `linux/`: Linux desktop integration and AppImage creation.
- `pqedit/i18n.py`, `lang_es.py`, `lang_ru.py`: language selection and English, Spanish and Russian texts.
- `pqedit/csvimport.py`: CSV import (format detection, type inference, checked conversion).
- `pqedit/ui.py`: PySide6 interface.
- `pqedit/selftest.py`: self-diagnosis of the executable (`ParquetEditor.exe --selftest`, result in `%TEMP%\parquet-editor-selftest.log`).
- `tests/`: 450 tests (core, CSV, JSONL, data protection, languages, MSIX and interface in offscreen mode). Run them with `$env:QT_QPA_PLATFORM='offscreen'; .\.venv\Scripts\python -m pytest -q tests`.

Unexpected errors are shown with their details and logged in `%TEMP%\parquet-editor-errori.log`.

### License

Copyright 2026 Massimo Camplone. Distributed under the [Apache 2.0](LICENSE) license: you can use, modify and redistribute it as long as you keep the credits in [NOTICE](NOTICE). Third-party components are listed in [msix/LICENZE-TERZE-PARTI.txt](msix/LICENZE-TERZE-PARTI.txt).
