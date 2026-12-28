# Testi per Partner Center

## Descrizione breve
Controlla e correggi i dataset per l'AI: trova i problemi in conversazioni ed embedding nei file Parquet e JSONL, e modificali in una griglia.

## Descrizione
Parquet Edit controlla e corregge i dataset usati per addestrare e valutare modelli AI. Apre file Parquet e JSONL in una griglia, elenca i problemi di conversazioni ed embedding e spiega ognuno. Tutto avviene sul tuo computer: i dati non vengono inviati.

CONTROLLO DEI DATASET
- Conversazioni nei formati role/content, role/text e from/value: ruoli sconosciuti o fuori ordine, messaggi vuoti, risposta finale mancante
- Chiamate a strumenti incomplete: senza risposta, senza nome, con argomenti non validi
- Possibili chiavi di accesso e dati personali: email, telefoni, codici fiscali, IBAN, carte
- Embedding: vettori a zero, valori mancanti o non validi, dimensioni diverse
- Doppioni tra due file, per esempio addestramento e test
- Righe duplicate, valori vuoti e lunghezze dei testi

CORREZIONE
- Un clic porta alla conversazione, nel punto del problema
- Ogni problema ha una spiegazione; dove la soluzione è una sola, l'app la propone e cambia solo dopo la tua conferma
- Le conversazioni si modificano un messaggio alla volta
- I file JSONL si salvano direttamente: cambia solo ciò che hai modificato, il resto resta identico
- Le righe JSONL non valide non vengono saltate: le vedi in rosso e le correggi

EDITOR PARQUET
- Modifica diretta delle celle, con controllo del valore sul tipo della colonna
- Righe e colonne: inserisci, duplica, elimina, rinomina, sposta, cambia tipo
- Filtri, ordinamento, trova e sostituisci, annulla e ripeti, copia e incolla con Excel
- Importazione CSV con rilevamento di codifica, separatore e formato dei numeri; esportazione CSV e JSONL
- Strutture annidate (struct, list, map) modificabili come JSON
- Tipi, schema e metadati rispettati; colonna chiave facoltativa, senza NULL né duplicati
- Salvataggio atomico con copia .bak, avviso se un altro programma cambia il file, recupero dopo un'interruzione

I controlli cercano per forma: possono esserci falsi allarmi e casi non trovati, quindi un elenco vuoto non prova che il file sia privo di dati personali. Il file viene caricato interamente in memoria: per file più grandi della RAM serve un altro strumento. I file di tabelle Delta, Iceberg e Hudi si aprono in sola lettura.

Interfaccia in italiano, inglese, spagnolo e russo, scelta in base alla lingua di Windows. Autore: Massimo Camplone - https://tangram.page

## Parole chiave
parquet, jsonl, dataset, LLM, embedding, csv, editor

## Novità della 1.6.0
I file JSONL ora si aprono e si salvano direttamente: Salva riscrive lo stesso file e cambia solo ciò che hai modificato. Le righe non valide non vengono più saltate: le vedi in rosso, nella griglia e nell'elenco dei problemi, e le correggi con un doppio clic. Quando c'è una correzione proposta la trovi già inserita: controlla e premi OK. Gli errori JSON sono spiegati nella tua lingua. Il recupero dopo un'interruzione conserva anche le righe originali dei JSONL.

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

Sul tuo computer vengono conservati: posizione della finestra, elenco dei file recenti, ultima cartella usata, preferenze e, in caso di errore, un registro nella cartella temporanea. Mentre ci sono modifiche non salvate, una copia di recupero dei dati resta in una cartella locale del tuo profilo e viene eliminata quando salvi o scarti; puoi disattivarla dalla scheda File. Al salvataggio, e quando un'esportazione JSONL sostituisce un file, viene creata una copia .bak accanto al file; puoi disattivarla dalla scheda File.

Il link al sito dell'autore e la pagina degli aggiornamenti si aprono solo se li selezioni: l'applicazione non controlla da sola se ci sono nuove versioni. Microsoft Store può raccogliere dati su installazioni ed errori secondo la propria informativa.

Titolare e contatti: Massimo Camplone, tramite https://tangram.page
Ultimo aggiornamento: 28 dicembre 2026
