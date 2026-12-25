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
- Importazione ed esportazione JSONL, esportazione CSV
- Pannello di lettura per testi lunghi e conversazioni; embedding riassunti
- Controllo del dataset: righe duplicate, valori vuoti, lunghezze
- Controllo di conversazioni ed embedding: elenco dei problemi, un clic per aprirli e correggerli
- Colonna chiave facoltativa, senza NULL né duplicati
- Strutture annidate (struct, list, map) modificabili come JSON
- Salvataggio atomico con copia .bak, avviso se un altro programma cambia il file, recupero dopo un'interruzione

Il file viene caricato interamente in memoria: per file più grandi della RAM serve un altro strumento. I file di tabelle Delta, Iceberg e Hudi si aprono in sola lettura.

Interfaccia in italiano, inglese, spagnolo e russo, scelta in base alla lingua di Windows. Autore: Massimo Camplone - https://tangram.page

## Parole chiave
parquet, csv, jsonl, arrow, dataset, editor

## Novità della 1.4.1
Nuovo controllo per i dataset di AI: trova ruoli fuori ordine, messaggi vuoti, risposte mancanti, possibili chiavi e dati personali, embedding anomali, e apre ogni problema nel punto da correggere. Interfaccia anche in spagnolo e russo. I CSV russi di Excel (Windows-1251) si importano senza testi illeggibili. In spagnolo e in russo numeri e date seguono le abitudini del Paese. Dal menu Aiuto si apre la pagina degli aggiornamenti.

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

## Informativa sulla privacy (pubblicata sul sito)
**Parquet Edit - Informativa sulla privacy**

Parquet Edit non raccoglie, non trasmette e non condivide dati personali. I file che apri vengono elaborati soltanto sul tuo computer. L'applicazione non contiene pubblicità, telemetria o sistemi di tracciamento e non richiede un account.

Sul tuo computer vengono conservati: posizione della finestra, elenco dei file recenti, ultima cartella usata, preferenze e, in caso di errore, un registro nella cartella temporanea. Mentre ci sono modifiche non salvate, una copia di recupero dei dati resta in una cartella locale del tuo profilo e viene eliminata quando salvi o scarti; puoi disattivarla dal menu File. Al salvataggio viene creata una copia .bak accanto al file; puoi disattivarla dal menu File.

Il link al sito dell'autore e la pagina degli aggiornamenti si aprono solo se li selezioni: l'applicazione non controlla da sola se ci sono nuove versioni. Microsoft Store può raccogliere dati su installazioni ed errori secondo la propria informativa.

Titolare e contatti: Massimo Camplone, tramite https://tangram.page
Ultimo aggiornamento: 22 dicembre 2026
