# Parquet Edit

[English](README.en.md)

Editor desktop per file Apache Parquet: si apre e si usa come un foglio di calcolo, ma rispetta tipi, schema e metadati del file. Importa anche file CSV e JSONL.

![Parquet Edit](assets/screenshot.png)

Sito: [parquetedit.tangram.page](https://parquetedit.tangram.page) · Autore: **Massimo Camplone** - [tangram.page](https://tangram.page) · Licenza: [Apache 2.0](LICENSE)

Python 3.10+, PySide6 (Qt 6), PyArrow 24+. Pacchetti per Windows e Linux; dai sorgenti dovrebbe funzionare anche su macOS, dove non è stato provato.

## Linux

Scarica `ParquetEdit-VERSIONE-x86_64.AppImage` dalle [release](https://github.com/maxalone/Parquet-Edit/releases/latest), rendilo eseguibile e avvialo:

```bash
chmod +x ParquetEdit-*.AppImage && ./ParquetEdit-*.AppImage
```

- Richiede un processore x86_64 e glibc 2.34 o successiva: Ubuntu 22.04, Linux Mint 21, Debian 12, Fedora 36 e versioni più recenti. Funziona con X11 e Wayland.
- *Aiuto → Mostra nel menu delle applicazioni* (oppure `--install`) aggiunge la voce di menu e apre i `.parquet` con un doppio clic. La stessa voce, o `--uninstall`, la toglie.
- Se il sistema non può montare l'AppImage (FUSE assente), avvialo con `--appimage-extract-and-run`.
- Salvando attraverso un link simbolico viene aggiornato il file a cui punta. Permessi e gruppo del file si mantengono; un file in sola lettura non viene sostituito.
- Copie di recupero e log degli errori sono in `~/.local/share/ParquetEditor`.

Per creare il pacchetto serve Ubuntu 22.04 o Mint 21, con Python 3.12: `bash build-linux.sh` scrive l'AppImage in `dist/`. Le librerie di sistema necessarie sono elencate in `.github/workflows/build-linux.yml`, che fa la stessa build su GitHub Actions. Lo script si ferma se manca una libreria o se il pacchetto richiede una glibc troppo recente.

## Creare l'eseguibile Windows

Serve Python 3.10 o successivo (`winget install Python.Python.3.12`). Dalla cartella del progetto:

```powershell
powershell -ExecutionPolicy Bypass -File .\build.ps1
```

Lo script crea `.venv`, installa le dipendenze, esegue i test, produce `dist\ParquetEditor\ParquetEditor.exe`, verifica l'eseguibile con `--selftest` e crea `dist\ParquetEditor-<versione>-win64.zip`, che è portatile e non richiede installazione.

Opzioni:
- `-OneFile` crea un unico `.exe`, più comodo da distribuire ma più lento ad avviarsi;
- `-SkipTests` salta i test.

- `-Msix` crea anche `dist\ParquetEdit-<versione>.msix` per il Microsoft Store.
- `-Force` sostituisce i pacchetti della stessa versione già presenti in `dist`. Senza, lo script si ferma prima di iniziare.

### Pacchetto per il Microsoft Store

1. `msix\identita.json` contiene i valori di Partner Center → *Product identity*: devono coincidere esattamente.
2. Lancia `powershell -ExecutionPolicy Bypass -File .\build.ps1 -Msix`. Se manca il Windows SDK, lo script scarica gli strumenti Microsoft da NuGet.
3. Prova locale (serve la Modalità sviluppatore di Windows): `Add-AppxPackage -Register "$env:LOCALAPPDATA\ParquetEditor-build\msix\stage\AppxManifest.xml"`.
4. Carica `dist\ParquetEdit-<versione>.msix` in Partner Center. Non va firmato: lo firma Microsoft.

I testi per la scheda e la privacy sono in `msix\SCHEDA-STORE.md` (italiano) e `msix\STORE-LISTING-EN.md` (inglese). A ogni invio la versione (`APP_VERSION` in `pqedit\ui.py`) deve aumentare.

In alternativa il workflow `.github/workflows/build-windows.yml` fa la stessa build su GitHub Actions (avvio manuale o tag `v*`) e pubblica lo zip come artifact.

Per aprire i `.parquet` con doppio clic: tasto destro su un file → *Apri con* → *Scegli un'altra app* → seleziona `ParquetEditor.exe` → *Usa sempre*.

Avvio dai sorgenti, senza build:

```powershell
py -3 -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt; .\.venv\Scripts\python run.py
```

## Importare un CSV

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

## Protezione dei dati

- **Modifiche esterne.** Se un altro programma riscrive il file mentre è aperto, l'editor avvisa e non lo sovrascrive senza conferma. Se si sceglie di sovrascrivere, la versione dell'altro programma resta in `nome.parquet.external.bak`.
- **Tabelle Delta, Iceberg e Hudi.** I loro file si aprono in sola lettura, perché modificarli può danneggiare la tabella. *Modifica una copia* permette di lavorarci fuori dalla tabella. L'editor rifiuta anche di salvare un file dentro la cartella di una tabella. Il riconoscimento si basa sulle cartelle (`_delta_log`, `.hoodie`, `metadata/*.metadata.json`) e sui metadati del file.
- **Copia `.bak`.** Contiene il file com'era all'apertura: i salvataggi successivi della stessa sessione non la toccano.
- **Recupero dopo un'interruzione.** Ogni 30 secondi, se ci sono modifiche nuove, ne viene scritta una copia in `%LOCALAPPDATA%\ParquetEditor\recovery`. Se l'app si chiude in modo anomalo, al riavvio propone di recuperarle. La copia viene eliminata quando si salva o si scartano le modifiche. Contiene i dati in chiaro: si disattiva dal menu File. La cronologia di Annulla non viene recuperata.
- **Colonna chiave.** *Colonne → Colonna chiave* fa rifiutare NULL e duplicati in quella colonna. Le righe nuove possono restare senza chiave fino al salvataggio. Parquet non prevede chiavi: la scelta è ricordata nelle preferenze, non nel file.

## Dataset per l'AI

![Pannello di lettura con una conversazione](assets/screenshot-dataset.png)

- **JSONL.** Importa ed esporta file con un oggetto JSON per riga; legge anche un `.json` con un array di oggetti. I testi restano testi, anche se sembrano date o numeri. Le colonne che mescolano tipi diversi diventano testo JSON, e il riepilogo le elenca. In esportazione decimali esatti, date e binari diventano testo; NaN e infinito diventano `null`.
- **Pannello di lettura (F7).** Mostra per intero la cella o tutta la riga. Le conversazioni `role`/`content` e `from`/`value` sono divise per messaggio.
- **Embedding.** Le liste di almeno 16 numeri con la virgola compaiono come «vettore · 1.536 valori»; il pannello ne mostra norma, minimo, massimo e media. Il contenuto resta completo in copia, modifica ed esportazione. La ricerca su tutte le colonne li salta.
- **Controllo del dataset (Ctrl+Maiusc+D).** Conta NULL, testi vuoti, valori distinti e lunghezze, e trova le righe duplicate sulle colonne scelte. Le duplicate si possono mostrare o eliminare.

## Lingua, date e numeri

L'interfaccia è in italiano se la prima lingua del sistema è l'italiano, in inglese in tutti gli altri casi. Si può scegliere da *Vista → Lingua / Language*; il cambio vale dal riavvio.

La lingua cambia anche il modo di leggere i valori digitati, incollati o convertiti:

| | Italiano | Inglese |
|---|---|---|
| `03/04/2026` | 3 aprile | rifiutata perché ambigua |
| `31/12/2026`, `12/31/2026` | solo la prima | entrambe, perché non ambigue |
| `3,14` | 3.14 | rifiutato |
| `1,234` | 1.234 | 1234 |

L'ordine delle date si può fissare da *Vista → Ordine delle date*. L'importazione CSV ha un'impostazione propria, che riconosce l'ordine quando nel file c'è almeno un giorno oltre il 12. Le date con i punti (`31.12.2026`) sono sempre giorno.mese.anno.

I testi inglesi sono in `pqedit/i18n.py`: un test verifica che ogni testo abbia la traduzione.

## Cosa fa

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

**Analisi**
- Clic sull'intestazione per ordinare (crescente, decrescente, nessuno). Il testo è ordinato senza distinzione maiuscole/minuscole.
- Filtri per colonna: contiene, =, ≠, >, ≥, <, ≤, è NULL. Dal menu della cella: *Filtra per questo valore* / *Escludi questo valore*.
- Trova e sostituisci. La sostituzione agisce sulle sole righe visibili e solo sulle colonne di testo.
- Nella barra di stato: somma, media, minimo e massimo della selezione, come in Excel.
- *Profilo colonna* mostra valori distinti, minimo, massimo e valori più frequenti.

**File**
- *Informazioni sul file* mostra schema ad albero, compressione, row group, versione del formato e metadati chiave/valore.
- *Esporta vista in CSV* produce il formato standard oppure quello per l'Excel italiano (`;`, virgola decimale, BOM UTF-8).

## Salvataggio: cosa viene preservato

Parquet non si modifica sul posto: a ogni salvataggio il file viene riscritto per intero. Il salvataggio è atomico:
1. scrittura in un file temporaneo nella stessa cartella;
2. rilettura per verificare il numero di righe;
3. copia del file com'era all'apertura in `nome.parquet.bak` (disattivabile dal menu File);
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

## Limiti da conoscere

- Il file viene caricato interamente in memoria. Su un file compresso la RAM necessaria è spesso 3–10 volte la dimensione su disco. All'apertura l'editor stima la memoria necessaria e avvisa se supera quella disponibile. Per file più grandi della RAM questo non è lo strumento giusto: serve un motore SQL come DuckDB.
- L'ordinamento con clic sull'intestazione riguarda solo la vista. Per salvare le righe in quell'ordine usa *Righe → Applica l'ordinamento ai dati*.
- Una modifica che tocca più di 20.000 celle di una colonna (sostituisci tutto, NULL su una colonna intera, incolla massivo) viene registrata come sostituzione della colonna. Le singole celle non vengono evidenziate in giallo: compare il `●` sull'intestazione. L'undo funziona normalmente.
- L'importazione CSV legge un file alla volta. Il CSV viene letto tutto in memoria, come il Parquet.
- Un solo file alla volta. I dataset partizionati (cartelle con molti `.parquet`) non sono supportati.
- I tipi union e i tipi extension non standard si leggono ma non si modificano.

## Prestazioni misurate

File di 3 milioni di righe e 4 colonne, macchina virtuale a 2 core:

| Operazione | Tempo |
|---|---|
| Apertura | 0,2 s |
| Ordinamento | 0,6 s |
| Filtro | 0,2 s |
| Sostituzione di 600.000 celle | 0,5 s |
| Statistiche su una colonna intera | 0,1 s |
| Salvataggio | 0,5 s |

## Struttura del codice

- `pqedit/core.py`: modello dati, senza Qt. Tipi, parsing e formattazione, modifiche come oggetti `Change` con `apply()`/`revert()`, viste ordinate/filtrate, salvataggio.
- `pqedit/safety.py`, `pqedit/recovery.py`: modifiche esterne, tabelle, copie di recupero.
- `pqedit/jsonl.py`, `pqedit/quality.py`: JSONL e controllo del dataset.
- `pqedit/extras.py`: pannello di lettura e finestra di controllo.
- `pqedit/desktop.py`, `linux/`: integrazione con il desktop Linux e creazione dell'AppImage.
- `pqedit/i18n.py`: scelta della lingua e testi inglesi.
- `pqedit/csvimport.py`: importazione CSV (rilevamento del formato, inferenza dei tipi, conversione verificata).
- `pqedit/ui.py`: interfaccia PySide6.
- `pqedit/selftest.py`: autodiagnosi dell'eseguibile (`ParquetEditor.exe --selftest`, esito in `%TEMP%\parquet-editor-selftest.log`).
- `tests/`: 133 test (core, CSV, JSONL, protezione dei dati, lingue, MSIX e interfaccia in modalità offscreen). Si eseguono con `$env:QT_QPA_PLATFORM='offscreen'; .\.venv\Scripts\python -m pytest -q tests`.

Gli errori imprevisti vengono mostrati con i dettagli e registrati in `%TEMP%\parquet-editor-errori.log`.

## Licenza

Copyright 2026 Massimo Camplone. Distribuito con licenza [Apache 2.0](LICENSE): puoi usarlo, modificarlo e ridistribuirlo conservando i crediti contenuti in [NOTICE](NOTICE). I componenti di terze parti sono elencati in [msix/LICENZE-TERZE-PARTI.txt](msix/LICENZE-TERZE-PARTI.txt).
