"""Icone ed etichette brevi dei pulsanti. I disegni sono fatti per Parquet Edit, con la stessa licenza del codice.

Ogni icona e' un riquadro 24x24 di soli tratti; i tratti dopo "*" hanno il colore d'accento.
"""
from __future__ import annotations

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QPainter, QPalette, QPixmap
from PySide6.QtSvg import QSvgRenderer

from . import i18n

_C = "M{0} {1}a{2} {2} 0 1 0 {3} 0a{2} {2} 0 1 0 -{3} 0z"


def _circle(x, y, r) -> str:
    return _C.format(x - r, y, r, 2 * r)


_FUNNEL = "M3 5h12l-4.5 5.5V17l-3-1.5v-5z"
_GRID = "M3 4h11v12H3z M3 8h11 M3 12h11 M8.5 4v12"
_BRACES = "M8 4c-3 0-2 6-4.5 6 2.5 0 1.5 6 4.5 6 M11 4c3 0 2 6 4.5 6-2.5 0-1.5 6-4.5 6"
_DOWN, _UP = "M19 11v9 M16 17l3 3 3-3", "M19 20v-9 M16 14l3-3 3 3"
_LENS = _circle(9, 9, 5.5) + " M13 13l3.5 3.5"

ICONS = {
    "new": "M6 3h8l4 4v14H6z M14 3v4h4 * M12 11v6 M9 14h6",
    "open": "M3 7v11a1 1 0 0 0 1 1h16a1 1 0 0 0 1-1V9a1 1 0 0 0-1-1h-8l-2-2H4a1 1 0 0 0-1 1z * M12 16v-5 M9.5 13l2.5-2.5 2.5 2.5",
    "save": "M4 4h13l3 3v13H4z M8 4v5h7V4 * M8 20v-6h8v6",
    "import": _GRID + " * " + _DOWN,
    "import_jsonl": _BRACES + " * " + _DOWN,
    "export": _GRID + " * " + _UP,
    "export_jsonl": _BRACES + " * " + _UP,
    "m_recent": _circle(12, 12, 9) + " * M12 7v5l3.5 2",
    "save_as": "M20 9V7l-3-3H4v16h6 M8 4v5h7V4 * M13 20l.7-3 5.3-5.3 2.3 2.3L16 19.3z",
    "edit_copy": "M5 16V3h11 M8 7h12v5 M8 7v14h4 * M14 21l.7-3 4.3-4.3 2.3 2.3-4.3 4.3z",
    "m_codec": "M4 12h16 * M12 2.5v6 M9 6l3 3 3-3 M12 21.5v-6 M9 18l3-3 3 3",
    "backup": "M5 16V4h12 M8 8h12v12H8z * M11 14l2.2 2.2 4-4.4",
    "recovery": "M4.5 14a8 8 0 1 0 1.5-7.2 M5.5 2.5v5h5 * M12 8.5V13l3 2",
    "info": "M6 3h8l4 4v14H6z M14 3v4h4 * M12 11v.1 M12 14v4",
    "quit": "M14 4H5v16h9 * M10 12h11 M17 8l4 4-4 4",
    "undo": "M4 9h10.5a5.5 5.5 0 0 1 0 11H11 * M9 4L4 9l5 5",
    "redo": "M20 9H9.5a5.5 5.5 0 0 0 0 11H13 * M15 4l5 5-5 5",
    "copy": "M5 15V4h11 * M9 8h11v13H9z",
    "copy_h": "M5 15V4h11 M9 8h11v13H9z * M9 12h11 M9 10h11",
    "paste": "M9 5H5v16h14V5h-4 M9 3h6v4H9z * M9 12h6 M9 16h6",
    "null": _circle(12, 12, 8) + " * M6.4 17.6L17.6 6.4",
    "edit_dlg": "M21 11V4H3v16h7 M3 8h18 * M13 20l.7-3 5.3-5.3 2.3 2.3-5.3 5.3z",
    "find": _circle(10.5, 10.5, 6.5) + " * M15.5 15.5L21 21",
    "find_next": _LENS + " * " + _DOWN,
    "find_prev": _LENS + " * " + _UP,
    "goto": "M3 6h9 M3 12h6 M3 18h9 * M12 12h9 M17 8l4 4-4 4",
    "sel_row": "M3 4h18v16H3z * M3 9h18v6H3z M6 12h12",
    "sel_col": "M3 4h18v16H3z * M9 4h6v16H9z M12 7v10",
    "ins_below": "M3 3.5h18v8H3z M12 3.5v8 * M12 14.5v7 M8.5 18h7",
    "ins_above": "M3 12.5h18v8H3z M12 12.5v8 * M12 2.5v7 M8.5 6h7",
    "dup": "M3 4h18v6H3z M12 4v6 * M3 14h18v6H3z M12 14v6",
    "del_rows": "M3 3.5h18v8H3z M12 3.5v8 * M9 15l6 6 M15 15l-6 6",
    "sort_perm": "M3 6h11 M3 12h8 M3 18h5 * M12 17l3 3 6-7",
    "add_col": "M3 4h11v16H3z M8.5 4v16 * M19 8.5v7 M15.5 12h7",
    "col_left": "M12.5 4h8v16h-8z * M6 8.5v7 M2.5 12h7",
    "col_right": "M3.5 4h8v16h-8z * M18 8.5v7 M14.5 12h7",
    "ren_col": "M3 4h18v5H3z M3 9v11h5 M21 9v2 * M11 20l.7-3 6-6 2.3 2.3-6 6z",
    "cast_col": "M3 7V4h10v3 M8 4v11 M6 15h4 * M13 14h8 M18 11l3 3 M21 19h-8 M16 22l-3-3",
    "move_left": "M13 4h7v16h-7z * M10 12H3 M6 9l-3 3 3 3",
    "move_right": "M4 4h7v16H4z * M14 12h7 M18 9l3 3-3 3",
    "del_col": "M3.5 4h8v16h-8z * M15 9l6 6 M21 9l-6 6",
    "key_col": _circle(8, 15.5, 4.5) + " * M11.2 12.3L20 3.5 M16 7.5l3 3 M13 10.5l2 2",
    "prof_col": "M3 20.5h18 * M6 17v-6 M10.5 17V5 M15 17V9 M19.5 17v-3",
    "autosize": "M3 5v14 M21 5v14 * M6 12h12 M9 9l-3 3 3 3 M15 9l3 3-3 3",
    "chats": "M4 4h16v12h-8.5L7 20v-4H4z * M8.5 10l2.5 2.5L15.5 7.5",
    "quality": "M4 15V4h11 M8 8h12v12H8z * M11 14l2.2 2.2 4-4.4",
    "fix": "M12 20H4v-8 M9 4h11v5 M4 12V4h5 * M10 15l.7-3.2 7.3-7.3 2.5 2.5-7.3 7.3z",
    "ignore": "M3 12s3.5-6 9-6 9 6 9 6-3.5 6-9 6-9-6-9-6z * M4.5 4.5l15 15",
    "del_issue": "M4 7h16 M9 7V4h6v3 M6 7l1 13h10l1-13 * M10 11v5.5 M14 11v5.5",
    "prev_issue": _circle(12, 12, 9) + " * M12 17V7.5 M8 11l4-4 4 4",
    "next_issue": _circle(12, 12, 9) + " * M12 7v9.5 M8 13l4 4 4-4",
    "compare": _circle(8.8, 12, 6) + " * " + _circle(15.2, 12, 6),
    "recheck": "M19.5 14a8 8 0 1 1-1.5-7.2 * M18.5 2.5v5h-5",
    "offer": "M6 17V11a6 6 0 0 1 12 0v6l2 2H4z M12 5V3 * M10 21.5h4",
    "issues": "M3 4h18v16H3z * M3 13h18 M6 16.5h9",
    "panel": "M3 4h18v16H3z * M14 4v16 M16.7 8h1.8 M16.7 11.5h1.8",
    "sort_asc": "M3 7h4 M3 12h7 M3 17h10 * M18 19V5 M14.5 8.5L18 5l3.5 3.5",
    "sort_desc": "M3 7h10 M3 12h7 M3 17h4 * M18 5v14 M14.5 15.5L18 19l3.5-3.5",
    "sort_none": "M3 7h10 M3 12h10 M3 17h10 * M16 9l5.5 6 M21.5 9L16 15",
    "focus_filter": "M4 5h16l-6 7v7l-4-2v-5z * M8.5 8.5h7",
    "filter_col": "M14 4h7v16h-7z * M2.5 6h9l-3.2 4v5l-2.6-1.3V10z",
    "filter_value": _FUNNEL + " * M15 15h6.5 M15 19h6.5",
    "filter_not": _FUNNEL + " * M15.5 14l5.5 6 M21 14l-5.5 6",
    "case": "M2.5 18L7 6l4.5 12 M4 14h6 * " + _circle(17, 15, 3) + " M20 11.5V18",
    "clear_filter": "M4 5h16l-6 7v7l-4-2v-5z * M4 20L20 4",
    "reset_view": _FUNNEL + " * M21.5 17.5a3.8 3.8 0 1 1-1.2-2.8 M21.5 11.5v3.7h-3.7",
    "m_dates": "M4 6h16v14H4z M8 3v5 M16 3v5 * M4 11h16 M8 15h3",
    "m_langs": _circle(12, 12, 9) + " * M3 12h18 M12 3c4.5 5 4.5 13 0 18 M12 3c-4.5 5-4.5 13 0 18",
    "guide": "M4 5c3-1 6-1 8 1 2-2 5-2 8-1v14c-3-1-6-1-8 1-2-2-5-2-8-1z * M12 6v14",
    "shortcuts": "M2.5 6h19v12h-19z * M6 10h.1 M10 10h.1 M14 10h.1 M18 10h.1 M8 14h8",
    "desktop": "M4 4h6v6H4z M14 4h6v6h-6z M4 14h6v6H4z * M17 14v6 M14 17h6",
    "updates": "M4 16v4h16v-4 * M12 4v11 M8 11l4 4 4-4",
    "about": _circle(12, 12, 9) + " * M12 8v.1 M12 11.5V16.5",
}

