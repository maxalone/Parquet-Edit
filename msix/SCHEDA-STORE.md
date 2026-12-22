# Testi per Partner Center

## Descrizione breve
Apri, modifica e salva file Parquet come in un foglio di calcolo, con importazione CSV.

## Descrizione
Parquet Edit apre i file Apache Parquet in una griglia e permette di modificarli rispettandone tipi, schema e metadati.

- Modifica diretta delle celle, con controllo del valore sul tipo della colonna
- Righe e colonne: inserisci, duplica, elimina, rinomina, sposta, cambia tipo
- Filtri, ordinamento, trova e sostituisci, annulla e ripeti
- Copia e incolla con Excel
- Importazione CSV con rilevamento di codifica, separatore e formato dei numeri
- Esportazione CSV
- Strutture annidate (struct, list, map) modificabili come JSON
- Salvataggio atomico, con copia .bak del file precedente

Il file viene caricato interamente in memoria: per file più grandi della RAM serve un altro strumento. Non è adatto a modificare i singoli file di una tabella Delta, Iceberg o Hudi.

Interfaccia in italiano e inglese, scelta in base alla lingua di Windows. Autore: Massimo Camplone - https://tangram.page

## Parole chiave
parquet, csv, arrow, data, editor, dataset

## Categoria
Strumenti di sviluppo

## Motivazione per runFullTrust
Parquet Edit è un'applicazione desktop Win32 (Python e Qt). Richiede runFullTrust per essere eseguita come applicazione desktop e per leggere e salvare i file scelti dall'utente, compresa la copia di backup nella stessa cartella. Non richiede privilegi di amministratore, non installa servizi o driver e non trasmette dati.

## Visibilità
Disponibile tramite link diretto, non individuabile nello Store.

## Screenshot
Almeno uno, PNG, minimo 1366 x 768. Usare un file di esempio senza dati personali.

## Indirizzi
- Sito: https://parquetedit.tangram.page
- Privacy: https://parquetedit.tangram.page/privacy.html
- Assistenza: https://github.com/maxalone/Parquet-Edit/issues

## Informativa sulla privacy (già pubblicata sul sito)
**Parquet Edit - Informativa sulla privacy**

Parquet Edit non raccoglie, non trasmette e non condivide dati personali. I file che apri vengono elaborati soltanto sul tuo computer. L'applicazione non contiene pubblicità, telemetria o sistemi di tracciamento e non richiede un account.

Sul tuo computer vengono conservati: posizione della finestra, elenco dei file recenti, ultima cartella usata, preferenze e, in caso di errore, un registro nella cartella temporanea. Al salvataggio viene creata una copia .bak accanto al file; puoi disattivarla dal menu File.

Il link al sito dell'autore si apre nel browser solo se lo selezioni. Microsoft Store può raccogliere dati su installazioni ed errori secondo la propria informativa.

Titolare e contatti: Massimo Camplone, tramite https://tangram.page
Ultimo aggiornamento: 22 dicembre 2026
