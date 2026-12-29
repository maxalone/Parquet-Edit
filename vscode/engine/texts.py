"""Testi del plugin in italiano, inglese, spagnolo e russo. Quelli gia' presenti in Parquet Edit arrivano da pqedit.i18n."""
from __future__ import annotations

from pqedit import guide, i18n
from pqedit.i18n import tr

LANGS = ("it", "en", "es", "ru")
OWN = {
    "not_open": ("Il file non è aperto.", "The file is not open.", "El archivo no está abierto.", "Файл не открыт."),
    "no_memory": ("Memoria insufficiente per questa operazione.", "Not enough memory for this operation.",
                  "No hay memoria suficiente para esta operación.", "Недостаточно памяти для этой операции."),
    "too_large": ("Per aprire questo file servono circa {0} di memoria e ne restano {1}. Se la memoria finisce, il server "
                  "può chiudere l'intera sessione.",
                  "Opening this file needs about {0} of memory and {1} is left. If memory runs out, the server may close "
                  "the whole session.",
                  "Para abrir este archivo hacen falta unos {0} de memoria y quedan {1}. Si la memoria se agota, el servidor "
                  "puede cerrar toda la sesión.",
                  "Чтобы открыть этот файл, нужно около {0} памяти, а свободно {1}. Если память закончится, сервер может "
                  "завершить весь сеанс."),
    "read_only": ("Il file fa parte di una tabella {0}: modificarlo qui la danneggerebbe. Puoi solo guardare i problemi.",
                  "The file belongs to a {0} table: changing it here would damage the table. You can only look at the issues.",
                  "El archivo forma parte de una tabla {0}: modificarlo aquí la dañaría. Solo puedes ver las incidencias.",
                  "Файл входит в таблицу {0}: его изменение здесь повредило бы таблицу. Проблемы можно только просматривать."),
    "nothing_undo": ("Non c'è niente da annullare o ripetere.", "There is nothing to undo or redo.",
                     "No hay nada que deshacer ni rehacer.", "Нечего отменять или повторять."),
    "gone": ("La riga non c'è più.", "The row is no longer there.", "La fila ya no está.", "Этой строки больше нет."),
    "backup_stale": ("Il file è cambiato dopo le modifiche non salvate: non si possono riapplicare con sicurezza. "
                     "Il file sul server non è stato toccato.",
                     "The file changed after your unsaved edits: they cannot be safely reapplied. The file on the server "
                     "was not touched.",
                     "El archivo cambió después de tus cambios sin guardar: no se pueden volver a aplicar con seguridad. "
                     "El archivo del servidor no se ha modificado.",
                     "Файл изменился после ваших несохранённых правок: безопасно применить их снова нельзя. "
                     "Файл на сервере не изменён."),
    "changed": ("Il file è stato modificato da un altro programma dopo l'apertura. Non è stato sovrascritto.",
                "The file was modified by another program after you opened it. It has not been overwritten.",
                "Otro programa ha modificado el archivo después de abrirlo. No se ha sobrescrito.",
                "После открытия файл был изменён другой программой. Он не перезаписан."),
    "readonly_file": ("Il file è in sola lettura: cambiane i permessi o usa «Salva con nome».",
                      "The file is read-only: change its permissions or use “Save As”.",
                      "El archivo es de solo lectura: cambia sus permisos o usa «Guardar como».",
                      "Файл доступен только для чтения: измените его разрешения или используйте «Сохранить как»."),
    "verify": ("Verifica fallita dopo la scrittura. Il file originale non è stato toccato.",
               "Verification failed after writing. The original file was not touched.",
               "La verificación después de escribir ha fallado. El archivo original no se ha modificado.",
               "Проверка после записи не пройдена. Исходный файл не изменён."),
    "line_not_text": ("Questa riga non è testo UTF-8: si può solo eliminare.", "This line is not UTF-8 text: it can only be deleted.",
                      "Esta línea no es texto UTF-8: solo se puede eliminar.", "Эта строка — не текст UTF-8: её можно только удалить."),
    "one_line": ("Una riga JSONL deve essere un solo oggetto JSON {...}.", "A JSONL line must be a single JSON object {...}.",
                 "Una línea JSONL debe ser un único objeto JSON {...}.", "Строка JSONL должна быть одним объектом JSON {...}."),
    "last_row": ("È l'unica riga del file: non si può eliminare.", "It is the only row in the file: it cannot be deleted.",
                 "Es la única fila del archivo: no se puede eliminar.", "Это единственная строка в файле: удалить её нельзя."),
    "already": ("La conversazione è già cambiata: la correzione proposta non serve più.",
                "The conversation has already changed: the proposed fix is no longer needed.",
                "La conversación ya ha cambiado: la corrección propuesta ya no hace falta.",
                "Диалог уже изменён: предложенное исправление больше не нужно."),
    "no_column": ("Spunta almeno una colonna.", "Check at least one column.", "Marca al menos una columna.",
                  "Отметьте хотя бы один столбец."),
    "unique": ("{0}: qui ogni riga ha un valore diverso, quindi nessuna può risultare doppia. Se è solo un identificativo, "
               "togli la spunta e ricalcola.",
               "{0}: every row has a different value here, so none can count as a duplicate. If it is only an identifier, "
               "uncheck it and recalculate.",
               "{0}: aquí cada fila tiene un valor distinto, así que ninguna puede resultar duplicada. Si es solo un "
               "identificador, desmárcalo y vuelve a calcular.",
               "{0}: здесь в каждой строке своё значение, поэтому повторов быть не может. Если это только идентификатор, "
               "снимите отметку и пересчитайте."),
    "quoted": ("«{0}»", "“{0}”", "«{0}»", "«{0}»"),
    "dups_changed": ("I dati sono cambiati dopo la ricerca: ricalcola i duplicati. Non è stato eliminato niente.",
                     "The data changed after the search: recalculate the duplicates. Nothing was deleted.",
                     "Los datos han cambiado después de la búsqueda: vuelve a calcular los duplicados. No se ha eliminado nada.",
                     "Данные изменились после поиска: пересчитайте повторы. Ничего не удалено."),
    # interfaccia
    "autosave": ("Salvataggio automatico attivo: ogni OK scrive subito sul server. La copia .bak conserva il file com'era all'apertura.",
                 "Auto save is on: every OK is written to the server at once. The .bak copy keeps the file as it was when opened.",
                 "Guardado automático activado: cada OK se escribe enseguida en el servidor. La copia .bak conserva el archivo como estaba al abrirlo.",
                 "Автосохранение включено: каждое нажатие OK сразу записывается на сервер. В копии .bak остаётся файл, каким он был при открытии."),
    "hidden_values": ("Nel report non compaiono i valori trovati, né le righe che contenevano chiavi o dati personali.",
                      "The report never shows the values found, nor the rows that contained keys or personal data.",
                      "El informe no muestra los valores encontrados ni las filas que contenían claves o datos personales.",
                      "В отчёте нет найденных значений и не указаны строки, где были ключи или личные данные."),
    "audit": ("Controlla tutto", "Check everything", "Comprobar todo", "Проверить всё"),
    "open_report": ("Apri il report", "Open the report", "Abrir el informe", "Открыть отчёт"),
    "save": ("Salva sul server", "Save on the server", "Guardar en el servidor", "Сохранить на сервере"),
    "undo": ("Annulla modifica", "Undo change", "Deshacer el cambio", "Отменить изменение"),
    "unsaved": ("Modifiche non ancora salvate sul server", "Changes not yet saved on the server",
                "Cambios aún no guardados en el servidor", "Изменения ещё не сохранены на сервере"),
    "saved": ("Nessuna modifica da salvare", "No changes to save", "No hay cambios que guardar", "Нет изменений для сохранения"),
    "draft": ("Hai una correzione aperta: premi OK o Annulla prima di continuare.",
              "You have a fix in progress: press OK or Cancel before you continue.",
              "Tienes una corrección abierta: pulsa OK o Cancelar antes de continuar.",
              "У вас открыто исправление: нажмите OK или «Отмена», прежде чем продолжить."),
    "choose": ("Scegli un problema nell'elenco.", "Choose an issue from the list.", "Elige una incidencia de la lista.",
               "Выберите проблему в списке."),
    "proposed": ("Fatto: controlla il risultato e premi OK. Con Annulla non cambia niente.",
                 "Done: check the result and press OK. Cancel leaves everything as it was.",
                 "Hecho: revisa el resultado y pulsa OK. Con Cancelar no cambia nada.",
                 "Готово: проверьте результат и нажмите OK. При нажатии «Отмена» ничего не изменится."),
    "raw": ("Testo da correggere", "Text to correct", "Texto que hay que corregir", "Текст для исправления"),
    "more": ("Mostra altri problemi", "Show more issues", "Mostrar más incidencias", "Показать ещё проблемы"),
    "language": ("Lingua", "Language", "Idioma", "Язык"),
    "duplicates": ("Cerca doppioni in questo file", "Find duplicates in this file", "Buscar duplicados en este archivo",
                   "Найти повторы в этом файле"),
    "same_as": ("Riga {0}, ripetuta in: {1}", "Row {0}, repeated in: {1}", "Fila {0}, repetida en: {1}", "Строка {0}, повторяется в: {1}"),
    "and_more": ("e altre {0}", "and {0} more", "y {0} más", "и ещё {0}"),
    "more_groups": ("Altri gruppi non mostrati: {0}.", "More groups not shown: {0}.", "Otros grupos no mostrados: {0}.",
                    "Ещё групп, не показанных здесь: {0}."),
    "delete_note": ("La prima riga di ogni gruppo resta. L'eliminazione si può annullare con «Annulla modifica».",
                    "The first row of each group stays. You can undo the deletion with “Undo change”.",
                    "La primera fila de cada grupo se conserva. La eliminación se puede deshacer con «Deshacer el cambio».",
                    "Первая строка каждой группы остаётся. Удаление можно отменить кнопкой «Отменить изменение»."),
}
# testi di Parquet Edit; i nomi dei pulsanti coincidono con quelli citati nelle spiegazioni
SHARED = {"ignore": "Ignora", "delete_row": "Elimina la riga", "compare": "Cerca doppioni in un altro file…",
          "make_report": "Crea report", "report_done": "Report creato: {0}", "check": "Controllo", "found": "Trovati", "fixed": "Corretti", "deleted": "Eliminati",
          "ignored": "Ignorati", "left": "Rimasti", "save_first": "Prima salva il file: il report descrive il file salvato.", "row": "Riga", "column": "Colonna", "message": "Messaggio", "problem": "Problema",
          "role": "Ruolo:", "rest": "Altri campi del messaggio (JSON):", "add": "Aggiungi sotto",
          "delete": "Elimina messaggio", "up": "Sposta su", "down": "Sposta giù", "why": "Perché è un problema:",
          "how": "Come si corregge:", "example": "Esempio:", "none_left": "Nessun problema trovato dai controlli.",
          "parts": "Contenuto in più parti: si modifica qui sotto come JSON.",
          "ticks": "Due righe sono duplicate se coincidono in tutte le colonne spuntate. Togli la spunta, per esempio, a un "
                   "identificativo.",
          "guide": "Guida ai problemi", "close": "Chiudi", "again": "Ricalcola duplicati", "delete_dups": "Elimina duplicati (tieni la prima)"}


def t(key: str, *args) -> str:
    out = OWN[key][LANGS.index(i18n.language())]
    return out.format(*args) if args else out


def strings() -> dict:
    """Tutti i testi dell'interfaccia."""
    return {**{k: t(k) for k in OWN}, **{k: tr(v) for k, v in SHARED.items()}, "fix": tr("Correggi…").rstrip("…"),
            "cancel": guide.CANCEL[i18n.language()], "lang": i18n.language(), "languages": i18n.LANGUAGES}