WARNING = "M12 3.5L22 20.5H2z * M12 10v5 M12 17.7v.1"         # riquadro del problema, non e' un pulsante

# etichette brevi, nell'ordine italiano, inglese, spagnolo, russo; il nome completo resta nel suggerimento
LABELS = {
    "new": ("Nuovo", "New", "Nuevo", "Создать"),
    "open": ("Apri", "Open", "Abrir", "Открыть"),
    "save": ("Salva", "Save", "Guardar", "Сохранить"),
    "import": ("Importa CSV", "Import CSV", "Importar CSV", "Импорт CSV"),
    "import_jsonl": ("Importa JSONL", "Import JSONL", "Importar JSONL", "Импорт JSONL"),
    "export": ("Esporta CSV", "Export CSV", "Exportar CSV", "Экспорт CSV"),
    "export_jsonl": ("Esporta JSONL", "Export JSONL", "Exportar JSONL", "Экспорт JSONL"),
    "m_recent": ("File recenti", "Recent files", "Archivos recientes", "Недавние файлы"),
    "save_as": ("Salva con nome", "Save as", "Guardar como", "Сохранить как"),
    "edit_copy": ("Modifica una copia", "Edit a copy", "Editar una copia", "Изменить копию"),
    "m_codec": ("Compressione", "Compression", "Compresión", "Сжатие"),
    "backup": ("Copia .bak", "Copy .bak", "Copia .bak", "Копия .bak"),
    "recovery": ("Recupero automatico", "Auto recovery", "Recuperación automática", "Копия на случай сбоя"),
    "info": ("Informazioni sul file", "File details", "Datos del archivo", "Сведения о файле"),
    "quit": ("Esci", "Quit", "Salir", "Выход"),
    "undo": ("Annulla", "Undo", "Deshacer", "Отменить"),
    "redo": ("Ripeti", "Redo", "Rehacer", "Повторить"),
    "copy": ("Copia", "Copy", "Copiar", "Копировать"),
    "copy_h": ("Copia con intestazioni", "Copy with headers", "Copiar con encabezados", "Копировать с заголовками"),
    "paste": ("Incolla", "Paste", "Pegar", "Вставить"),
    "null": ("Svuota (NULL)", "Clear (NULL)", "Vaciar (NULL)", "Очистить (NULL)"),
    "edit_dlg": ("Modifica in finestra", "Edit in window", "Editar en ventana", "Изменить в окне"),
    "find": ("Trova e sostituisci", "Find and replace", "Buscar y reemplazar", "Найти и заменить"),
    "find_next": ("Trova successivo", "Find next", "Buscar siguiente", "Найти далее"),
    "find_prev": ("Trova precedente", "Find previous", "Buscar anterior", "Найти ранее"),
    "goto": ("Vai alla riga", "Go to row", "Ir a la fila", "Перейти к строке"),
    "sel_row": ("Seleziona riga", "Select row", "Seleccionar fila", "Выделить строку"),
    "sel_col": ("Seleziona colonna", "Select column", "Seleccionar columna", "Выделить столбец"),
    "ins_below": ("Inserisci sotto", "Insert below", "Insertar debajo", "Вставить ниже"),
    "ins_above": ("Inserisci sopra", "Insert above", "Insertar encima", "Вставить выше"),
    "dup": ("Duplica righe", "Duplicate rows", "Duplicar filas", "Дублировать строки"),
    "del_rows": ("Elimina righe", "Delete rows", "Eliminar filas", "Удалить строки"),
    "sort_perm": ("Applica l'ordine ai dati", "Apply order to data", "Aplicar orden a los datos", "Применить порядок к данным"),
    "add_col": ("Aggiungi colonna", "Add column", "Añadir columna", "Добавить столбец"),
    "col_left": ("Inserisci a sinistra", "Insert left", "Insertar a la izquierda", "Вставить слева"),
    "col_right": ("Inserisci a destra", "Insert right", "Insertar a la derecha", "Вставить справа"),
    "ren_col": ("Rinomina", "Rename", "Cambiar nombre", "Переименовать"),
    "cast_col": ("Cambia tipo", "Change type", "Cambiar tipo", "Изменить тип"),
    "move_left": ("Sposta a sinistra", "Move left", "Mover a la izquierda", "Сдвинуть влево"),
    "move_right": ("Sposta a destra", "Move right", "Mover a la derecha", "Сдвинуть вправо"),
    "del_col": ("Elimina colonna", "Delete column", "Eliminar columna", "Удалить столбец"),
    "key_col": ("Colonna chiave", "Key column", "Columna clave", "Ключевой столбец"),
    "prof_col": ("Profilo colonna", "Column profile", "Perfil de columna", "Профиль столбца"),
    "autosize": ("Adatta larghezza", "Fit width", "Ajustar ancho", "Подобрать ширину"),
    "chats": ("Conversazioni ed embedding", "Conversations and embeddings", "Conversaciones y embeddings", "Диалоги и эмбеддинги"),
    "quality": ("Duplicati e celle vuote", "Duplicates and empty cells", "Duplicados y celdas vacías", "Дубликаты и пустые ячейки"),
    "fix": ("Correggi", "Fix", "Corregir", "Исправить"),
    "ignore": ("Ignora", "Ignore", "Ignorar", "Игнорировать"),
    "del_issue": ("Elimina la riga", "Delete the row", "Eliminar la fila", "Удалить строку"),
    "prev_issue": ("Problema precedente", "Previous issue", "Problema anterior", "Предыдущая проблема"),
    "next_issue": ("Problema successivo", "Next issue", "Problema siguiente", "Следующая проблема"),
    "compare": ("Cerca doppioni in un altro file", "Find duplicates in another file", "Buscar duplicados en otro archivo",
                "Найти повторы в другом файле"),
    "recheck": ("Ricontrolla tutto", "Check all again", "Comprobar de nuevo", "Проверить заново"),
    "offer": ("Avviso all'apertura", "Notice on opening", "Aviso al abrir", "Уведомление при открытии"),
    "issues": ("Elenco problemi", "Issue list", "Lista de problemas", "Список проблем"),
    "panel": ("Pannello di lettura", "Reading pane", "Panel de lectura", "Панель чтения"),
    "sort_asc": ("Ordina crescente", "Sort ascending", "Orden ascendente", "По возрастанию"),
    "sort_desc": ("Ordina decrescente", "Sort descending", "Orden descendente", "По убыванию"),
    "sort_none": ("Rimuovi ordine", "Remove sorting", "Quitar orden", "Снять сортировку"),
    "focus_filter": ("Filtro", "Filter", "Filtro", "Фильтр"),
    "filter_col": ("Filtra la colonna", "Filter column", "Filtrar columna", "Фильтр по столбцу"),
    "filter_value": ("Solo questo valore", "Only this value", "Solo este valor", "Только это значение"),
    "filter_not": ("Escludi il valore", "Exclude value", "Excluir el valor", "Исключить значение"),
    "case": ("Maiuscole e minuscole", "Match case", "Mayúsculas y minúsculas", "Учитывать регистр"),
    "clear_filter": ("Rimuovi filtro", "Remove filter", "Quitar filtro", "Снять фильтр"),
    "reset_view": ("Mostra tutto", "Show all", "Mostrar todo", "Показать всё"),
    "m_dates": ("Ordine delle date", "Date order", "Orden de fechas", "Порядок дат"),
    "m_langs": ("Lingua / Language", "Language / Lingua", "Idioma / Language", "Язык / Language"),
    "guide": ("Guida ai problemi", "Issue guide", "Guía de problemas", "Справка по проблемам"),
    "shortcuts": ("Scorciatoie da tastiera", "Keyboard shortcuts", "Atajos de teclado", "Сочетания клавиш"),
    "desktop": ("Menu delle applicazioni", "Applications menu", "Menú de aplicaciones", "Меню приложений"),
    "updates": ("Verifica aggiornamenti", "Check for updates", "Buscar actualizaciones", "Проверить обновления"),
    "about": ("Informazioni", "About", "Acerca de", "О программе"),
}


