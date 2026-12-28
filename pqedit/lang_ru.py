"""Testi in russo. Le chiavi sono i testi italiani del codice, nello stesso ordine di EN in i18n.py."""

RU = {
    "testo": "текст",
    "booleano": "логический",
    "intero": "целое число",
    "numero (virgola mobile)": "число (с плавающей запятой)",
    "numero decimale esatto": "точное десятичное число",
    "data": "дата",
    "data e ora": "дата и время",
    "ora": "время",
    "durata ({0})": "длительность ({0})",
    "binario": "двоичные данные",
    "struttura (JSON)": "структура (JSON)",
    "mappa (JSON)": "словарь (JSON)",
    "lista (JSON)": "список (JSON)",
    "solo NULL": "только NULL",
    "true / false (anche si / no, 1 / 0)": "true / false (также да / нет, 1 / 0)",
    "3.14 (anche 3,14)": "3.14 (также 3,14)",
    "123.45 (max {0} cifre, {1} decimali)": "123.45 (цифр: не более {0}, после запятой: {1})",
    "2024-12-31 oppure 31/12/2024": "2024-12-31 или 31.12.2024",
    "2024-12-31 23:59:59 oppure 31/12/2024 23:59": "2024-12-31 23:59:59 или 31.12.2024 23:59",
    " (senza offset si assume {0}; con offset: +01:00)": " (без смещения используется {0}; со смещением: +01:00)",
    "numero intero di {0}": "целое число, единица: {0}",
    "0x48656c6c6f oppure testo semplice": "0x48656c6c6f или обычный текст",
    "JSON, es. ": "JSON, например ",
    "{\"chiave\": valore}": "{\"ключ\": значение}",
    "[[chiave, valore], ...]": "[[ключ, значение], ...]",
    "La colonna è obbligatoria (NOT NULL): serve un valore.": "Столбец обязательный (NOT NULL): введите значение.",
    "formato ora": "формат времени",
    "ora fuori intervallo": "время вне допустимого диапазона",
    "troppe cifre decimali per la precisione '{0}'": "слишком много знаков после запятой для точности '{0}'",
    "serve un oggetto JSON {...}": "нужен объект JSON {...}",
    "campi non previsti: {0}": "неизвестные поля: {0}",
    "serve un oggetto JSON o una lista di coppie": "нужен объект JSON или список пар",
    "ogni elemento della mappa deve essere [chiave, valore]":
        "каждый элемент словаря должен иметь вид [ключ, значение]",
    "serve una lista JSON [...]": "нужен список JSON [...]",
    "«{0}» è fuori intervallo per {1}: ammessi da {2} a {3}.":
        "«{0}» вне диапазона для {1}: допустимо от {2} до {3}.",
    "JSON non valido ({0}, carattere {1}). Formato atteso: {2}":
        "Недопустимый JSON ({0}, символ {1}). Ожидаемый формат: {2}",
    " Troppe cifre per la precisione della colonna.": " Слишком много цифр для точности столбца.",
    " Fuso orario non risolvibile: indica l'offset, es. +01:00.":
        " Не удалось определить часовой пояс: укажите смещение, например +01:00.",
    "«{0}» non è un valore valido per {1} ({2}).{3}\nEsempio: {4}":
        "«{0}» — недопустимое значение для типа «{1}» ({2}).{3}\nПример: {4}",
    "«{0}» è una data ambigua: può essere giorno/mese o mese/giorno. Scrivila come 2024-12-31, oppure "
    "scegli l'ordine in Vista > Ordine delle date.\nEsempio: 2024-12-31":
        "«{0}» — неоднозначная дата: это может быть день/месяц или месяц/день. Введите её в виде 2024-12-31 "
        "или выберите порядок в меню Вид > Порядок дат.\nПример: 2024-12-31",
    "contiene": "содержит",
    "non contiene": "не содержит",
    "è NULL": "равно NULL",
    "non è NULL": "не равно NULL",
    "Per le colonne annidate sono disponibili solo «contiene» e «è NULL».":
        "Для вложенных столбцов доступны только условия «содержит» и «равно NULL».",
    "Valore del filtro non valido: {0}": "Недопустимое значение фильтра: {0}",
    "Per cercare i NULL usa l'operatore «è NULL».": "Чтобы найти NULL, используйте условие «равно NULL».",
    "La colonna «{0}» ({1}) non è ordinabile.": "Столбец «{0}» ({1}) нельзя отсортировать.",
    "colonna_1": "столбец_1",
    "colonna_{0}": "столбец_{0}",
    "Il nome della colonna non può essere vuoto.": "Имя столбца не может быть пустым.",
    "Esiste già una colonna «{0}».": "Столбец «{0}» уже существует.",
    "La colonna è obbligatoria (NOT NULL) ma la conversione produce valori NULL.":
        "Столбец обязательный (NOT NULL), но при преобразовании получаются значения NULL.",
    "  riga {0}: «{1}»": "  строка {0}: «{1}»",
    "Conversione a {0} impossibile: alcuni valori non sono convertibili (o perderebbero dati).\n":
        "Преобразовать в {0} нельзя: некоторые значения не преобразуются (или данные были бы потеряны).\n",
    "Conversione a {0} non supportata: {1}": "Преобразование в {0} не поддерживается: {1}",
    "Il file deve avere almeno una colonna.": "В файле должен быть хотя бы один столбец.",
    "Nome di colonna duplicato: «{0}».": "Повторяющееся имя столбца: «{0}».",
    "Esiste una colonna senza nome.": "Есть столбец без имени.",
    "La colonna obbligatoria «{0}» ha {1} valori NULL (righe {2}{3}).":
        "В обязательном столбце «{0}» есть значения NULL: {1} (строки {2}{3}).",
    "Impossibile salvare:\n• ": "Не удалось сохранить:\n• ",
    "Verifica fallita: scritte {0} righe invece di {1}. Il file originale non è stato toccato.":
        "Проверка не пройдена: записано строк: {0}, ожидалось: {1}. Исходный файл не изменён.",
    "Impossibile sostituire il file: probabilmente è aperto in un altro programma (Excel, Power BI, un "
    "altro editor...). Chiudilo e riprova.\nIl file originale non è stato modificato.":
        "Не удалось заменить файл: вероятно, он открыт в другой программе (Excel, Power BI, другой "
        "редактор...). Закройте его и повторите попытку.\nИсходный файл не изменён.",
    "Righe": "Строки",
    "Valori distinti": "Различные значения",
    "Minimo": "Минимум",
    "Massimo": "Максимум",
    "Media": "Среднее",
    "Somma": "Сумма",
    "{0} righe avevano meno campi delle intestazioni: completate con celle vuote.":
        "Строк, где полей меньше, чем в заголовке: {0}. Они дополнены пустыми ячейками.",
    "{0} righe avevano campi in più, che sono stati ignorati (righe {1}{2}).":
        "Строк с лишними полями: {0}. Лишние поля пропущены (строки {1}{2}).",
    "«{0}»: {1} valori avevano zeri iniziali, persi nella conversione a numero. Se sono codici, reimporta "
    "la colonna come «Testo».":
        "«{0}»: значений с начальными нулями: {1}. При преобразовании в числа нули потеряны. Если это коды, "
        "импортируйте столбец заново как «Текст».",
    "«{0}»: {1} valori non validi importati come NULL.":
        "«{0}»: недопустимых значений, импортированных как NULL: {1}.",
    "Il file contiene caratteri non validi per la codifica scelta ({0}).\nNel dialogo di importazione "
    "prova un'altra codifica, di solito «Windows / ANSI (cp1252)».":
        "Файл содержит символы, недопустимые в выбранной кодировке ({0}).\nВыберите другую кодировку в окне "
        "импорта, обычно «Windows, кириллица (cp1251)».",
    "Il file non è leggibile come CSV con queste impostazioni:\n{0}":
        "Файл не читается как CSV с этими параметрами:\n{0}",
    "Seleziona almeno una colonna da importare.": "Выберите хотя бы один столбец для импорта.",
    "riga {0}: ": "строка {0}: ",
    "valore mancante in colonna obbligatoria": "нет значения в обязательном столбце",
    "«{0}»": "«{0}»",
    "«{0}» → {1}, {2}{3}": "«{0}» → {1}, {2}{3}",
    "Importazione annullata: alcuni valori non sono convertibili nel tipo scelto.\n\n• ":
        "Импорт отменён: некоторые значения нельзя преобразовать в выбранный тип.\n\n• ",
    "\n\nPer quelle colonne scegli il tipo «Testo», oppure attiva «Valori non validi → NULL».":
        "\n\nВыберите для этих столбцов тип «Текст» или включите «Непреобразуемые значения → NULL».",
    "Testo (string)": "Текст (string)",
    "Intero (int64)": "Целое число (int64)",
    "Intero (int32)": "Целое число (int32)",
    "Intero (int16)": "Целое число (int16)",
    "Intero (int8)": "Целое число (int8)",
    "Numero (double / float64)": "Число (double / float64)",
    "Numero (float / float32)": "Число (float / float32)",
    "Decimale esatto (decimal128)": "Точное десятичное (decimal128)",
    "Booleano (bool)": "Логический (bool)",
    "Data (date32)": "Дата (date32)",
    "Data e ora (timestamp[us])": "Дата и время (timestamp[us])",
    "Data e ora UTC (timestamp[us, UTC])": "Дата и время UTC (timestamp[us, UTC])",
    "Data e ora (timestamp[ns])": "Дата и время (timestamp[ns])",
    "Data e ora (timestamp[ms])": "Дата и время (timestamp[ms])",
    "Ora (time64[us])": "Время (time64[us])",
    "Binario (binary)": "Двоичные данные (binary)",
    "Lista di testi (list<string>)": "Список текстов (list<string>)",
    "Lista di interi (list<int64>)": "Список целых чисел (list<int64>)",
    "cifre ": "цифр: ",
    "decimali ": "после запятой: ",
    "NULL (nessun valore)": "NULL (нет значения)",
    "Tipo: <code>{0}</code> — {1}": "Тип: <code>{0}</code> — {1}",
    "Obbligatoria (NOT NULL)": "Обязательный (NOT NULL)",
    "Ammette NULL": "Допускает NULL",
    "<i>Colonna nuova</i>": "<i>Новый столбец</i>",
    "<i>● modificata, non ancora salvata</i>": "<i>● изменён, ещё не сохранён</i>",
    "Riga {0} del file originale": "Строка {0} исходного файла",
    "Riga aggiunta": "Добавленная строка",
    "Modifica «{0}»": "Изменить «{0}»",
    "Formato: {0}": "Формат: {0}",
    "Ctrl+Invio": "Ctrl+Enter",
    "Imposta NULL": "Установить NULL",
    "Formatta JSON": "Форматировать JSON",
    "JSON non valido: {0}": "Недопустимый JSON: {0}",
    "Aggiungi colonna": "Добавить столбец",
    "vuoto = NULL": "пусто = NULL",
    "Nome:": "Имя:",
    "Tipo:": "Тип:",
    "Valore iniziale:": "Начальное значение:",
    "Una colonna obbligatoria (NOT NULL) richiede un valore iniziale per le righe esistenti.":
        "Для обязательного столбца (NOT NULL) нужно начальное значение для существующих строк.",
    "Trova e sostituisci": "Найти и заменить",
    "Maiuscole/minuscole": "Учитывать регистр",
    "Solo colonna corrente": "Только текущий столбец",
    "Trova:": "Найти:",
    "Sostituisci con:": "Заменить на:",
    "Trova successivo": "Найти далее",
    "Precedente": "Предыдущее",
    "Sostituisci tutto": "Заменить все",
    "Solo colonne di testo, solo righe visibili (rispetta il filtro)":
        "Только текстовые столбцы и видимые строки (с учётом фильтра)",
    "Questo file contiene conversazioni ed embedding: vuoi cercare i problemi?":
        "В этом файле есть диалоги и эмбеддинги: проверить на проблемы?",
    "Questo file contiene conversazioni: vuoi cercare i problemi?":
        "В этом файле есть диалоги: проверить на проблемы?",
    "Questo file contiene embedding: vuoi cercare i problemi?":
        "В этом файле есть эмбеддинги: проверить на проблемы?",
    "Controlla adesso": "Проверить сейчас",
    "Non mostrare più": "Больше не показывать",
    "Avviso all'apertura di file con conversazioni o embedding":
        "Уведомление при открытии файлов с диалогами или эмбеддингами",
    "Propone il controllo quando apri uno di questi file":
        "Предлагает проверку, когда вы открываете такой файл",
    "Avviso attivo.": "Уведомление включено.",
    "Avviso disattivato: si riattiva dalla scheda Controlli, con «{0}».":
        "Уведомление отключено: включить его снова можно на вкладке «Проверки», кнопка «{0}».",
    "Chiudi": "Закрыть",
    "Nessun risultato": "Ничего не найдено",
    "Risultato {0} di {1}": "Результат {0} из {1}",
    "  (ricominciato dall'inizio)": "  (поиск продолжен с начала)",
    "  (ricominciato dalla fine)": "  (поиск продолжен с конца)",
    "Nessuna occorrenza nelle colonne di testo": "В текстовых столбцах совпадений нет",
    "Sostituisci «{0}»": "Заменить «{0}»",
    "Sostituite {0} celle (Ctrl+Z per annullare)": "Заменено ячеек: {0} (Ctrl+Z — отменить)",
    "Informazioni sul file": "Сведения о файле",
    "Stato:": "Состояние:",
    "File nuovo, non ancora salvato": "Новый файл, ещё не сохранён",
    "Percorso:": "Путь:",
    "Dimensione:": "Размер:",
    "byte": "байт",
    "{0} (non compresso ≈ {1})": "{0} (без сжатия ≈ {1})",
    "Righe:": "Строки:",
    "Colonne:": "Столбцы:",
    "{0} (prima: {1} righe)": "{0} (строк в первой: {1})",
    "Compressione:": "Сжатие:",
    "Versione formato:": "Версия формата:",
    "Creato da:": "Создан в:",
    "Timestamp INT96:": "Метки времени INT96:",
    "sì (mantenuti al salvataggio)": "да (сохраняются при записи)",
    "sì": "да",
    "no": "нет",
    "Righe in memoria:": "Строки в памяти:",
    "{0} (visibili {1})": "{0} (видимых: {1})",
    "Generale": "Общие",
    "Nome": "Имя",
    "Tipo": "Тип",
    "Nessun metadato chiave/valore.": "Метаданных «ключ/значение» нет.",
    "Metadati": "Метаданные",
    "chiave": "ключ",
    "valore": "значение",
    "UTF-8 con BOM": "UTF-8 с BOM",
    "Windows cirillico (cp1251)": "Windows, кириллица (cp1251)",
    "UTF-16 (Excel «Testo Unicode»)": "UTF-16 (Excel, «Текст Юникод»)",
    "Virgola  ,": "Запятая  ,",
    "Punto e virgola  ;": "Точка с запятой  ;",
    "Tabulazione": "Табуляция",
    "Barra verticale  |": "Вертикальная черта  |",
    "Importa CSV — {0}": "Импорт CSV — {0}",
    "<b>{0}</b> · {1} · formato rilevato automaticamente, puoi correggerlo qui sotto":
        "<b>{0}</b> · {1} · формат определён автоматически, его можно исправить ниже",
    "Punto  (1234.56)": "Точка  (1234.56)",
    "Virgola  (1.234,56)": "Запятая  (1 234,56 или 1.234,56)",
    "La prima riga contiene i nomi delle colonne": "Первая строка содержит имена столбцов",
    "Celle vuote nelle colonne di testo → NULL": "Пустые ячейки в текстовых столбцах → NULL",
    "Valori non convertibili → NULL (altrimenti l'importazione si ferma e indica le righe)":
        "Непреобразуемые значения → NULL (иначе импорт остановится и укажет строки)",
    "Codifica:": "Кодировка:",
    "Separatore:": "Разделитель:",
    "Decimali:": "Десятичный знак:",
    "Date:": "Даты:",
    "Giorno/mese/anno": "День/месяц/год",
    "Mese/giorno/anno": "Месяц/день/год",
    "Non so: rifiuta le date ambigue": "Не знаю: отклонять неоднозначные даты",
    "Rifiuta le date ambigue": "Отклонять неоднозначные даты",
    "Destinazione:": "Назначение:",
    "Nuovo file": "Новый файл",
    "Aggiungi le righe in fondo al file aperto": "Добавить строки в конец открытого файла",
    " ({0} righe)": " (строк: {0})",
    "Importa": "Импорт",
    "Impossibile leggere il file con queste impostazioni: {0}": "Не удалось прочитать файл с этими параметрами: {0}",
    "Colonna nel CSV": "Столбец в CSV",
    "Colonna di destinazione": "Столбец назначения",
    "Nome nel Parquet": "Имя в Parquet",
    "Esempi": "Примеры",
    "(ignora)": "(пропустить)",
    "Anteprima su {0} righe": "Предварительный просмотр, строк: {0}",
    " (il file è più lungo: i tipi sono dedotti da queste)": " (файл длиннее: типы определены по этим строкам)",
    ". Durante l'importazione ogni valore viene comunque verificato.":
        ". При импорте всё равно проверяется каждое значение.",
    " La riga iniziale «sep=» di Excel è stata riconosciuta e saltata.":
        " Начальная строка «sep=» из Excel распознана и пропущена.",
    " I valori vengono convertiti nel tipo della colonna di destinazione; le colonne del file senza "
    "corrispondenza restano NULL.":
        " Значения преобразуются в тип столбца назначения; столбцы открытого файла без соответствия остаются "
        "NULL.",
    " Codifica incerta: se negli esempi i testi sono illeggibili, cambia «Codifica».":
        " Кодировка определена неточно: если тексты в примерах нечитаемы, измените «Кодировку».",
    " Alcune date sono ambigue: scegli l'ordine in «Date» per importarle come date.":
        " Некоторые даты неоднозначны: выберите порядок в поле «Даты», чтобы импортировать их как даты.",
    "La colonna «{0}» è assegnata a due colonne del CSV.": "Столбец «{0}» назначен двум столбцам CSV.",
    "Colonne obbligatorie (NOT NULL) senza corrispondenza nel CSV: ":
        "Обязательные столбцы (NOT NULL) без соответствия в CSV: ",
    "La colonna {0} non ha un nome.": "У столбца {0} нет имени.",
    "Nome di colonna ripetuto: «{0}».": "Имя столбца повторяется: «{0}».",
    "Filtro:": "Фильтр:",
    "valore…  (Invio per filtrare)": "значение…  (Enter — применить)",
    "Distingui maiuscole/minuscole": "Учитывать регистр",
    "Filtra": "Фильтровать",
    "Rimuovi filtro": "Снять фильтр",
    "Tutte le colonne": "Все столбцы",
    "&Nuovo": "Созд&ать",
    "Crea un nuovo file Parquet": "Создать новый файл Parquet",
    "&Apri…": "&Открыть…",
    "Apri un file Parquet": "Открыть файл Parquet",
    "&Importa CSV…": "&Импорт CSV…",
    "Importa un CSV come nuovo file o in fondo a quello aperto":
        "Импортировать CSV как новый файл или в конец открытого",
    "&Salva": "&Сохранить",
    "Salva (con copia .bak dell'originale)": "Сохранить (с копией оригинала .bak)",
    "Salva &con nome…": "Сохранить &как…",
    "Salva in un altro file": "Сохранить в другой файл",
    "&Esporta vista in CSV…": "&Экспорт видимых строк в CSV…",
    "Esporta righe visibili in CSV": "Экспортировать видимые строки в CSV",
    "&Informazioni sul file…": "Сведения о &файле…",
    "Schema, compressione, metadati": "Схема, сжатие, метаданные",
    "E&sci": "В&ыход",
    "&Annulla": "&Отменить",
    "&Ripeti": "&Повторить",
    "&Copia": "&Копировать",
    "Copia le celle (incollabili in Excel)": "Копировать ячейки (можно вставить в Excel)",
    "Copia con &intestazioni": "Копировать с &заголовками",
    "I&ncolla": "&Вставить",
    "Incolla da Excel o da altre celle": "Вставить из Excel или из других ячеек",
    "Imposta &NULL": "Установить &NULL",
    "Svuota le celle selezionate (NULL)": "Очистить выделенные ячейки (NULL)",
    "Modifica in &finestra…": "Изменить в окн&е…",
    "&Trova e sostituisci…": "&Найти и заменить…",
    "Cerca in tutte le colonne": "Искать во всех столбцах",
    "Trova precedente": "Найти предыдущее",
    "&Vai alla riga…": "Перейти к &строке…",
    "Inserisci riga &sotto": "Вставить строку с&низу",
    "Inserisce righe vuote sotto la selezione": "Вставляет пустые строки под выделением",
    "Inserisci riga s&opra": "Вставить строку с&верху",
    "&Duplica righe": "&Дублировать строки",
    "Duplica le righe selezionate": "Дублировать выделенные строки",
    "&Elimina righe": "&Удалить строки",
    "Elimina le righe selezionate": "Удалить выделенные строки",
    "Applica l'&ordinamento ai dati": "&Применить сортировку к данным",
    "Salva le righe nell'ordine attualmente visualizzato": "Сохранить строки в том порядке, в котором они показаны",
    "&Aggiungi colonna…": "&Добавить столбец…",
    "Aggiunge una colonna": "Добавляет столбец",
    "&Rinomina colonna…": "&Переименовать столбец…",
    "Cambia &tipo colonna…": "Изменить &тип столбца…",
    "&Elimina colonna": "&Удалить столбец",
    "&Profilo colonna…": "П&рофиль столбца…",
    "Valori distinti, minimo, massimo, più frequenti": "Различные значения, минимум, максимум, самые частые",
    "Seleziona colonna": "Выделить столбец",
    "Seleziona riga": "Выделить строку",
    "Adatta &larghezza colonne": "Подобрать &ширину столбцов",
    "&Filtro…": "&Фильтр…",
    "&Rimuovi filtro e ordinamento": "&Снять фильтр и сортировку",
    "Crea copia &.bak al salvataggio": "Создавать копию .&bak при сохранении",
    "&Scorciatoie da tastiera": "&Сочетания клавиш",
    "&Informazioni su ": "&О программе ",
    "Come il file originale": "Как в исходном файле",
    "nessuna": "нет",
    "File &recenti": "&Последние файлы",
    "Compressione al salvataggio": "Сжатие при сохранении",
    "&File": "&Файл",
    "&Modifica": "&Правка",
    "&Righe": "&Строки",
    "&Colonne": "С&толбцы",
    "&Vista": "&Вид",
    "&Aiuto": "Спр&авка",
    "Verifica &aggiornamenti…": "Проверить о&бновления…",
    "Impossibile aprire la pagina degli aggiornamenti:\n{0}": "Не удалось открыть страницу обновлений:\n{0}",
    "Principale": "Главная",
    "Annulla: {0} (Ctrl+Z)": "Отменить: {0} (Ctrl+Z)",
    "Annulla (Ctrl+Z)": "Отменить (Ctrl+Z)",
    "Ripeti: {0} (Ctrl+Y)": "Повторить: {0} (Ctrl+Y)",
    "Ripeti (Ctrl+Y)": "Повторить (Ctrl+Y)",
    "&Ordine delle date": "&Порядок дат",
    "Automatica (come il sistema)": "Автоматически (как в системе)",
    "Il file è in sola lettura: cambiane i permessi o usa «Salva con nome».":
        "Файл доступен только для чтения: измените его разрешения или используйте «Сохранить как».",
    "&Menu delle applicazioni…":
        "&Меню приложений…",
    "Aggiunge Parquet Edit al menu delle applicazioni, oppure lo toglie":
        "Добавляет Parquet Edit в меню приложений или убирает его",
    "Aggiunta al menu delle applicazioni…":
        "Добавление в меню приложений…",
    "Rimozione dal menu delle applicazioni…":
        "Удаление из меню приложений…",
    "Parquet Edit è già nel menu delle applicazioni. Vuoi toglierlo?\n\nIl file AppImage e i tuoi dati "
        "restano dove sono.":
        "Parquet Edit уже есть в меню приложений. Убрать его?\n\nФайл AppImage и ваши данные останутся на "
        "месте.",
    "Togli dal menu":
        "Убрать из меню",
    "Parquet Edit è nel menu delle applicazioni e apre i file .parquet con un doppio clic.\n\nSe "
        "sposti o rinomini il file AppImage, aprilo una volta dalla nuova posizione: la voce si aggiorna "
        "da sola.":
        "Parquet Edit добавлен в меню приложений и открывает файлы .parquet двойным щелчком.\n\nЕсли вы "
        "переместите или переименуете файл AppImage, откройте его один раз из нового места: пункт "
        "обновится сам.",
    "Voce rimossa dal menu delle applicazioni.": "Пункт удалён из меню приложений.",
    "La nuova lingua sarà attiva al prossimo avvio.": "Новый язык будет применён при следующем запуске.",
    "Ordine delle date: {0}": "Порядок дат: {0}",
    " (non salvato)": " (не сохранено)",
    "Senza titolo": "Без имени",
    "Righe: <b>{0}</b>": "Строки: <b>{0}</b>",
    " di {0} <span style='color:#b26a00'>(filtrate)</span>": " из {0} <span style='color:#b26a00'>(фильтр)</span>",
    " · Colonne: {0}": " · Столбцы: {0}",
    " · Ordinate per «{0}» ({1})": " · Сортировка: «{0}» ({1})",
    "decrescente": "по убыванию",
    "crescente": "по возрастанию",
    "Impossibile leggere «{0}» come file Parquet.\n\n{1}": "Не удалось прочитать «{0}» как файл Parquet.\n\n{1}",
    "Il file occupa circa {0} in memoria; ne sono disponibili {1}.\nL'apertura potrebbe rallentare molto "
    "il PC. Continuare?":
        "Файл занимает в памяти около {0}; доступно {1}.\nОткрытие может сильно замедлить компьютер. "
        "Продолжить?",
    "Apertura di {0}…": "Открытие {0}…",
    "Aperto: {0} righe, {1} colonne, {2}": "Открыто. Строк: {0}, столбцов: {1}, {2}",
    "Importa CSV": "Импорт CSV",
    "CSV e testo delimitato (*.csv *.tsv *.txt *.tab);;Tutti i file (*)":
        "CSV и текст с разделителями (*.csv *.tsv *.txt *.tab);;Все файлы (*)",
    "Impossibile leggere «{0}» come CSV.\n\n{1}": "Не удалось прочитать «{0}» как CSV.\n\n{1}",
    "Importazione di {0}…": "Импорт {0}…",
    "Importa {0} righe da {1}": "Импорт строк: {0} (из {1})",
    "Importate {0} righe e {1} colonne da {2}": "Импортировано строк: {0}, столбцов: {1} (из {2})",
    ". Salva (Ctrl+S) per creare il file Parquet": ". Сохраните (Ctrl+S), чтобы создать файл Parquet",
    "(nessuno)": "(нет)",
    "dati.parquet": "данные.parquet",
    "dati.csv": "данные.csv",
    "Salva con nome": "Сохранить как",
    "Salvataggio di {0}…": "Сохранение {0}…",
    "Salvato: {0} righe, {1}, compressione {2}": "Сохранено. Строк: {0}, {1}, сжатие: {2}",
    "Salvare le modifiche a «{0}»?": "Сохранить изменения в «{0}»?",
    "CSV standard, virgola, UTF-8 (*.csv)": "Стандартный CSV, запятая, UTF-8 (*.csv)",
    "CSV per Excel italiano, punto e virgola (*.csv)": "CSV для Excel, точка с запятой, десятичная запятая (*.csv)",
    "Esporta vista in CSV": "Экспорт видимых строк в CSV",
    "Esportazione CSV…": "Экспорт CSV…",
    "Esportate {0} righe in {1}": "Экспортировано строк: {0} (в {1})",
    "Celle: {0}": "Ячейки: {0}",
    "Somma: {0}": "Сумма: {0}",
    "Media: {0}": "Среднее: {0}",
    "Min: {0}": "Мин.: {0}",
    "Max: {0}": "Макс.: {0}",
    "Copiare {0} celle? L'operazione può richiedere tempo.":
        "Копировать ячейки ({0})? Это может занять некоторое время.",
    "Copiate {0} celle": "Скопировано ячеек: {0}",
    "«{0}»: {1}": "«{0}»: {1}",
    "Incolla": "Вставить",
    "Ignorate {0} colonne in eccesso": "Лишних столбцов пропущено: {0}",
    "I dati incollati superano la fine della tabella.\nAggiungere {0} righe in fondo?":
        "Вставляемые данные выходят за конец таблицы.\nДобавить строки в конец (количество: {0})?",
    "Riga {0}, «{1}»: {2}": "Строка {0}, «{1}»: {2}",
    "Incolla annullato, alcuni valori non sono validi:\n\n": "Вставка отменена, некоторые значения недопустимы:\n\n",
    "Incollate {0} celle": "Вставлено ячеек: {0}",
    "Colonne obbligatorie (NOT NULL) non svuotate: {0}": "Обязательные столбцы (NOT NULL) не очищены: {0}",
    "Inserisci righe": "Вставить строки",
    "Duplica {0} righe": "Дублировать строки ({0})",
    "Duplicate {0} righe": "Продублировано строк: {0}",
    "Elimina {0} righe": "Удалить строки ({0})",
    "Eliminate {0} righe (Ctrl+Z per annullare)": "Удалено строк: {0} (Ctrl+Z — отменить)",
    "Nessun ordinamento attivo: clicca un'intestazione di colonna per ordinare.":
        "Сортировка не задана: щёлкните заголовок столбца, чтобы отсортировать.",
    "Applica ordinamento": "Применить сортировку",
    "Le righe verranno salvate nell'ordine visualizzato.": "Строки будут сохранены в показанном порядке.",
    "Vai alla riga": "Перейти к строке",
    "Riga (1 – {0}):": "Строка (1 – {0}):",
    "Aggiungi colonna «{0}»": "Добавить столбец «{0}»",
    "Rinomina colonna": "Переименовать столбец",
    "Nuovo nome per «{0}»:": "Новое имя для «{0}»:",
    "Rinomina «{0}»": "Переименовать «{0}»",
    "Cambia tipo di «{0}»": "Изменить тип «{0}»",
    "Tipo attuale:": "Текущий тип:",
    "Nuovo tipo:": "Новый тип:",
    "I valori vengono convertiti senza perdita di dati; se qualche valore non è convertibile l'operazione "
    "viene annullata e ti mostro quali righe correggere.\nDal testo sono accettati anche formati come "
    "31/12/2024 e 3,14.":
        "Значения преобразуются без потери данных; если какое-то значение нельзя преобразовать, операция "
        "отменяется и показываются строки, которые нужно исправить.\nИз текста принимаются также форматы вида "
        "31.12.2024 и 3,14.",
    "Cambia tipo «{0}» in {1}": "Изменить тип «{0}» на {1}",
    "«{0}» ora è {1}": "Тип «{0}» теперь {1}",
    "Un file Parquet deve avere almeno una colonna.": "В файле Parquet должен быть хотя бы один столбец.",
    "Elimina colonna «{0}»": "Удалить столбец «{0}»",
    "Colonna «{0}» eliminata (Ctrl+Z per annullare)": "Столбец «{0}» удалён (Ctrl+Z — отменить)",
    "Sposta «{0}»": "Переместить «{0}»",
    "<h4>Valori più frequenti</h4><table cellspacing='0' cellpadding='3'>":
        "<h4>Самые частые значения</h4><table cellspacing='0' cellpadding='3'>",
    "Profilo di «{0}»": "Профиль «{0}»",
    "{0} righe corrispondono al filtro": "Строк, соответствующих фильтру: {0}",
    "Ordina crescente ↑": "Сортировать по возрастанию ↑",
    "Ordina decrescente ↓": "Сортировать по убыванию ↓",
    "Rimuovi ordinamento": "Снять сортировку",
    "Filtra su questa colonna…": "Фильтр по этому столбцу…",
    "Inserisci colonna a sinistra…": "Вставить столбец слева…",
    "Inserisci colonna a destra…": "Вставить столбец справа…",
    "Sposta a sinistra": "Переместить влево",
    "Sposta a destra": "Переместить вправо",
    "Filtra per questo valore": "Фильтр по этому значению",
    "Escludi questo valore": "Исключить это значение",
    "Importa CSV (nuovo file o righe in fondo al file aperto)":
        "Импорт CSV (новый файл или строки в конец открытого файла)",
    "Doppio clic, F2 o digitare": "Двойной щелчок, F2 или ввод текста",
    "Modifica la cella (Invio conferma e scende, Esc annulla)":
        "Изменить ячейку (Enter — подтвердить и перейти вниз, Esc — отменить)",
    "Modifica in finestra (testi lunghi, JSON)": "Изменить в окне (длинные тексты, JSON)",
    "Canc": "Del",
    "Imposta NULL nelle celle selezionate": "Установить NULL в выделенных ячейках",
    "Copia / copia con intestazioni / incolla (compatibile Excel)":
        "Копировать / копировать с заголовками / вставить (совместимо с Excel)",
    "Annulla / Ripeti (illimitato fino a 150 passi, anche dopo il salvataggio)":
        "Отменить / Повторить (до 150 шагов, даже после сохранения)",
    "Ctrl++ o Ins / Ctrl+Maiusc+Ins": "Ctrl++ или Ins / Ctrl+Shift+Ins",
    "Inserisci righe sotto / sopra": "Вставить строки снизу / сверху",
    "Duplica righe": "Дублировать строки",
    "Ctrl+- o Ctrl+Canc": "Ctrl+- или Ctrl+Del",
    "Elimina righe": "Удалить строки",
    "Clic sull'intestazione": "Щелчок по заголовку",
    "Ordina (crescente → decrescente → nessuno)": "Сортировка (по возрастанию → по убыванию → нет)",
    "Trascina l'intestazione": "Перетащить заголовок",
    "Sposta la colonna": "Переместить столбец",
    "Filtro / rimuovi filtro e ordinamento": "Фильтр / снять фильтр и сортировку",
    "Trova e sostituisci, successivo, precedente": "Найти и заменить, далее, предыдущее",
    "Profilo della colonna": "Профиль столбца",
    "Informazioni sul file (schema, compressione, metadati)": "Сведения о файле (схема, сжатие, метаданные)",
    "Ctrl+Spazio / Maiusc+Spazio": "Ctrl+Пробел / Shift+Пробел",
    "Seleziona colonna / riga": "Выделить столбец / строку",
    "<p style='color:gray'>Colori: <span style='background:#ffd36b'>&nbsp;giallo&nbsp;</span> cella "
    "modificata non salvata, <span style='background:#9fd8a6'>&nbsp;verde&nbsp;</span> riga nuova, "
    "<i>NULL</i> in grigio corsivo. ● sull'intestazione: colonna modificata.</p>":
        "<p style='color:gray'>Цвета: <span style='background:#ffd36b'>&nbsp;жёлтый&nbsp;</span> — ячейка "
        "изменена и не сохранена, <span style='background:#9fd8a6'>&nbsp;зелёный&nbsp;</span> — новая строка, "
        "<i>NULL</i> — серым курсивом. ● в заголовке: столбец изменён.</p>",
    "Scorciatoie da tastiera": "Сочетания клавиш",
    "<h3>{0} {1}</h3><p>Editor di file Apache Parquet, con importazione CSV.</p><p>Autore: "
    "<b>{2}</b><br>Sito professionale: <a href='{3}'>Tangram.page</a></p><p>Apache Arrow {4} · Qt "
    "(PySide6), licenza LGPLv3</p><p>Il file viene riscritto per intero a ogni salvataggio, in modo "
    "atomico: prima un file temporaneo verificato, poi la sostituzione.</p>":
        "<h3>{0} {1}</h3><p>Редактор файлов Apache Parquet с импортом CSV.</p><p>Автор: "
        "<b>{2}</b><br>Профессиональный сайт: <a href='{3}'>Tangram.page</a></p><p>Apache Arrow {4} · Qt "
        "(PySide6), лицензия LGPLv3</p><p>При каждом сохранении файл перезаписывается целиком и атомарно: "
        "сначала создаётся и проверяется временный файл, затем он заменяет исходный.</p>",
    "Si è verificato un errore imprevisto:\n{0}\n\nI dati in memoria non sono stati persi: se possibile "
    "salva con nome in un nuovo file.":
        "Произошла непредвиденная ошибка:\n{0}\n\nДанные в памяти не потеряны: если возможно, сохраните их под "
        "другим именем в новый файл.",
    "Il file è cambiato durante la lettura: un altro programma lo sta scrivendo. Riprova.":
        "Файл изменился во время чтения: его записывает другая программа. Повторите попытку.",
    "Il file è stato modificato da un altro programma dopo l'apertura. Non è stato sovrascritto.":
        "После открытия файл был изменён другой программой. Он не перезаписан.",
    "Questa cartella è una tabella {0}: scrivere qui un file può danneggiarla. Scegli un'altra cartella.":
        "Эта папка — таблица {0}: запись файла сюда может её повредить. Выберите другую папку.",
    "Il file fa parte di una tabella {0} ed è aperto in sola lettura. Usa «Modifica una copia».":
        "Файл входит в таблицу {0} и открыт только для чтения. Используйте «Изменить копию».",
    "<b>Sola lettura.</b> Questo file fa parte di una tabella {0}: modificarlo qui può danneggiarla. Per "
    "cambiare i dati usa il motore della tabella.":
        "<b>Только чтение.</b> Этот файл входит в таблицу {0}: его изменение здесь может повредить таблицу. "
        "Чтобы изменить данные, используйте средства самой таблицы.",
    "Modifica una copia": "Изменить копию",
    "-copia": "-копия",
    "Ora modifichi una copia: al salvataggio scegli una cartella fuori dalla tabella.":
        "Теперь вы изменяете копию: при сохранении выберите папку вне таблицы.",
    "Attenzione: «{0}» è stato modificato da un altro programma.": "Внимание: «{0}» изменён другой программой.",
    "«{0}» è stato modificato da un altro programma. Ricaricarlo?":
        "«{0}» изменён другой программой. Загрузить его заново?",
    "«{0}» è stato modificato da un altro programma dopo l'apertura.\n\nSe sovrascrivi, le sue modifiche "
    "vengono sostituite dalle tue.":
        "После открытия «{0}» был изменён другой программой.\n\nЕсли вы перезапишете файл, её изменения будут "
        "заменены вашими.",
    " Una copia resta in .external.bak.": " Копия его версии останется в .external.bak.",
    " · versione iniziale in .bak": " · исходная версия в .bak",
    "Salva con nome…": "Сохранить как…",
    "Sovrascrivi": "Перезаписать",
    "&Recupero dopo un'interruzione": "&Восстановление после сбоя",
    "L'app si è chiusa senza salvare le modifiche a «{0}».\nUltima copia: {1}, {2} righe.":
        "Приложение закрылось, не сохранив изменения в «{0}».\nПоследняя копия: {1}, строк: {2}.",
    "Recupera": "Восстановить",
    "Elimina la copia": "Удалить копию",
    "Recupero di {0}…": "Восстановление {0}…",
    "Modifiche recuperate. Salva per conservarle.": "Изменения восстановлены. Сохраните файл, чтобы не потерять их.",
    "Colonna c&hiave": "&Ключевой столбец",
    "Blocca NULL e duplicati nella colonna corrente": "Не допускать NULL и повторов в текущем столбце",
    "Colonna chiave: niente NULL né duplicati": "Ключевой столбец: без NULL и повторов",
    "Colonna chiave «{0}»: {1}.": "Ключевой столбец «{0}»: {1}.",
    "{0} valori NULL (righe {1}{2})": "значений NULL: {0} (строки {1}{2})",
    "«{0}» ripetuto {1} volte (righe {2}{3})": "«{0}» — вхождений: {1} (строки {2}{3})",
    "... e altri {0} valori ripetuti": "... и ещё повторяющихся значений: {0}",
    "Modifica annullata: «{0}» è la colonna chiave e non ammette NULL o duplicati.\n\n• ":
        "Изменение отменено: «{0}» — ключевой столбец, он не допускает NULL и повторов.\n\n• ",
    "«{0}» non può essere la chiave:\n\n• ": "«{0}» не может быть ключом:\n\n• ",
    "«{0}» è la colonna chiave: NULL e duplicati verranno rifiutati":
        "«{0}» — ключевой столбец: NULL и повторы будут отклоняться",
    "«{0}» non è più la colonna chiave": "«{0}» больше не ключевой столбец",
    "Una struttura o una lista non può essere una chiave.": "Структура или список не могут быть ключом.",
    "La colonna chiave «{0}» ora contiene NULL o duplicati: controllo disattivato.":
        "Ключевой столбец «{0}» теперь содержит NULL или повторы: проверка отключена.",
    "Importa &JSONL…": "Импорт &JSONL…",
    "Importa JSONL": "Импорт JSONL",
    "Importa un file con un oggetto JSON per riga": "Импортировать файл, где в каждой строке один объект JSON",
    "Esporta vista in J&SONL…": "Экспорт видимых строк в J&SONL…",
    "Esporta vista in JSONL": "Экспорт видимых строк в JSONL",
    "Esporta le righe visibili, un oggetto JSON per riga":
        "Экспортировать видимые строки, по одному объекту JSON в строке",
    "Esportazione JSONL…": "Экспорт JSONL…",
    "JSONL (*.jsonl *.ndjson *.json);;Tutti i file (*)": "JSONL (*.jsonl *.ndjson *.json);;Все файлы (*)",
    "dati.jsonl": "данные.jsonl",
    "Dove vuoi importare «{0}»?": "Куда импортировать «{0}»?",
    "Importa le altre righe": "Импортировать остальные строки",
    "Il file è in UTF-16: i file JSONL devono essere in UTF-8.":
        "Файл в кодировке UTF-16: файлы JSONL должны быть в UTF-8.",
    "Il file non contiene righe da importare.": "В файле нет строк для импорта.",
    "non è un oggetto JSON {...}": "не является объектом JSON {...}",
    "  riga {0}: {1}": "  строка {0}: {1}",
    "{0} righe non sono oggetti JSON validi:\n{1}":
        "Строк, которые не являются допустимыми объектами JSON: {0}\n{1}",
    "{0} righe non valide saltate.": "Пропущено недопустимых строк: {0}.",
    "Colonne con tipi misti o senza un tipo Parquet, importate come testo JSON: {0}.":
        "Столбцы со смешанными типами или без типа Parquet, импортированные как текст JSON: {0}.",
    "Campi senza una colonna corrispondente, ignorati: {0}.": "Поля без соответствующего столбца, пропущены: {0}.",
    "Nessun campo del file corrisponde a una colonna aperta.":
        "Ни одно поле файла не соответствует открытым столбцам.",
    "Colonne obbligatorie (NOT NULL) assenti nel file: {0}":
        "Обязательные столбцы (NOT NULL), которых нет в файле: {0}",
    "riga {0}, «{1}»: valore mancante in colonna obbligatoria":
        "строка {0}, «{1}»: нет значения в обязательном столбце",
    "riga {0}, «{1}»: {2}": "строка {0}, «{1}»: {2}",
    "Importazione annullata: alcuni valori non sono convertibili nel tipo della colonna.\n\n• ":
        "Импорт отменён: некоторые значения нельзя преобразовать в тип столбца.\n\n• ",
    " · {0} valori NaN o infiniti scritti come null": " · значений NaN или бесконечности, записанных как null: {0}",
    "Lettura": "Чтение",
    "Pannello di &lettura": "Панель &чтения",
    "Mostra per intero la cella o la riga corrente (F7)": "Показать текущую ячейку или строку целиком (F7)",
    "Pannello di lettura: cella o riga intera": "Панель чтения: ячейка или вся строка",
    "Cella": "Ячейка",
    "Riga intera": "Вся строка",
    "Modifica…": "Изменить…",
    "riga {0}": "строка {0}",
    "… (altri {0} caratteri)": "… (ещё символов: {0})",
    "{0} caratteri": "символов: {0}",
    "{0} caratteri · {1} parole · {2} righe": "символов: {0} · слов: {1} · строк: {2}",
    "conversazione · {0} messaggi · {1} caratteri": "диалог · сообщений: {0} · символов: {1}",
    "vettore · {0} valori": "вектор · значений: {0}",
    "Valori": "Значения",
    "Norma": "Норма",
    "NULL, NaN o infiniti": "NULL, NaN или бесконечность",
    "Primi valori": "Первые значения",
    "Controllo del &dataset…": "Проверка &набора данных…",
    "Controllo del dataset": "Проверка набора данных",
    "Controllo del dataset…": "Проверка набора данных…",
    "Controllo del dataset: duplicati, vuoti, lunghezze": "Проверка набора данных: повторы, пустые значения, длина",
    "Righe duplicate, valori vuoti, lunghezze": "Повторяющиеся строки, пустые значения, длина",
    "Due righe sono duplicate se coincidono in tutte le colonne spuntate. Togli la spunta, per esempio, a "
    "un identificativo.":
        "Две строки считаются повторами, если совпадают во всех отмеченных столбцах. Снимите отметку, "
        "например, с идентификатора.",
    "Colonna": "Столбец",
    "Testi vuoti": "Пустые тексты",
    "Lunghezza (min / mediana / max)": "Длина (мин. / медиана / макс.)",
    "95% entro": "95 % не длиннее",
    "Ricalcola duplicati": "Пересчитать повторы",
    "Mostra righe duplicate": "Показать повторяющиеся строки",
    "Elimina duplicati (tieni la prima)": "Удалить повторы (оставить первое вхождение)",
    "Elimina duplicati": "Удалить повторы",
    "Mostra NULL e vuoti della colonna": "Показать NULL и пустые в столбце",
    "<b>{0}</b> righe. ": "Строк: <b>{0}</b>. ",
    "<b>1</b> è la ripetizione di un'altra.": "Повторяет другую строку: <b>1</b>.",
    "<b>{0}</b> sono ripetizioni di altre, in 1 gruppo.": "Повторяют другие строки: <b>{0}</b>, групп: 1.",
    "<b>{0}</b> sono ripetizioni di altre, in {1} gruppi.": "Повторяют другие строки: <b>{0}</b>, групп: {1}.",
    "Nessuna riga duplicata.": "Повторяющихся строк нет.",
    "righe duplicate": "повторяющиеся строки",
    "NULL o vuoti in «{0}»": "NULL или пустые в «{0}»",
    "{0} righe mostrate: {1}. «Rimuovi filtro» per tornare a tutte.":
        "Показано строк: {0} ({1}). Чтобы снова увидеть все, нажмите «Снять фильтр».",
    "Ordine dei ruoli": "Порядок ролей",
    "Messaggio vuoto": "Пустое сообщение",
    "Risposta mancante": "Нет ответа",
    "Chiamata a strumento": "Вызов инструмента",
    "Formato": "Формат",
    "Embedding anomalo": "Аномальный эмбеддинг",
    "Chiave o token": "Ключ или токен",
    "Dato personale": "Личные данные",
    "Presente anche in un altro file":
        "Есть и в другом файле",
    "Possibile email: {0}": "Возможный адрес почты: {0}",
    "Possibile telefono: {0}": "Возможный телефон: {0}",
    "Possibile codice fiscale: {0}": "Возможный итальянский налоговый код: {0}",
    "Possibile IBAN: {0}": "Возможный IBAN: {0}",
    "Possibile carta di pagamento: {0}": "Возможный номер банковской карты: {0}",
    "Possibile chiave privata": "Возможный закрытый ключ",
    "Possibile chiave {0}: {1}": "Возможный ключ {0}: {1}",
    "Conversazione vuota o NULL": "Диалог пуст или NULL",
    "Il contenuto non è una conversazione JSON valida": "Содержимое не является корректным диалогом JSON",
    "Il messaggio non ha un ruolo": "У сообщения нет роли",
    "Ruolo sconosciuto: «{0}»": "Неизвестная роль: «{0}»",
    "Il messaggio «{0}» è vuoto": "Сообщение «{0}» пустое",
    "«{0}» dopo l'inizio della conversazione": "«{0}» не в начале диалога",
    "Due messaggi «{0}» di seguito": "Два сообщения «{0}» подряд",
    "La conversazione inizia con «{0}» invece che con l'utente": "Диалог начинается с «{0}», а не с пользователя",
    "L'ultimo messaggio è «{0}»: manca la risposta finale": "Последнее сообщение — «{0}»: нет итогового ответа",
    "Chiamata a «{0}» senza risposta": "Вызов «{0}» без ответа",
    "Risposta di uno strumento senza una chiamata corrispondente": "Ответ инструмента без соответствующего вызова",
    "Chiamata senza il nome della funzione": "Вызов без имени функции",
    "Argomenti di «{0}» non validi: serve un oggetto JSON": "Недопустимые аргументы «{0}»: нужен объект JSON",
    "Identificativo di chiamata ripetuto: {0}": "Повторяющийся идентификатор вызова: {0}",
    "«{0}» non contiene conversazioni.": "В файле «{0}» нет диалогов.",
    "Conversazione identica alla riga {0} di «{1}»": "Диалог совпадает со строкой {0} файла «{1}»",
    "Stessa domanda della riga {0} di «{1}»": "Тот же вопрос, что в строке {0} файла «{1}»",
    "Dimensione {0} invece di {1}": "Размерность {0} вместо {1}",
    "Valori NULL, NaN o infiniti: {0}": "Значения NULL, NaN или бесконечность: {0}",
    "Norma zero: tutti i valori sono 0": "Нулевая норма: все значения равны 0",
    "Riga": "Строка",
    "Messaggio": "Сообщение",
    "Problema": "Проблема",
    "Dettaglio": "Подробности",
    "Riga nascosta dal filtro: selezionandola il filtro viene tolto":
        "Строка скрыта фильтром: при выборе фильтр будет снят",
    "Problemi in conversazioni ed embedding": "Проблемы в диалогах и эмбеддингах",
    "C&ontrolli": "Пров&ерки",
    "Prima apri un file.": "Сначала откройте файл.",
    "Serve solo per i file in sola lettura.": "Нужно только для файлов, открытых для чтения.",
    "Prima premi «{0}» nella scheda Controlli.": "Сначала нажмите «{0}» на вкладке «Проверки».",
    "Prima scegli un problema nell'elenco in basso.": "Сначала выберите проблему в списке внизу.",
    "Il file è in sola lettura: usa «Modifica una copia».": "Файл открыт только для чтения: используйте «Изменить копию».",
    "La conversazione è anche nell'altro file: si può eliminare la riga.":
        "Этот диалог есть и в другом файле: строку можно удалить.",
    "Nessun problema nell'elenco.": "В списке нет проблем.",
    "Nel file non ci sono conversazioni da confrontare.": "В файле нет диалогов для сравнения.",
    "[rimosso]": "[удалено]",
    "Perché è un problema:": "Почему это проблема:",
    "Come si corregge:": "Как исправить:",
    "Esempio:": "Пример:",
    "Cambia in {0}": "Изменить на {0}",
    "Sposta all'inizio": "Переместить в начало",
    "Sostituisci con {0}": "Заменить на {0}",
    "Tutti i problemi possibili, con spiegazione ed esempio": "Все возможные проблемы с объяснением и примером",
    "Guida ai problemi": "Справка по проблемам",
    "&Guida ai problemi…": "Справка по &проблемам…",
    "Correggi…": "Исправить…",
    "Ignora": "Игнорировать",
    "Nasconde la segnalazione fino al prossimo controllo": "Скрывает проблему до следующей проверки",
    "Elimina la riga": "Удалить строку",
    "Cerca doppioni in un altro file…":
        "Найти повторы в другом файле…",
    "Trova le conversazioni di questo file che ci sono anche in un altro: file di addestramento e file di test non devono averne in comune.\nPer i doppioni dentro questo file usa «{0}».":
        "Находит диалоги этого файла, которые есть и в другом: в обучающем и тестовом файлах не должно быть общих диалогов.\nДля повторов внутри этого файла есть «{0}».",
    "Ricontrolla tutto": "Проверить всё заново",
    "Tutti ({0})": "Все ({0})",
    "Problemi: {0}, in {1} righe su {2}.": "Проблем: {0}, строк с проблемами: {1} из {2}.",
    "Nessun problema trovato dai controlli.": "Проверки не нашли проблем.",
    "Nessun controllo eseguito.": "Проверка ещё не выполнялась.",
    "Ignorati: {0}.": "Игнорируется: {0}.",
    "Succede in {0} righe su {1}: forse il file è fatto così apposta. Compare una volta sola; «Ignora» vale per "
    "tutte.":
        "Встречается в строках: {0} из {1}. Возможно, файл так и задуман. Показывается один раз; "
        "«Игнорировать» действует на все.",
    "Confronto con «{0}».": "Сравнение с «{0}».",
    "I dati sono cambiati: premi «Ricontrolla tutto».": "Данные изменились: нажмите «Проверить всё заново».",
    "Aggiungi sotto": "Добавить ниже",
    "Elimina messaggio": "Удалить сообщение",
    "Sposta su": "Переместить вверх",
    "Sposta giù": "Переместить вниз",
    "Ruolo:": "Роль:",
    "Altri campi del messaggio (JSON):": "Другие поля сообщения (JSON):",
    "Contenuto in più parti: si modifica qui sotto come JSON.":
        "Содержимое из нескольких частей: измените его ниже как JSON.",
    "Scegli il ruolo del messaggio.": "Выберите роль сообщения.",
    "serve un oggetto JSON, per esempio {0}": "нужен объект JSON, например {0}",
    "Controllo di con&versazioni ed embedding…": "Проверка &диалогов и эмбеддингов…",
    "Ruoli, messaggi vuoti, risposte mancanti, chiavi, dati personali, embedding anomali":
        "Роли, пустые сообщения, пропущенные ответы, ключи, личные данные, аномальные эмбеддинги",
    "Problema successivo": "Следующая проблема",
    "Problema precedente": "Предыдущая проблема",
    "Problema successivo / precedente": "Следующая / предыдущая проблема",
    "Controllo di conversazioni ed embedding…": "Проверка диалогов и эмбеддингов…",
    "Controllo di conversazioni ed embedding: elenco dei problemi": "Проверка диалогов и эмбеддингов: список проблем",
    "Scegli il file in cui cercare i doppioni":
        "Выберите файл, в котором искать повторы",
    "Parquet e JSONL (*.parquet *.parq *.pq *.jsonl *.ndjson *.json);;Tutti i file (*)":
        "Parquet и JSONL (*.parquet *.parq *.pq *.jsonl *.ndjson *.json);;Все файлы (*)",
    "Lettura di {0}…": "Чтение {0}…",
    "Nessuna colonna contiene conversazioni o embedding.\n\nLe conversazioni hanno messaggi con i campi "
    "role e content (o text), oppure from e value, in una lista o come testo JSON. Gli embedding sono liste di "
    "almeno 16 numeri con la virgola.":
        "Ни один столбец не содержит диалогов или эмбеддингов.\n\nДиалоги состоят из сообщений с полями "
        "role и content (или text) либо from и value, в виде списка или текста JSON. Эмбеддинги — это списки не "
        "менее чем из 16 чисел с плавающей запятой.",
    "Filtro tolto per mostrare la riga {0}.": "Фильтр снят, чтобы показать строку {0}.",
    "Correggi la conversazione · riga {0}": "Исправить диалог · строка {0}",
    "Apri file Parquet, CSV o JSONL": "Открыть файл Parquet, CSV или JSONL",
    "Apri (Parquet, CSV, JSONL) / Salva / Salva con nome":
        "Открыть (Parquet, CSV, JSONL) / Сохранить / Сохранить как",
    "Tutti i formati (*.parquet *.parq *.pq *.csv *.tsv *.txt *.jsonl *.ndjson *.json);;File Parquet "
    "(*.parquet *.parq *.pq);;CSV (*.csv *.tsv *.txt);;JSONL (*.jsonl *.ndjson *.json);;Tutti i file (*)":
        "Все форматы (*.parquet *.parq *.pq *.csv *.tsv *.txt *.jsonl *.ndjson *.json);;Файлы Parquet "
        "(*.parquet *.parq *.pq);;CSV (*.csv *.tsv *.txt);;JSONL (*.jsonl *.ndjson *.json);;Все файлы (*)",
    "Row group:": "Группы строк:",
    "Schema": "Схема",
    "KB": "КБ",
    "MB": "МБ",
    "GB": "ГБ",
    "TB": "ТБ",
    # ---- JSONL come documento
    "Verifica fallita: il file originale non è stato toccato.":
        "Проверка не пройдена: исходный файл не изменён.",
    "Una riga JSONL deve essere un solo oggetto JSON {...}.":
        "Строка JSONL должна быть одним объектом JSON {...}.",
    "Le righe JSONL non valide non possono entrare in un file Parquet: correggile o eliminale.":
        "Недопустимые строки JSONL нельзя записать в файл Parquet: исправьте их или удалите.",
    "La riga non è un oggetto JSON valido: {0}":
        "Строка не является допустимым объектом JSON: {0}",
    "Riga non valida":
        "Недопустимая строка",
    "Riga non valida: doppio clic per correggerla":
        "Недопустимая строка: дважды щёлкните, чтобы исправить",
    "Righe non valide:":
        "Недопустимые строки:",
    "Righe non valide in questo file: {0}. Restano nel file come sono finché non le correggi o le elimini.":
        "Недопустимых строк в этом файле: {0}. Они остаются в файле как есть, пока вы их не исправите или не удалите.",
    "(riga intera)":
        "(вся строка)",
    "Togli la correzione proposta":
        "Убрать предложенное исправление",
    "la correzione è già qui sotto. Controllala e premi OK. Con Annulla non cambia niente.":
        "исправление уже внесено ниже. Проверьте его и нажмите OK. Кнопка «Отмена» оставит всё как было.",
    "Correzione tolta: la conversazione è di nuovo com'era. Correggila qui sotto.":
        "Исправление убрано: диалог снова такой, как был. Исправьте его ниже.",
    "La riga {0} non è valida: prima correggila per intero (doppio clic).":
        "Строка {0} недопустима: сначала исправьте её целиком (двойной щелчок).",
    " · {0} righe non valide lasciate come sono":
        " · недопустимых строк оставлено как есть: {0}",
    " · {0} righe non valide lasciate fuori":
        " · недопустимых строк пропущено: {0}",
    "Questa riga non è testo UTF-8: si può solo eliminare.":
        "Эта строка не является текстом UTF-8: её можно только удалить.",
    "Correggi la riga {0}":
        "Исправить строку {0}",
    "File Parquet (*.parquet)":
        "Файлы Parquet (*.parquet)",
    "Tutti i file (*)":
        "Все файлы (*)",
    "Questo file non viene da un JSONL: per crearne uno usa «{0}» nella scheda File.":
        "Этот файл открыт не из JSONL: чтобы создать JSONL, используйте «{0}» на вкладке «Файл».",
    "{0} righe non sono JSON valido e non possono entrare in un file Parquet.":
        "Строк с недопустимым JSON: {0}. Их нельзя записать в файл Parquet.",
    "Mostrale nell'elenco dei problemi":
        "Показать их в списке проблем",
    "Salva senza quelle righe":
        "Сохранить без этих строк",
    "Salvato: {0} righe, {1}":
        "Сохранено: строк {0}, {1}",
    # ---- errori JSON
    "manca una virgola o una parentesi di chiusura": "не хватает запятой или закрывающей скобки",
    "mancano i due punti dopo il nome di un campo": "нет двоеточия после имени поля",
    "serve il nome di un campo tra virgolette doppie": "нужно имя поля в двойных кавычках",
    "manca un valore": "не хватает значения",
    "virgolette aperte e mai chiuse": "кавычки открыты, но не закрыты",
    "c'è altro testo dopo la fine": "после конца есть лишний текст",
    "virgola di troppo prima della parentesi di chiusura": "лишняя запятая перед закрывающей скобкой",
    "a capo o tabulazione dentro un testo: si scrivono \\n e \\t": "перенос строки или табуляция внутри текста: пишите их как \\n и \\t",
    "barra rovesciata seguita da un carattere non ammesso": "после обратной косой черты стоит недопустимый символ",
    "codice \\u incompleto: servono quattro cifre esadecimali": "неполный код \\u: нужны четыре шестнадцатеричные цифры",
    "{0} (riga {1}, colonna {2})": "{0} (строка {1}, столбец {2})",
    "{0} (carattere {1})": "{0} (символ {1})",
    "non è testo UTF-8": "это не текст UTF-8",
    "troppi livelli di parentesi": "слишком много вложенных скобок",
}
