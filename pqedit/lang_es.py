"""Testi in spagnolo. Le chiavi sono i testi italiani del codice, nello stesso ordine di EN in i18n.py."""

ES = {
    "testo": "texto",
    "booleano": "booleano",
    "intero": "entero",
    "numero (virgola mobile)": "número (coma flotante)",
    "numero decimale esatto": "número decimal exacto",
    "data": "fecha",
    "data e ora": "fecha y hora",
    "ora": "hora",
    "durata ({0})": "duración ({0})",
    "binario": "binario",
    "struttura (JSON)": "estructura (JSON)",
    "mappa (JSON)": "mapa (JSON)",
    "lista (JSON)": "lista (JSON)",
    "solo NULL": "solo NULL",
    "true / false (anche si / no, 1 / 0)": "true / false (también sí / no, 1 / 0)",
    "3.14 (anche 3,14)": "3.14 (también 3,14)",
    "123.45 (max {0} cifre, {1} decimali)": "123.45 (máx. {0} dígitos, {1} decimales)",
    "2024-12-31 oppure 31/12/2024": "2024-12-31 o 31/12/2024",
    "2024-12-31 23:59:59 oppure 31/12/2024 23:59": "2024-12-31 23:59:59 o 31/12/2024 23:59",
    " (senza offset si assume {0}; con offset: +01:00)": " (sin desfase horario se supone {0}; con desfase: +01:00)",
    "numero intero di {0}": "número entero de {0}",
    "0x48656c6c6f oppure testo semplice": "0x48656c6c6f o texto normal",
    "JSON, es. ": "JSON, p. ej. ",
    "{\"chiave\": valore}": "{\"clave\": valor}",
    "[[chiave, valore], ...]": "[[clave, valor], ...]",
    "La colonna è obbligatoria (NOT NULL): serve un valore.":
        "La columna es obligatoria (NOT NULL): escribe un valor.",
    "formato ora": "formato de hora",
    "ora fuori intervallo": "hora fuera de intervalo",
    "troppe cifre decimali per la precisione '{0}'": "demasiados decimales para la precisión '{0}'",
    "serve un oggetto JSON {...}": "se necesita un objeto JSON {...}",
    "campi non previsti: {0}": "campos no previstos: {0}",
    "serve un oggetto JSON o una lista di coppie": "se necesita un objeto JSON o una lista de pares",
    "ogni elemento della mappa deve essere [chiave, valore]": "cada elemento del mapa debe ser [clave, valor]",
    "serve una lista JSON [...]": "se necesita una lista JSON [...]",
    "«{0}» è fuori intervallo per {1}: ammessi da {2} a {3}.":
        "«{0}» está fuera de intervalo para {1}: se admite de {2} a {3}.",
    "JSON non valido ({0}, carattere {1}). Formato atteso: {2}":
        "JSON no válido ({0}, carácter {1}). Formato esperado: {2}",
    " Troppe cifre per la precisione della colonna.": " Demasiados dígitos para la precisión de la columna.",
    " Fuso orario non risolvibile: indica l'offset, es. +01:00.":
        " No se puede determinar la zona horaria: indica el desfase, p. ej. +01:00.",
    "«{0}» non è un valore valido per {1} ({2}).{3}\nEsempio: {4}":
        "«{0}» no es un valor válido para el tipo {1} ({2}).{3}\nEjemplo: {4}",
    "«{0}» è una data ambigua: può essere giorno/mese o mese/giorno. Scrivila come 2024-12-31, oppure "
    "scegli l'ordine in Vista > Ordine delle date.\nEsempio: 2024-12-31":
        "«{0}» es una fecha ambigua: puede ser día/mes o mes/día. Escríbela como 2024-12-31 o elige el orden "
        "en Ver > Orden de las fechas.\nEjemplo: 2024-12-31",
    "contiene": "contiene",
    "non contiene": "no contiene",
    "è NULL": "es NULL",
    "non è NULL": "no es NULL",
    "Per le colonne annidate sono disponibili solo «contiene» e «è NULL».":
        "En las columnas anidadas solo están disponibles «contiene» y «es NULL».",
    "Valore del filtro non valido: {0}": "Valor de filtro no válido: {0}",
    "Per cercare i NULL usa l'operatore «è NULL».": "Para buscar los NULL usa el operador «es NULL».",
    "La colonna «{0}» ({1}) non è ordinabile.": "La columna «{0}» ({1}) no se puede ordenar.",
    "colonna_1": "columna_1",
    "colonna_{0}": "columna_{0}",
    "Il nome della colonna non può essere vuoto.": "El nombre de la columna no puede estar vacío.",
    "Esiste già una colonna «{0}».": "Ya existe una columna «{0}».",
    "La colonna è obbligatoria (NOT NULL) ma la conversione produce valori NULL.":
        "La columna es obligatoria (NOT NULL), pero la conversión produce valores NULL.",
    "  riga {0}: «{1}»": "  fila {0}: «{1}»",
    "Conversione a {0} impossibile: alcuni valori non sono convertibili (o perderebbero dati).\n":
        "No se puede convertir a {0}: algunos valores no son convertibles (o perderían datos).\n",
    "Conversione a {0} non supportata: {1}": "Conversión a {0} no admitida: {1}",
    "Il file deve avere almeno una colonna.": "El archivo debe tener al menos una columna.",
    "Nome di colonna duplicato: «{0}».": "Nombre de columna duplicado: «{0}».",
    "Esiste una colonna senza nome.": "Hay una columna sin nombre.",
    "La colonna obbligatoria «{0}» ha {1} valori NULL (righe {2}{3}).":
        "La columna obligatoria «{0}» tiene {1} valores NULL (filas {2}{3}).",
    "Impossibile salvare:\n• ": "No se puede guardar:\n• ",
    "Verifica fallita: scritte {0} righe invece di {1}. Il file originale non è stato toccato.":
        "Verificación fallida: se escribieron {0} filas en lugar de {1}. El archivo original no se ha tocado.",
    "Impossibile sostituire il file: probabilmente è aperto in un altro programma (Excel, Power BI, un "
    "altro editor...). Chiudilo e riprova.\nIl file originale non è stato modificato.":
        "No se puede reemplazar el archivo: probablemente está abierto en otro programa (Excel, Power BI, otro "
        "editor...). Ciérralo e inténtalo de nuevo.\nEl archivo original no se ha modificado.",
    "Righe": "Filas",
    "Valori distinti": "Valores distintos",
    "Minimo": "Mínimo",
    "Massimo": "Máximo",
    "Media": "Promedio",
    "Somma": "Suma",
    "{0} righe avevano meno campi delle intestazioni: completate con celle vuote.":
        "{0} filas tenían menos campos que el encabezado: se han completado con celdas vacías.",
    "{0} righe avevano campi in più, che sono stati ignorati (righe {1}{2}).":
        "{0} filas tenían campos de más, que se han ignorado (filas {1}{2}).",
    "«{0}»: {1} valori avevano zeri iniziali, persi nella conversione a numero. Se sono codici, reimporta "
    "la colonna come «Testo».":
        "«{0}»: {1} valores tenían ceros iniciales, que se han perdido al convertirlos en números. Si son "
        "códigos, vuelve a importar la columna como «Texto».",
    "«{0}»: {1} valori non validi importati come NULL.": "«{0}»: {1} valores no válidos importados como NULL.",
    "Il file contiene caratteri non validi per la codifica scelta ({0}).\nNel dialogo di importazione "
    "prova un'altra codifica, di solito «Windows / ANSI (cp1252)».":
        "El archivo contiene caracteres no válidos para la codificación elegida ({0}).\nEn el cuadro de "
        "importación prueba otra codificación, normalmente «Windows / ANSI (cp1252)».",
    "Il file non è leggibile come CSV con queste impostazioni:\n{0}":
        "El archivo no se puede leer como CSV con esta configuración:\n{0}",
    "Seleziona almeno una colonna da importare.": "Selecciona al menos una columna para importar.",
    "riga {0}: ": "fila {0}: ",
    "valore mancante in colonna obbligatoria": "falta un valor en una columna obligatoria",
    "«{0}»": "«{0}»",
    "«{0}» → {1}, {2}{3}": "«{0}» → {1}, {2}{3}",
    "Importazione annullata: alcuni valori non sono convertibili nel tipo scelto.\n\n• ":
        "Importación cancelada: algunos valores no se pueden convertir al tipo elegido.\n\n• ",
    "\n\nPer quelle colonne scegli il tipo «Testo», oppure attiva «Valori non validi → NULL».":
        "\n\nElige el tipo «Texto» para esas columnas o activa «Valores no convertibles → NULL».",
    "Testo (string)": "Texto (string)",
    "Intero (int64)": "Entero (int64)",
    "Intero (int32)": "Entero (int32)",
    "Intero (int16)": "Entero (int16)",
    "Intero (int8)": "Entero (int8)",
    "Numero (double / float64)": "Número (double / float64)",
    "Numero (float / float32)": "Número (float / float32)",
    "Decimale esatto (decimal128)": "Decimal exacto (decimal128)",
    "Booleano (bool)": "Booleano (bool)",
    "Data (date32)": "Fecha (date32)",
    "Data e ora (timestamp[us])": "Fecha y hora (timestamp[us])",
    "Data e ora UTC (timestamp[us, UTC])": "Fecha y hora UTC (timestamp[us, UTC])",
    "Data e ora (timestamp[ns])": "Fecha y hora (timestamp[ns])",
    "Data e ora (timestamp[ms])": "Fecha y hora (timestamp[ms])",
    "Ora (time64[us])": "Hora (time64[us])",
    "Binario (binary)": "Binario (binary)",
    "Lista di testi (list<string>)": "Lista de textos (list<string>)",
    "Lista di interi (list<int64>)": "Lista de enteros (list<int64>)",
    "cifre ": "dígitos ",
    "decimali ": "decimales ",
    "NULL (nessun valore)": "NULL (sin valor)",
    "Tipo: <code>{0}</code> — {1}": "Tipo: <code>{0}</code> — {1}",
    "Obbligatoria (NOT NULL)": "Obligatoria (NOT NULL)",
    "Ammette NULL": "Admite NULL",
    "<i>Colonna nuova</i>": "<i>Columna nueva</i>",
    "<i>● modificata, non ancora salvata</i>": "<i>● modificada, aún sin guardar</i>",
    "Riga {0} del file originale": "Fila {0} del archivo original",
    "Riga aggiunta": "Fila agregada",
    "Modifica «{0}»": "Editar «{0}»",
    "Formato: {0}": "Formato: {0}",
    "Ctrl+Invio": "Ctrl+Entrar",
    "Imposta NULL": "Establecer NULL",
    "Formatta JSON": "Dar formato al JSON",
    "JSON non valido: {0}": "JSON no válido: {0}",
    "Aggiungi colonna": "Agregar columna",
    "vuoto = NULL": "vacío = NULL",
    "Nome:": "Nombre:",
    "Tipo:": "Tipo:",
    "Valore iniziale:": "Valor inicial:",
    "Una colonna obbligatoria (NOT NULL) richiede un valore iniziale per le righe esistenti.":
        "Una columna obligatoria (NOT NULL) necesita un valor inicial para las filas existentes.",
    "Trova e sostituisci": "Buscar y reemplazar",
    "Maiuscole/minuscole": "Distinguir mayúsculas de minúsculas",
    "Solo colonna corrente": "Solo la columna actual",
    "Trova:": "Buscar:",
    "Sostituisci con:": "Reemplazar con:",
    "Trova successivo": "Buscar siguiente",
    "Precedente": "Anterior",
    "Sostituisci tutto": "Reemplazar todo",
    "Solo colonne di testo, solo righe visibili (rispetta il filtro)":
        "Solo columnas de texto y filas visibles (respeta el filtro)",
    "Questo file contiene conversazioni ed embedding: vuoi cercare i problemi?":
        "Este archivo contiene conversaciones y embeddings: ¿quieres buscar problemas?",
    "Questo file contiene conversazioni: vuoi cercare i problemi?":
        "Este archivo contiene conversaciones: ¿quieres buscar problemas?",
    "Questo file contiene embedding: vuoi cercare i problemi?":
        "Este archivo contiene embeddings: ¿quieres buscar problemas?",
    "Controlla adesso": "Comprobar ahora",
    "Non mostrare più": "No volver a mostrar",
    "Avviso all'apertura di file con conversazioni o embedding":
        "Aviso al abrir archivos con conversaciones o embeddings",
    "Propone il controllo quando apri uno di questi file":
        "Propone la comprobación al abrir uno de estos archivos",
    "Avviso attivo.": "Aviso activado.",
    "Avviso disattivato: si riattiva dalla scheda Controlli, con «{0}».":
        "Aviso desactivado: se vuelve a activar en la pestaña Comprobaciones, con «{0}».",
    "Chiudi": "Cerrar",
    "Nessun risultato": "Sin resultados",
    "Risultato {0} di {1}": "Resultado {0} de {1}",
    "  (ricominciato dall'inizio)": "  (se ha vuelto a empezar desde el principio)",
    "  (ricominciato dalla fine)": "  (se ha vuelto a empezar desde el final)",
    "Nessuna occorrenza nelle colonne di testo": "Ninguna coincidencia en las columnas de texto",
    "Sostituisci «{0}»": "Reemplazar «{0}»",
    "Sostituite {0} celle (Ctrl+Z per annullare)": "Celdas reemplazadas: {0} (Ctrl+Z para deshacer)",
    "Informazioni sul file": "Información del archivo",
    "Stato:": "Estado:",
    "File nuovo, non ancora salvato": "Archivo nuevo, aún sin guardar",
    "Percorso:": "Ruta:",
    "Dimensione:": "Tamaño:",
    "byte": "bytes",
    "{0} (non compresso ≈ {1})": "{0} (sin comprimir ≈ {1})",
    "Righe:": "Filas:",
    "Colonne:": "Columnas:",
    "{0} (prima: {1} righe)": "{0} (primero: {1} filas)",
    "Compressione:": "Compresión:",
    "Versione formato:": "Versión del formato:",
    "Creato da:": "Creado por:",
    "Timestamp INT96:": "Marcas de tiempo INT96:",
    "sì (mantenuti al salvataggio)": "sí (se conservan al guardar)",
    "sì": "sí",
    "no": "no",
    "Righe in memoria:": "Filas en memoria:",
    "{0} (visibili {1})": "{0} (visibles: {1})",
    "Generale": "General",
    "Nome": "Nombre",
    "Tipo": "Tipo",
    "Nessun metadato chiave/valore.": "No hay metadatos clave/valor.",
    "Metadati": "Metadatos",
    "chiave": "clave",
    "valore": "valor",
    "UTF-8 con BOM": "UTF-8 con BOM",
    "Windows cirillico (cp1251)": "Windows cirílico (cp1251)",
    "UTF-16 (Excel «Testo Unicode»)": "UTF-16 (Excel «Texto Unicode»)",
    "Virgola  ,": "Coma  ,",
    "Punto e virgola  ;": "Punto y coma  ;",
    "Tabulazione": "Tabulación",
    "Barra verticale  |": "Barra vertical  |",
    "Importa CSV — {0}": "Importar CSV — {0}",
    "<b>{0}</b> · {1} · formato rilevato automaticamente, puoi correggerlo qui sotto":
        "<b>{0}</b> · {1} · formato detectado automáticamente; puedes corregirlo aquí abajo",
    "Punto  (1234.56)": "Punto  (1,234.56)",
    "Virgola  (1.234,56)": "Coma  (1.234,56)",
    "La prima riga contiene i nomi delle colonne": "La primera fila contiene los nombres de las columnas",
    "Celle vuote nelle colonne di testo → NULL": "Celdas vacías en las columnas de texto → NULL",
    "Valori non convertibili → NULL (altrimenti l'importazione si ferma e indica le righe)":
        "Valores no convertibles → NULL (si no, la importación se detiene e indica las filas)",
    "Codifica:": "Codificación:",
    "Separatore:": "Separador:",
    "Decimali:": "Decimales:",
    "Date:": "Fechas:",
    "Giorno/mese/anno": "Día/mes/año",
    "Mese/giorno/anno": "Mes/día/año",
    "Non so: rifiuta le date ambigue": "No lo sé: rechazar las fechas ambiguas",
    "Rifiuta le date ambigue": "Rechazar las fechas ambiguas",
    "Destinazione:": "Destino:",
    "Nuovo file": "Archivo nuevo",
    "Aggiungi le righe in fondo al file aperto": "Agregar las filas al final del archivo abierto",
    " ({0} righe)": " ({0} filas)",
    "Importa": "Importar",
    "Impossibile leggere il file con queste impostazioni: {0}":
        "No se puede leer el archivo con esta configuración: {0}",
    "Colonna nel CSV": "Columna del CSV",
    "Colonna di destinazione": "Columna de destino",
    "Nome nel Parquet": "Nombre en el Parquet",
    "Esempi": "Ejemplos",
    "(ignora)": "(omitir)",
    "Anteprima su {0} righe": "Vista previa de {0} filas",
    " (il file è più lungo: i tipi sono dedotti da queste)":
        " (el archivo es más largo: los tipos se deducen de estas)",
    ". Durante l'importazione ogni valore viene comunque verificato.":
        ". Aun así, cada valor se comprueba durante la importación.",
    " La riga iniziale «sep=» di Excel è stata riconosciuta e saltata.":
        " Se ha reconocido y omitido la línea inicial «sep=» de Excel.",
    " I valori vengono convertiti nel tipo della colonna di destinazione; le colonne del file senza "
    "corrispondenza restano NULL.":
        " Los valores se convierten al tipo de la columna de destino; las columnas del archivo abierto sin "
        "correspondencia quedan en NULL.",
    " Codifica incerta: se negli esempi i testi sono illeggibili, cambia «Codifica».":
        " Codificación dudosa: si los textos de los ejemplos son ilegibles, cambia «Codificación».",
    " Alcune date sono ambigue: scegli l'ordine in «Date» per importarle come date.":
        " Algunas fechas son ambiguas: elige el orden en «Fechas» para importarlas como fechas.",
    "La colonna «{0}» è assegnata a due colonne del CSV.": "La columna «{0}» está asignada a dos columnas del CSV.",
    "Colonne obbligatorie (NOT NULL) senza corrispondenza nel CSV: ":
        "Columnas obligatorias (NOT NULL) sin correspondencia en el CSV: ",
    "La colonna {0} non ha un nome.": "La columna {0} no tiene nombre.",
    "Nome di colonna ripetuto: «{0}».": "Nombre de columna repetido: «{0}».",
    "Filtro:": "Filtro:",
    "valore…  (Invio per filtrare)": "valor…  (Entrar para filtrar)",
    "Distingui maiuscole/minuscole": "Distinguir mayúsculas de minúsculas",
    "Filtra": "Filtrar",
    "Rimuovi filtro": "Quitar filtro",
    "Tutte le colonne": "Todas las columnas",
    "&Nuovo": "&Nuevo",
    "Crea un nuovo file Parquet": "Crear un archivo Parquet nuevo",
    "&Apri…": "&Abrir…",
    "Apri un file Parquet": "Abrir un archivo Parquet",
    "&Importa CSV…": "&Importar CSV…",
    "Importa un CSV come nuovo file o in fondo a quello aperto":
        "Importar un CSV como archivo nuevo o al final del archivo abierto",
    "&Salva": "&Guardar",
    "Salva (con copia .bak dell'originale)": "Guardar (con copia .bak del original)",
    "Salva &con nome…": "Guardar &como…",
    "Salva in un altro file": "Guardar en otro archivo",
    "&Esporta vista in CSV…": "&Exportar vista a CSV…",
    "Esporta righe visibili in CSV": "Exportar las filas visibles a CSV",
    "&Informazioni sul file…": "In&formación del archivo…",
    "Schema, compressione, metadati": "Esquema, compresión, metadatos",
    "E&sci": "Sa&lir",
    "&Annulla": "&Deshacer",
    "&Ripeti": "&Rehacer",
    "&Copia": "&Copiar",
    "Copia le celle (incollabili in Excel)": "Copiar las celdas (se pueden pegar en Excel)",
    "Copia con &intestazioni": "Copiar con &encabezados",
    "I&ncolla": "&Pegar",
    "Incolla da Excel o da altre celle": "Pegar desde Excel o desde otras celdas",
    "Imposta &NULL": "Establecer &NULL",
    "Svuota le celle selezionate (NULL)": "Vaciar las celdas seleccionadas (NULL)",
    "Modifica in &finestra…": "Editar en &ventana…",
    "&Trova e sostituisci…": "&Buscar y reemplazar…",
    "Cerca in tutte le colonne": "Buscar en todas las columnas",
    "Trova precedente": "Buscar anterior",
    "&Vai alla riga…": "&Ir a la fila…",
    "Inserisci riga &sotto": "Insertar fila de&bajo",
    "Inserisce righe vuote sotto la selezione": "Inserta filas vacías debajo de la selección",
    "Inserisci riga s&opra": "Insertar fila &encima",
    "&Duplica righe": "&Duplicar filas",
    "Duplica le righe selezionate": "Duplicar las filas seleccionadas",
    "&Elimina righe": "E&liminar filas",
    "Elimina le righe selezionate": "Eliminar las filas seleccionadas",
    "Applica l'&ordinamento ai dati": "Aplicar el &orden a los datos",
    "Salva le righe nell'ordine attualmente visualizzato": "Guardar las filas en el orden que se muestra ahora",
    "&Aggiungi colonna…": "&Agregar columna…",
    "Aggiunge una colonna": "Agrega una columna",
    "&Rinomina colonna…": "Ca&mbiar nombre de columna…",
    "Cambia &tipo colonna…": "Cambiar &tipo de columna…",
    "&Elimina colonna": "&Eliminar columna",
    "&Profilo colonna…": "&Perfil de la columna…",
    "Valori distinti, minimo, massimo, più frequenti": "Valores distintos, mínimo, máximo, más frecuentes",
    "Seleziona colonna": "Seleccionar columna",
    "Seleziona riga": "Seleccionar fila",
    "Adatta &larghezza colonne": "Ajustar anc&ho de columnas",
    "&Filtro…": "&Filtro…",
    "&Rimuovi filtro e ordinamento": "&Quitar filtro y orden",
    "Crea copia &.bak al salvataggio": "Crear copia .&bak al guardar",
    "&Scorciatoie da tastiera": "&Métodos abreviados de teclado",
    "&Informazioni su ": "Acerca &de ",
    "Come il file originale": "Como el archivo original",
    "nessuna": "ninguna",
    "File &recenti": "Archivos &recientes",
    "Compressione al salvataggio": "Compresión al guardar",
    "&File": "&Archivo",
    "&Modifica": "&Edición",
    "&Righe": "&Filas",
    "&Colonne": "&Columnas",
    "&Vista": "&Ver",
    "&Aiuto": "A&yuda",
    "Verifica &aggiornamenti…": "&Buscar actualizaciones…",
    "Impossibile aprire la pagina degli aggiornamenti:\n{0}": "No se puede abrir la página de actualizaciones:\n{0}",
    "Principale": "Principal",
    "Annulla: {0} (Ctrl+Z)": "Deshacer: {0} (Ctrl+Z)",
    "Annulla (Ctrl+Z)": "Deshacer (Ctrl+Z)",
    "Ripeti: {0} (Ctrl+Y)": "Rehacer: {0} (Ctrl+Y)",
    "Ripeti (Ctrl+Y)": "Rehacer (Ctrl+Y)",
    "&Ordine delle date": "&Orden de las fechas",
    "Automatica (come il sistema)": "Automático (como el sistema)",
    "Il file è in sola lettura: cambiane i permessi o usa «Salva con nome».":
        "El archivo es de solo lectura: cambia sus permisos o usa «Guardar como».",
    "&Menu delle applicazioni…":
        "&Menú de aplicaciones…",
    "Aggiunge Parquet Edit al menu delle applicazioni, oppure lo toglie":
        "Añade Parquet Edit al menú de aplicaciones o lo quita",
    "Aggiunta al menu delle applicazioni…":
        "Añadiendo al menú de aplicaciones…",
    "Rimozione dal menu delle applicazioni…":
        "Quitando del menú de aplicaciones…",
    "Parquet Edit è già nel menu delle applicazioni. Vuoi toglierlo?\n\nIl file AppImage e i tuoi dati "
        "restano dove sono.":
        "Parquet Edit ya está en el menú de aplicaciones. ¿Quieres quitarlo?\n\nEl archivo AppImage y tus "
        "datos se quedan donde están.",
    "Togli dal menu":
        "Quitar del menú",
    "Parquet Edit è nel menu delle applicazioni e apre i file .parquet con un doppio clic.\n\nSe "
        "sposti o rinomini il file AppImage, aprilo una volta dalla nuova posizione: la voce si aggiorna "
        "da sola.":
        "Parquet Edit está en el menú de aplicaciones y abre los archivos .parquet con doble clic.\n\nSi "
        "mueves o cambias de nombre el archivo AppImage, ábrelo una vez desde la nueva ubicación: la "
        "entrada se actualiza sola.",
    "Voce rimossa dal menu delle applicazioni.": "Se ha quitado del menú de aplicaciones.",
    "La nuova lingua sarà attiva al prossimo avvio.":
        "El nuevo idioma se aplicará la próxima vez que inicies la aplicación.",
    "Ordine delle date: {0}": "Orden de las fechas: {0}",
    " (non salvato)": " (sin guardar)",
    "Senza titolo": "Sin título",
    "Righe: <b>{0}</b>": "Filas: <b>{0}</b>",
    " di {0} <span style='color:#b26a00'>(filtrate)</span>":
        " de {0} <span style='color:#b26a00'>(filtradas)</span>",
    " · Colonne: {0}": " · Columnas: {0}",
    " · Ordinate per «{0}» ({1})": " · Ordenadas por «{0}» ({1})",
    "decrescente": "descendente",
    "crescente": "ascendente",
    "Impossibile leggere «{0}» come file Parquet.\n\n{1}": "No se puede leer «{0}» como archivo Parquet.\n\n{1}",
    "Il file occupa circa {0} in memoria; ne sono disponibili {1}.\nL'apertura potrebbe rallentare molto "
    "il PC. Continuare?":
        "El archivo ocupa unos {0} en memoria; hay {1} disponibles.\nAbrirlo podría ralentizar mucho el "
        "equipo. ¿Continuar?",
    "Apertura di {0}…": "Abriendo {0}…",
    "Aperto: {0} righe, {1} colonne, {2}": "Abierto: {0} filas, {1} columnas, {2}",
    "Importa CSV": "Importar CSV",
    "CSV e testo delimitato (*.csv *.tsv *.txt *.tab);;Tutti i file (*)":
        "CSV y texto delimitado (*.csv *.tsv *.txt *.tab);;Todos los archivos (*)",
    "Impossibile leggere «{0}» come CSV.\n\n{1}": "No se puede leer «{0}» como CSV.\n\n{1}",
    "Importazione di {0}…": "Importando {0}…",
    "Importa {0} righe da {1}": "Importar {0} filas de {1}",
    "Importate {0} righe e {1} colonne da {2}": "Importadas {0} filas y {1} columnas de {2}",
    ". Salva (Ctrl+S) per creare il file Parquet": ". Guarda (Ctrl+S) para crear el archivo Parquet",
    "(nessuno)": "(ninguno)",
    "dati.parquet": "datos.parquet",
    "dati.csv": "datos.csv",
    "Salva con nome": "Guardar como",
    "Salvataggio di {0}…": "Guardando {0}…",
    "Salvato: {0} righe, {1}, compressione {2}": "Guardado: {0} filas, {1}, compresión {2}",
    "Salvare le modifiche a «{0}»?": "¿Guardar los cambios de «{0}»?",
    "CSV standard, virgola, UTF-8 (*.csv)": "CSV estándar, coma, UTF-8 (*.csv)",
    "CSV per Excel italiano, punto e virgola (*.csv)": "CSV para Excel con coma decimal, punto y coma (*.csv)",
    "Esporta vista in CSV": "Exportar vista a CSV",
    "Esportazione CSV…": "Exportando CSV…",
    "Esportate {0} righe in {1}": "Exportadas {0} filas a {1}",
    "Celle: {0}": "Celdas: {0}",
    "Somma: {0}": "Suma: {0}",
    "Media: {0}": "Promedio: {0}",
    "Min: {0}": "Mín.: {0}",
    "Max: {0}": "Máx.: {0}",
    "Copiare {0} celle? L'operazione può richiedere tempo.": "¿Copiar {0} celdas? La operación puede tardar.",
    "Copiate {0} celle": "Celdas copiadas: {0}",
    "«{0}»: {1}": "«{0}»: {1}",
    "Incolla": "Pegar",
    "Ignorate {0} colonne in eccesso": "Columnas sobrantes ignoradas: {0}",
    "I dati incollati superano la fine della tabella.\nAggiungere {0} righe in fondo?":
        "Los datos pegados sobrepasan el final de la tabla.\n¿Agregar {0} filas al final?",
    "Riga {0}, «{1}»: {2}": "Fila {0}, «{1}»: {2}",
    "Incolla annullato, alcuni valori non sono validi:\n\n": "Pegado cancelado, algunos valores no son válidos:\n\n",
    "Incollate {0} celle": "Celdas pegadas: {0}",
    "Colonne obbligatorie (NOT NULL) non svuotate: {0}": "Columnas obligatorias (NOT NULL) no vaciadas: {0}",
    "Inserisci righe": "Insertar filas",
    "Duplica {0} righe": "Duplicar {0} filas",
    "Duplicate {0} righe": "Filas duplicadas: {0}",
    "Elimina {0} righe": "Eliminar {0} filas",
    "Eliminate {0} righe (Ctrl+Z per annullare)": "Filas eliminadas: {0} (Ctrl+Z para deshacer)",
    "Nessun ordinamento attivo: clicca un'intestazione di colonna per ordinare.":
        "No hay ningún orden activo: haz clic en un encabezado de columna para ordenar.",
    "Applica ordinamento": "Aplicar orden",
    "Le righe verranno salvate nell'ordine visualizzato.": "Las filas se guardarán en el orden que se muestra.",
    "Vai alla riga": "Ir a la fila",
    "Riga (1 – {0}):": "Fila (1 – {0}):",
    "Aggiungi colonna «{0}»": "Agregar columna «{0}»",
    "Rinomina colonna": "Cambiar nombre de columna",
    "Nuovo nome per «{0}»:": "Nuevo nombre para «{0}»:",
    "Rinomina «{0}»": "Cambiar nombre de «{0}»",
    "Cambia tipo di «{0}»": "Cambiar tipo de «{0}»",
    "Tipo attuale:": "Tipo actual:",
    "Nuovo tipo:": "Tipo nuevo:",
    "I valori vengono convertiti senza perdita di dati; se qualche valore non è convertibile l'operazione "
    "viene annullata e ti mostro quali righe correggere.\nDal testo sono accettati anche formati come "
    "31/12/2024 e 3,14.":
        "Los valores se convierten sin perder datos; si alguno no se puede convertir, la operación se cancela "
        "y se indican las filas que hay que corregir.\nDesde texto también se aceptan fechas como 31/12/2024 y "
        "números con el separador decimal de tu sistema.",
    "Cambia tipo «{0}» in {1}": "Cambiar tipo de «{0}» a {1}",
    "«{0}» ora è {1}": "«{0}» ahora es {1}",
    "Un file Parquet deve avere almeno una colonna.": "Un archivo Parquet debe tener al menos una columna.",
    "Elimina colonna «{0}»": "Eliminar columna «{0}»",
    "Colonna «{0}» eliminata (Ctrl+Z per annullare)": "Columna «{0}» eliminada (Ctrl+Z para deshacer)",
    "Sposta «{0}»": "Mover «{0}»",
    "<h4>Valori più frequenti</h4><table cellspacing='0' cellpadding='3'>":
        "<h4>Valores más frecuentes</h4><table cellspacing='0' cellpadding='3'>",
    "Profilo di «{0}»": "Perfil de «{0}»",
    "{0} righe corrispondono al filtro": "Filas que cumplen el filtro: {0}",
    "Ordina crescente ↑": "Orden ascendente ↑",
    "Ordina decrescente ↓": "Orden descendente ↓",
    "Rimuovi ordinamento": "Quitar orden",
    "Filtra su questa colonna…": "Filtrar esta columna…",
    "Inserisci colonna a sinistra…": "Insertar columna a la izquierda…",
    "Inserisci colonna a destra…": "Insertar columna a la derecha…",
    "Sposta a sinistra": "Mover a la izquierda",
    "Sposta a destra": "Mover a la derecha",
    "Filtra per questo valore": "Filtrar por este valor",
    "Escludi questo valore": "Excluir este valor",
    "Importa CSV (nuovo file o righe in fondo al file aperto)":
        "Importar CSV (archivo nuevo o filas al final del archivo abierto)",
    "Doppio clic, F2 o digitare": "Doble clic, F2 o escribir",
    "Modifica la cella (Invio conferma e scende, Esc annulla)":
        "Editar la celda (Entrar confirma y baja, Esc cancela)",
    "Modifica in finestra (testi lunghi, JSON)": "Editar en ventana (textos largos, JSON)",
    "Canc": "Supr",
    "Imposta NULL nelle celle selezionate": "Establecer NULL en las celdas seleccionadas",
    "Copia / copia con intestazioni / incolla (compatibile Excel)":
        "Copiar / copiar con encabezados / pegar (compatible con Excel)",
    "Annulla / Ripeti (illimitato fino a 150 passi, anche dopo il salvataggio)":
        "Deshacer / Rehacer (hasta 150 pasos, incluso después de guardar)",
    "Ctrl++ o Ins / Ctrl+Maiusc+Ins": "Ctrl++ o Ins / Ctrl+Mayús+Ins",
    "Inserisci righe sotto / sopra": "Insertar filas debajo / encima",
    "Duplica righe": "Duplicar filas",
    "Ctrl+- o Ctrl+Canc": "Ctrl+- o Ctrl+Supr",
    "Elimina righe": "Eliminar filas",
    "Clic sull'intestazione": "Clic en el encabezado",
    "Ordina (crescente → decrescente → nessuno)": "Ordenar (ascendente → descendente → ninguno)",
    "Trascina l'intestazione": "Arrastrar el encabezado",
    "Sposta la colonna": "Mover la columna",
    "Filtro / rimuovi filtro e ordinamento": "Filtro / quitar filtro y orden",
    "Trova e sostituisci, successivo, precedente": "Buscar y reemplazar, siguiente, anterior",
    "Profilo della colonna": "Perfil de la columna",
    "Informazioni sul file (schema, compressione, metadati)":
        "Información del archivo (esquema, compresión, metadatos)",
    "Ctrl+Spazio / Maiusc+Spazio": "Ctrl+Espacio / Mayús+Espacio",
    "Seleziona colonna / riga": "Seleccionar columna / fila",
    "<p style='color:gray'>Colori: <span style='background:#ffd36b'>&nbsp;giallo&nbsp;</span> cella "
    "modificata non salvata, <span style='background:#9fd8a6'>&nbsp;verde&nbsp;</span> riga nuova, "
    "<i>NULL</i> in grigio corsivo. ● sull'intestazione: colonna modificata.</p>":
        "<p style='color:gray'>Colores: <span style='background:#ffd36b'>&nbsp;amarillo&nbsp;</span> celda "
        "modificada sin guardar, <span style='background:#9fd8a6'>&nbsp;verde&nbsp;</span> fila nueva, "
        "<i>NULL</i> en gris y cursiva. ● en el encabezado: columna modificada.</p>",
    "Scorciatoie da tastiera": "Métodos abreviados de teclado",
    "<h3>{0} {1}</h3><p>Editor di file Apache Parquet, con importazione CSV.</p><p>Autore: "
    "<b>{2}</b><br>Sito professionale: <a href='{3}'>Tangram.page</a></p><p>Apache Arrow {4} · Qt "
    "(PySide6), licenza LGPLv3</p><p>Il file viene riscritto per intero a ogni salvataggio, in modo "
    "atomico: prima un file temporaneo verificato, poi la sostituzione.</p>":
        "<h3>{0} {1}</h3><p>Editor de archivos Apache Parquet, con importación de CSV.</p><p>Autor: "
        "<b>{2}</b><br>Sitio profesional: <a href='{3}'>Tangram.page</a></p><p>Apache Arrow {4} · Qt "
        "(PySide6), licencia LGPLv3</p><p>Cada vez que guardas, el archivo se reescribe entero de forma "
        "atómica: primero un archivo temporal verificado y después el reemplazo.</p>",
    "Si è verificato un errore imprevisto:\n{0}\n\nI dati in memoria non sono stati persi: se possibile "
    "salva con nome in un nuovo file.":
        "Se ha producido un error inesperado:\n{0}\n\nLos datos en memoria no se han perdido: si es posible, "
        "guárdalos con otro nombre en un archivo nuevo.",
    "Il file è cambiato durante la lettura: un altro programma lo sta scrivendo. Riprova.":
        "El archivo ha cambiado durante la lectura: otro programa lo está escribiendo. Inténtalo de nuevo.",
    "Il file è stato modificato da un altro programma dopo l'apertura. Non è stato sovrascritto.":
        "Otro programa ha modificado el archivo después de abrirlo. No se ha sobrescrito.",
    "Questa cartella è una tabella {0}: scrivere qui un file può danneggiarla. Scegli un'altra cartella.":
        "Esta carpeta es una tabla {0}: escribir un archivo aquí puede dañarla. Elige otra carpeta.",
    "Il file fa parte di una tabella {0} ed è aperto in sola lettura. Usa «Modifica una copia».":
        "El archivo forma parte de una tabla {0} y está abierto en modo de solo lectura. Usa «Editar una "
        "copia».",
    "<b>Sola lettura.</b> Questo file fa parte di una tabella {0}: modificarlo qui può danneggiarla. Per "
    "cambiare i dati usa il motore della tabella.":
        "<b>Solo lectura.</b> Este archivo forma parte de una tabla {0}: modificarlo aquí puede dañarla. Para "
        "cambiar los datos usa el motor de la tabla.",
    "Modifica una copia": "Editar una copia",
    "-copia": "-copia",
    "Ora modifichi una copia: al salvataggio scegli una cartella fuori dalla tabella.":
        "Ahora estás editando una copia: al guardar, elige una carpeta fuera de la tabla.",
    "Attenzione: «{0}» è stato modificato da un altro programma.": "Atención: otro programa ha modificado «{0}».",
    "«{0}» è stato modificato da un altro programma. Ricaricarlo?":
        "Otro programa ha modificado «{0}». ¿Volver a cargarlo?",
    "«{0}» è stato modificato da un altro programma dopo l'apertura.\n\nSe sovrascrivi, le sue modifiche "
    "vengono sostituite dalle tue.":
        "Otro programa ha modificado «{0}» después de abrirlo.\n\nSi lo sobrescribes, tus cambios reemplazarán "
        "a los suyos.",
    " Una copia resta in .external.bak.": " Queda una copia en .external.bak.",
    " · versione iniziale in .bak": " · versión inicial en .bak",
    "Salva con nome…": "Guardar como…",
    "Sovrascrivi": "Sobrescribir",
    "&Recupero dopo un'interruzione": "Recuperación tras una interr&upción",
    "L'app si è chiusa senza salvare le modifiche a «{0}».\nUltima copia: {1}, {2} righe.":
        "La aplicación se cerró sin guardar los cambios de «{0}».\nÚltima copia: {1}, {2} filas.",
    "Recupera": "Recuperar",
    "Elimina la copia": "Eliminar la copia",
    "Recupero di {0}…": "Recuperando {0}…",
    "Modifiche recuperate. Salva per conservarle.": "Cambios recuperados. Guarda para conservarlos.",
    "Colonna c&hiave": "Columna c&lave",
    "Blocca NULL e duplicati nella colonna corrente": "Rechaza NULL y duplicados en la columna actual",
    "Colonna chiave: niente NULL né duplicati": "Columna clave: sin NULL ni duplicados",
    "Colonna chiave «{0}»: {1}.": "Columna clave «{0}»: {1}.",
    "{0} valori NULL (righe {1}{2})": "{0} valores NULL (filas {1}{2})",
    "«{0}» ripetuto {1} volte (righe {2}{3})": "«{0}» repetido {1} veces (filas {2}{3})",
    "... e altri {0} valori ripetuti": "... y otros {0} valores repetidos",
    "Modifica annullata: «{0}» è la colonna chiave e non ammette NULL o duplicati.\n\n• ":
        "Cambio cancelado: «{0}» es la columna clave y no admite NULL ni duplicados.\n\n• ",
    "«{0}» non può essere la chiave:\n\n• ": "«{0}» no puede ser la clave:\n\n• ",
    "«{0}» è la colonna chiave: NULL e duplicati verranno rifiutati":
        "«{0}» es la columna clave: se rechazarán los NULL y los duplicados",
    "«{0}» non è più la colonna chiave": "«{0}» ya no es la columna clave",
    "Una struttura o una lista non può essere una chiave.": "Una estructura o una lista no puede ser una clave.",
    "La colonna chiave «{0}» ora contiene NULL o duplicati: controllo disattivato.":
        "La columna clave «{0}» ahora contiene NULL o duplicados: comprobación desactivada.",
    "Importa &JSONL…": "Importar &JSONL…",
    "Importa JSONL": "Importar JSONL",
    "Importa un file con un oggetto JSON per riga": "Importar un archivo con un objeto JSON por línea",
    "Esporta vista in J&SONL…": "Exportar vista a J&SONL…",
    "Esporta vista in JSONL": "Exportar vista a JSONL",
    "Esporta le righe visibili, un oggetto JSON per riga": "Exportar las filas visibles, un objeto JSON por línea",
    "Esportazione JSONL…": "Exportando JSONL…",
    "JSONL (*.jsonl *.ndjson *.json);;Tutti i file (*)": "JSONL (*.jsonl *.ndjson *.json);;Todos los archivos (*)",
    "dati.jsonl": "datos.jsonl",
    "Dove vuoi importare «{0}»?": "¿Dónde quieres importar «{0}»?",
    "Importa le altre righe": "Importar las demás líneas",
    "Il file è in UTF-16: i file JSONL devono essere in UTF-8.":
        "El archivo está en UTF-16: los archivos JSONL deben estar en UTF-8.",
    "Il file non contiene righe da importare.": "El archivo no contiene filas que importar.",
    "non è un oggetto JSON {...}": "no es un objeto JSON {...}",
    "  riga {0}: {1}": "  línea {0}: {1}",
    "{0} righe non sono oggetti JSON validi:\n{1}": "{0} líneas no son objetos JSON válidos:\n{1}",
    "{0} righe non valide saltate.": "Líneas no válidas omitidas: {0}.",
    "Colonne con tipi misti o senza un tipo Parquet, importate come testo JSON: {0}.":
        "Columnas con tipos mixtos o sin un tipo Parquet, importadas como texto JSON: {0}.",
    "Campi senza una colonna corrispondente, ignorati: {0}.":
        "Campos sin una columna correspondiente, ignorados: {0}.",
    "Nessun campo del file corrisponde a una colonna aperta.":
        "Ningún campo del archivo corresponde a una columna abierta.",
    "Colonne obbligatorie (NOT NULL) assenti nel file: {0}":
        "Columnas obligatorias (NOT NULL) que faltan en el archivo: {0}",
    "riga {0}, «{1}»: valore mancante in colonna obbligatoria":
        "línea {0}, «{1}»: falta un valor en una columna obligatoria",
    "riga {0}, «{1}»: {2}": "línea {0}, «{1}»: {2}",
    "Importazione annullata: alcuni valori non sono convertibili nel tipo della colonna.\n\n• ":
        "Importación cancelada: algunos valores no se pueden convertir al tipo de la columna.\n\n• ",
    " · {0} valori NaN o infiniti scritti come null": " · {0} valores NaN o infinitos escritos como null",
    "Lettura": "Lectura",
    "Pannello di &lettura": "Panel de &lectura",
    "Mostra per intero la cella o la riga corrente (F7)": "Muestra completa la celda o la fila actual (F7)",
    "Pannello di lettura: cella o riga intera": "Panel de lectura: celda o fila completa",
    "Cella": "Celda",
    "Riga intera": "Fila completa",
    "Modifica…": "Editar…",
    "riga {0}": "fila {0}",
    "… (altri {0} caratteri)": "… ({0} caracteres más)",
    "{0} caratteri": "{0} caracteres",
    "{0} caratteri · {1} parole · {2} righe": "{0} caracteres · {1} palabras · {2} líneas",
    "conversazione · {0} messaggi · {1} caratteri": "conversación · {0} mensajes · {1} caracteres",
    "vettore · {0} valori": "vector · {0} valores",
    "Valori": "Valores",
    "Norma": "Norma",
    "NULL, NaN o infiniti": "NULL, NaN o infinitos",
    "Primi valori": "Primeros valores",
    "Controllo del &dataset…": "Comprobar el &dataset…",
    "Controllo del dataset": "Comprobación del dataset",
    "Controllo del dataset…": "Comprobando el dataset…",
    "Controllo del dataset: duplicati, vuoti, lunghezze": "Comprobación del dataset: duplicados, vacíos, longitudes",
    "Righe duplicate, valori vuoti, lunghezze": "Filas duplicadas, valores vacíos, longitudes",
    "Due righe sono duplicate se coincidono in tutte le colonne spuntate. Togli la spunta, per esempio, a "
    "un identificativo.":
        "Dos filas son duplicadas si coinciden en todas las columnas marcadas. Desmarca, por ejemplo, un "
        "identificador.",
    "Colonna": "Columna",
    "Testi vuoti": "Textos vacíos",
    "Lunghezza (min / mediana / max)": "Longitud (mín. / mediana / máx.)",
    "95% entro": "95 % hasta",
    "Ricalcola duplicati": "Recalcular duplicados",
    "Mostra righe duplicate": "Mostrar filas duplicadas",
    "Elimina duplicati (tieni la prima)": "Eliminar duplicados (conservar el primero)",
    "Elimina duplicati": "Eliminar duplicados",
    "Mostra NULL e vuoti della colonna": "Mostrar NULL y vacíos de la columna",
    "<b>{0}</b> righe. ": "<b>{0}</b> filas. ",
    "<b>1</b> è la ripetizione di un'altra.": "<b>1</b> repite otra.",
    "<b>{0}</b> sono ripetizioni di altre, in 1 gruppo.": "<b>{0}</b> repiten otras filas, en 1 grupo.",
    "<b>{0}</b> sono ripetizioni di altre, in {1} gruppi.": "<b>{0}</b> repiten otras filas, en {1} grupos.",
    "Nessuna riga duplicata.": "Ninguna fila duplicada.",
    "righe duplicate": "filas duplicadas",
    "NULL o vuoti in «{0}»": "NULL o vacíos en «{0}»",
    "{0} righe mostrate: {1}. «Rimuovi filtro» per tornare a tutte.":
        "Filas mostradas: {0} ({1}). «Quitar filtro» para volver a verlas todas.",
    "Ordine dei ruoli": "Orden de los roles",
    "Messaggio vuoto": "Mensaje vacío",
    "Risposta mancante": "Falta la respuesta",
    "Chiamata a strumento": "Llamada a herramienta",
    "Formato": "Estructura",
    "Embedding anomalo": "Embedding anómalo",
    "Chiave o token": "Clave o token",
    "Dato personale": "Dato personal",
    "Presente anche in un altro file":
        "También en otro archivo",
    "Possibile email: {0}": "Posible correo electrónico: {0}",
    "Possibile telefono: {0}": "Posible teléfono: {0}",
    "Possibile codice fiscale: {0}": "Posible código fiscal italiano: {0}",
    "Possibile IBAN: {0}": "Posible IBAN: {0}",
    "Possibile carta di pagamento: {0}": "Posible tarjeta de pago: {0}",
    "Possibile chiave privata": "Posible clave privada",
    "Possibile chiave {0}: {1}": "Posible clave de {0}: {1}",
    "Conversazione vuota o NULL": "Conversación vacía o NULL",
    "Il contenuto non è una conversazione JSON valida": "El contenido no es una conversación JSON válida",
    "Il messaggio non ha un ruolo": "El mensaje no tiene rol",
    "Ruolo sconosciuto: «{0}»": "Rol desconocido: «{0}»",
    "Il messaggio «{0}» è vuoto": "El mensaje «{0}» está vacío",
    "«{0}» dopo l'inizio della conversazione": "«{0}» después del inicio de la conversación",
    "Due messaggi «{0}» di seguito": "Dos mensajes «{0}» seguidos",
    "La conversazione inizia con «{0}» invece che con l'utente":
        "La conversación empieza con «{0}» y no con el usuario",
    "L'ultimo messaggio è «{0}»: manca la risposta finale": "El último mensaje es «{0}»: falta la respuesta final",
    "Chiamata a «{0}» senza risposta": "Llamada a «{0}» sin respuesta",
    "Risposta di uno strumento senza una chiamata corrispondente":
        "Respuesta de una herramienta sin una llamada correspondiente",
    "Chiamata senza il nome della funzione": "Llamada sin el nombre de la función",
    "Argomenti di «{0}» non validi: serve un oggetto JSON": "Argumentos de «{0}» no válidos: hace falta un objeto JSON",
    "Identificativo di chiamata ripetuto: {0}": "Identificador de llamada repetido: {0}",
    "«{0}» non contiene conversazioni.": "«{0}» no contiene conversaciones.",
    "Conversazione identica alla riga {0} di «{1}»": "Conversación idéntica a la fila {0} de «{1}»",
    "Stessa domanda della riga {0} di «{1}»": "Misma pregunta que la fila {0} de «{1}»",
    "Dimensione {0} invece di {1}": "Dimensión {0} en lugar de {1}",
    "Valori NULL, NaN o infiniti: {0}": "Valores NULL, NaN o infinitos: {0}",
    "Norma zero: tutti i valori sono 0": "Norma cero: todos los valores son 0",
    "Riga": "Fila",
    "Messaggio": "Mensaje",
    "Problema": "Incidencia",
    "Dettaglio": "Detalle",
    "Riga nascosta dal filtro: selezionandola il filtro viene tolto":
        "Fila oculta por el filtro: al seleccionarla se quita el filtro",
    "Problemi in conversazioni ed embedding": "Incidencias en conversaciones y embeddings",
    "C&ontrolli": "C&omprobaciones",
    "Prima apri un file.": "Primero abre un archivo.",
    "Serve solo per i file in sola lettura.": "Solo sirve para los archivos de solo lectura.",
    "Prima premi «{0}» nella scheda Controlli.": "Primero pulsa «{0}» en la pestaña Comprobaciones.",
    "Prima scegli un problema nell'elenco in basso.": "Primero elige un problema en la lista de abajo.",
    "Il file è in sola lettura: usa «Modifica una copia».": "El archivo es de solo lectura: usa «Editar una copia».",
    "La conversazione è anche nell'altro file: si può eliminare la riga.":
        "La conversación también está en el otro archivo: se puede eliminar la fila.",
    "Nessun problema nell'elenco.": "No hay problemas en la lista.",
    "Nel file non ci sono conversazioni da confrontare.": "El archivo no tiene conversaciones que comparar.",
    "[rimosso]": "[eliminado]",
    "Perché è un problema:": "Por qué es un problema:",
    "Come si corregge:": "Cómo se corrige:",
    "Esempio:": "Ejemplo:",
    "Cambia in {0}": "Cambiar a {0}",
    "Sposta all'inizio": "Mover al principio",
    "Sostituisci con {0}": "Sustituir por {0}",
    "Tutti i problemi possibili, con spiegazione ed esempio": "Todos los problemas posibles, con explicación y ejemplo",
    "Guida ai problemi": "Guía de problemas",
    "&Guida ai problemi…": "&Guía de problemas…",
    "Correggi…": "Corregir…",
    "Ignora": "Ignorar",
    "Nasconde la segnalazione fino al prossimo controllo": "Oculta la incidencia hasta la próxima comprobación",
    "Elimina la riga": "Eliminar la fila",
    "Cerca doppioni in un altro file…":
        "Buscar duplicados en otro archivo…",
    "Trova le conversazioni di questo file che ci sono anche in un altro: file di addestramento e file di test non devono averne in comune.\nPer i doppioni dentro questo file usa «{0}».":
        "Encuentra las conversaciones de este archivo que también están en otro: los archivos de entrenamiento y de prueba no deben tener ninguna en común.\nPara los duplicados dentro de este archivo usa «{0}».",
    "Ricontrolla tutto": "Comprobar todo de nuevo",
    "Tutti ({0})": "Todas ({0})",
    "Problemi: {0}, in {1} righe su {2}.": "Incidencias: {0}, en {1} de {2} filas.",
    "Nessun problema trovato dai controlli.": "Las comprobaciones no han encontrado incidencias.",
    "Nessun controllo eseguito.": "No se ha hecho ninguna comprobación.",
    "Ignorati: {0}.": "Ignoradas: {0}.",
    "Succede in {0} righe su {1}: forse il file è fatto così apposta. Compare una volta sola; «Ignora» vale per "
    "tutte.":
        "Ocurre en {0} filas de {1}: puede que el archivo esté hecho así a propósito. Aparece una sola vez; "
        "«Ignorar» vale para todas.",
    "Confronto con «{0}».": "Comparado con «{0}».",
    "I dati sono cambiati: premi «Ricontrolla tutto».": "Los datos han cambiado: pulsa «Comprobar todo de nuevo».",
    "Aggiungi sotto": "Añadir debajo",
    "Elimina messaggio": "Eliminar mensaje",
    "Sposta su": "Subir",
    "Sposta giù": "Bajar",
    "Ruolo:": "Rol:",
    "Altri campi del messaggio (JSON):": "Otros campos del mensaje (JSON):",
    "Contenuto in più parti: si modifica qui sotto come JSON.": "Contenido en varias partes: se edita abajo como JSON.",
    "Scegli il ruolo del messaggio.": "Elige el rol del mensaje.",
    "serve un oggetto JSON, per esempio {0}": "hace falta un objeto JSON, por ejemplo {0}",
    "Controllo di con&versazioni ed embedding…": "Comprobar con&versaciones y embeddings…",
    "Ruoli, messaggi vuoti, risposte mancanti, chiavi, dati personali, embedding anomali":
        "Roles, mensajes vacíos, respuestas que faltan, claves, datos personales, embeddings anómalos",
    "Problema successivo": "Incidencia siguiente",
    "Problema precedente": "Incidencia anterior",
    "Problema successivo / precedente": "Incidencia siguiente / anterior",
    "Controllo di conversazioni ed embedding…": "Comprobando conversaciones y embeddings…",
    "Controllo di conversazioni ed embedding: elenco dei problemi":
        "Comprobar conversaciones y embeddings: lista de incidencias",
    "Scegli il file in cui cercare i doppioni":
        "Elige el archivo en el que buscar los duplicados",
    "Parquet e JSONL (*.parquet *.parq *.pq *.jsonl *.ndjson *.json);;Tutti i file (*)":
        "Parquet y JSONL (*.parquet *.parq *.pq *.jsonl *.ndjson *.json);;Todos los archivos (*)",
    "Lettura di {0}…": "Leyendo {0}…",
    "Nessuna colonna contiene conversazioni o embedding.\n\nLe conversazioni hanno messaggi con i campi "
    "role e content (o text), oppure from e value, in una lista o come testo JSON. Gli embedding sono liste di "
    "almeno 16 numeri con la virgola.":
        "Ninguna columna contiene conversaciones ni embeddings.\n\nLas conversaciones tienen mensajes con "
        "los campos role y content (o text), o from y value, en una lista o como texto JSON. Los embeddings son "
        "listas de al menos 16 números decimales.",
    "Filtro tolto per mostrare la riga {0}.": "Filtro quitado para mostrar la fila {0}.",
    "Correggi la conversazione · riga {0}": "Corregir la conversación · fila {0}",
    "Apri file Parquet, CSV o JSONL": "Abrir un archivo Parquet, CSV o JSONL",
    "Apri (Parquet, CSV, JSONL) / Salva / Salva con nome": "Abrir (Parquet, CSV, JSONL) / Guardar / Guardar como",
    "Tutti i formati (*.parquet *.parq *.pq *.csv *.tsv *.txt *.jsonl *.ndjson *.json);;File Parquet "
    "(*.parquet *.parq *.pq);;CSV (*.csv *.tsv *.txt);;JSONL (*.jsonl *.ndjson *.json);;Tutti i file (*)":
        "Todos los formatos (*.parquet *.parq *.pq *.csv *.tsv *.txt *.jsonl *.ndjson *.json);;Archivos "
        "Parquet (*.parquet *.parq *.pq);;CSV (*.csv *.tsv *.txt);;JSONL (*.jsonl *.ndjson *.json);;Todos los "
        "archivos (*)",
    "Row group:": "Grupos de filas:",
    "Schema": "Esquema",
    # ---- JSONL come documento
    "Verifica fallita: il file originale non è stato toccato.":
        "Verificación fallida: el archivo original no se ha tocado.",
    "Una riga JSONL deve essere un solo oggetto JSON {...}.":
        "Una línea JSONL debe ser un solo objeto JSON {...}.",
    "Le righe JSONL non valide non possono entrare in un file Parquet: correggile o eliminale.":
        "Las líneas JSONL no válidas no pueden entrar en un archivo Parquet: corrígelas o elimínalas.",
    "La riga non è un oggetto JSON valido: {0}":
        "La línea no es un objeto JSON válido: {0}",
    "Riga non valida":
        "Línea no válida",
    "Riga non valida: doppio clic per correggerla":
        "Línea no válida: doble clic para corregirla",
    "Righe non valide:":
        "Líneas no válidas:",
    "Righe non valide in questo file: {0}. Restano nel file come sono finché non le correggi o le elimini.":
        "Líneas no válidas en este archivo: {0}. Se quedan en el archivo tal como están hasta que las corrijas o las elimines.",
    "(riga intera)":
        "(línea entera)",
    "Togli la correzione proposta":
        "Quitar la corrección propuesta",
    "la correzione è già qui sotto. Controllala e premi OK. Con Annulla non cambia niente.":
        "la corrección ya está abajo. Revísala y pulsa Aceptar. Con Cancelar no cambia nada.",
    "Correzione tolta: la conversazione è di nuovo com'era. Correggila qui sotto.":
        "Corrección quitada: la conversación vuelve a estar como antes. Corrígela abajo.",
    "La riga {0} non è valida: prima correggila per intero (doppio clic).":
        "La línea {0} no es válida: primero corrígela entera (doble clic).",
    " · {0} righe non valide lasciate come sono":
        " · {0} líneas no válidas dejadas como están",
    " · {0} righe non valide lasciate fuori":
        " · {0} líneas no válidas excluidas",
    "Questa riga non è testo UTF-8: si può solo eliminare.":
        "Esta línea no es texto UTF-8: solo se puede eliminar.",
    "Correggi la riga {0}":
        "Corregir la línea {0}",
    "File Parquet (*.parquet)":
        "Archivos Parquet (*.parquet)",
    "Tutti i file (*)":
        "Todos los archivos (*)",
    "Questo file non viene da un JSONL: per crearne uno usa «{0}» nella scheda File.":
        "Este archivo no procede de un JSONL: para crear uno usa «{0}» en la pestaña Archivo.",
    "{0} righe non sono JSON valido e non possono entrare in un file Parquet.":
        "{0} líneas no son JSON válido y no pueden entrar en un archivo Parquet.",
    "Mostrale nell'elenco dei problemi":
        "Mostrarlas en la lista de problemas",
    "Salva senza quelle righe":
        "Guardar sin esas líneas",
    "Salvato: {0} righe, {1}":
        "Guardado: {0} filas, {1}",
    # ---- errori JSON
    "manca una virgola o una parentesi di chiusura": "falta una coma o un paréntesis de cierre",
    "mancano i due punti dopo il nome di un campo": "faltan los dos puntos después del nombre de un campo",
    "serve il nome di un campo tra virgolette doppie": "hace falta el nombre de un campo entre comillas dobles",
    "manca un valore": "falta un valor",
    "virgolette aperte e mai chiuse": "comillas abiertas y nunca cerradas",
    "c'è altro testo dopo la fine": "hay más texto después del final",
    "virgola di troppo prima della parentesi di chiusura": "sobra una coma antes del paréntesis de cierre",
    "a capo o tabulazione dentro un testo: si scrivono \\n e \\t": "salto de línea o tabulación dentro de un texto: se escriben \\n y \\t",
    "barra rovesciata seguita da un carattere non ammesso": "barra invertida seguida de un carácter no permitido",
    "codice \\u incompleto: servono quattro cifre esadecimali": "código \\u incompleto: hacen falta cuatro cifras hexadecimales",
    "{0} (riga {1}, colonna {2})": "{0} (línea {1}, columna {2})",
    "{0} (carattere {1})": "{0} (carácter {1})",
    "non è testo UTF-8": "no es texto UTF-8",
    "troppi livelli di parentesi": "demasiados niveles de paréntesis",
}