def name(key: str) -> str:
    return LABELS[key][list(i18n.LANGUAGES).index(i18n.language())]


def label(key: str, metrics) -> str:
    """Etichetta su una o due righe, divisa dove la riga piu' lunga e' piu' corta."""
    text = name(key)
    words = text.split(" ")
    options = [(" ".join(words[:n]), " ".join(words[n:])) for n in range(1, len(words))]
    if not options:
        return text
    return "\n".join(min(options, key=lambda o: max(map(metrics.horizontalAdvance, o))))


def pixmap(key: str, size: int, color: str, accent: str, opacity: float = 1) -> QPixmap:
    main, _, extra = ICONS.get(key, WARNING).partition("*")
    path = "<path d='{}' stroke='{}'/>"
    svg = ("<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24' fill='none' stroke-width='1.7' "
           "stroke-linecap='round' stroke-linejoin='round'>"
           + path.format(main.strip(), color) + (path.format(extra.strip(), accent) if extra else "") + "</svg>")
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setOpacity(opacity)
    QSvgRenderer(QByteArray(svg.encode())).render(p, QRectF(0, 0, size, size))
    p.end()
    return pm


def icon(key: str, palette: QPalette) -> QIcon:
    """Icona nei colori del tema in uso: normale, spenta e attivata (sul fondo colorato)."""
    dark = palette.window().color().lightness() < 128
    color, accent = ("#f2f2f2", "#4cc2ff") if dark else ("#1f1f1f", "#0067c0")
    on = "#000000" if dark else "#ffffff"
    out = QIcon()
    M, S = QIcon.Mode, QIcon.State
    for size in (20, 24, 30, 36, 48, 72):
        out.addPixmap(pixmap(key, size, color, accent), M.Normal, S.Off)
        out.addPixmap(pixmap(key, size, color, color, 0.35), M.Disabled, S.Off)
        out.addPixmap(pixmap(key, size, on, on), M.Normal, S.On)
        out.addPixmap(pixmap(key, size, on, on, 0.5), M.Disabled, S.On)
    return out
