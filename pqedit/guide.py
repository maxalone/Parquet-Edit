"""Spiegazione di ogni problema trovato da chatcheck e correzioni proposte dove la soluzione e' una sola.

Gli stessi testi servono al pannello dei problemi, alla finestra di correzione e alla guida. Nessuna dipendenza da Qt.
Nei testi i nomi dei pulsanti sono segnaposto ({fix}, {row}...), cosi' coincidono sempre con quelli dell'interfaccia.
"""
from __future__ import annotations

import copy
import difflib
import html
import json
import re
from collections import Counter
from dataclasses import dataclass
from typing import Optional

from . import i18n
from .chatcheck import ROLES, inspect_chat, message_keys
from .i18n import tr

CHAT = '[{"role": "user", "content": "…"},\n {"role": "assistant", "content": "…"}]'
CALL = '"tool_calls": [{"id": "c1", "function": {"name": "%s", "arguments": "%s"}}]'

# esempio uguale in tutte le lingue: ✗ com'e', ✓ come deve essere
EXAMPLES = {
    "empty_chat": "✗ []\n✓ " + CHAT,
    "not_json": '✗ [{"role": "user", "content": "…\n✓ ' + CHAT,
    "no_role": '✗ {"role": null, "content": "…"}\n✓ {"role": "assistant", "content": "…"}',
    "unknown_role": "✗ user → assistente\n✓ user → assistant",
    "system_late": "✗ user → system → assistant\n✓ system → user → assistant",
    "two_in_row": "✗ user → user → assistant\n✓ user → assistant → user → assistant\n✓ user → assistant",
    "starts_assistant": "✗ assistant → user → assistant\n✓ user → assistant",
    "empty": '✗ {"role": "assistant", "content": ""}\n✓ {"role": "assistant", "content": "…"}',
    "no_answer": "✗ user → assistant → user\n✓ user → assistant → user → assistant",
    "tool_orphan": "✗ user → tool → assistant\n✓ user → assistant (tool_calls) → tool → assistant",
    "tool_unanswered": "✗ user → assistant (tool_calls) → user\n✓ user → assistant (tool_calls) → tool → assistant",
    "tool_no_name": '✗ "name": null\n✓ ' + CALL % ("meteo", "{}"),
    "tool_bad_args": '✗ "arguments": "{\\"citta\\": \\"Roma\\""\n✓ "arguments": "{\\"citta\\": \\"Roma\\"}"',
    "tool_bad_json": "✗ <tool_call>{'name': 'meteo'}</tool_call>\n✓ <tool_call>{\"name\": \"meteo\", \"arguments\": {}}</tool_call>",
    "tool_dup_id": '✗ "id": "c1" … "id": "c1"\n✓ "id": "c1" … "id": "c2"',
    "secret": "✗ ghp_…\n✓ {removed}",
    "personal": "✗ nome@…\n✓ {removed}",
    "vector_size": "✗ 768, 768, 512, 768\n✓ 768, 768, 768, 768",
    "vector_bad": "✗ [0.12, NaN, 0.40, …]\n✓ [0.12, -0.31, 0.40, …]",
    "vector_zero": "✗ [0, 0, 0, …]\n✓ [0.12, -0.31, 0.40, …]",
    "duplicate": "✗ A, B, A\n✓ A, B",
    "overlap_chat": "✗ train: A, B, C · test: C, D\n✓ train: A, B · test: C, D",
    "overlap_question": "✗ train: A, B, C · test: C, D\n✓ train: A, B · test: C, D",
}

INTRO = {
    "it": "Una conversazione è una lista di messaggi. Il ruolo dice chi parla: «system» sono le istruzioni iniziali, «user» (o «human») è la persona, «assistant» (o «gpt») è l'AI, «tool» è il risultato di uno strumento. Negli esempi ✗ è com'è adesso, ✓ è come deve essere.",
    "en": "A conversation is a list of messages. The role says who is speaking: “system” is the initial instructions, “user” (or “human”) is the person, “assistant” (or “gpt”) is the AI, “tool” is the result of a tool. In the examples ✗ is how it is now, ✓ is how it should be.",
    "es": "Una conversación es una lista de mensajes. El rol dice quién habla: «system» son las instrucciones iniciales, «user» (o «human») es la persona, «assistant» (o «gpt») es la IA, «tool» es el resultado de una herramienta. En los ejemplos ✗ es como está ahora y ✓ como debe quedar.",
    "ru": "Диалог — это список сообщений. Роль показывает, кто говорит: «system» — начальные инструкции, «user» (или «human») — человек, «assistant» (или «gpt») — ИИ, «tool» — результат работы инструмента. В примерах ✗ — как сейчас, ✓ — как должно быть.",
}

# codice: {lingua: (titolo, perche' e' un problema, come si corregge)}
TEXTS = {
    "empty_chat": {
        "it": ("Conversazione vuota", "La riga non contiene nessun messaggio: l'AI non ha niente da imparare.",
               "Premi «{row}». Se la conversazione si è persa e la ritrovi, premi «{fix}» e incollala{here}."),
        "en": ("Empty conversation", "The row has no messages: the AI has nothing to learn from.",
               "Press “{row}”. If the conversation was lost and you can find it, press “{fix}” and paste it{here}."),
        "es": ("Conversación vacía", "La fila no contiene ningún mensaje: la IA no tiene nada que aprender.",
               "Pulsa «{row}». Si la conversación se perdió y la encuentras, pulsa «{fix}» y pégala{here}."),
        "ru": ("Пустой диалог", "В строке нет ни одного сообщения: ИИ нечему учиться.",
               "Нажмите «{row}». Если диалог потерялся и вы его нашли, нажмите «{fix}» и вставьте его{here}.")},
    "not_json": {
        "it": ("Conversazione illeggibile", "Il testo è interrotto o scritto male: i programmi di addestramento non riescono a leggerlo.",
               "Premi «{fix}» e completa il testo: ogni parentesi e ogni virgoletta aperta va chiusa. Se non si recupera, premi «{row}»."),
        "en": ("Unreadable conversation", "The text is cut off or badly written: training programs cannot read it.",
               "Press “{fix}” and complete the text: every open bracket and quotation mark must be closed. If it cannot be recovered, press “{row}”."),
        "es": ("Conversación ilegible", "El texto está cortado o mal escrito: los programas de entrenamiento no pueden leerlo.",
               "Pulsa «{fix}» y completa el texto: hay que cerrar cada paréntesis y cada comilla. Si no se puede recuperar, pulsa «{row}»."),
        "ru": ("Диалог не читается", "Текст обрывается или записан с ошибками: программы обучения не смогут его прочитать.",
               "Нажмите «{fix}» и допишите текст: каждая открытая скобка и кавычка должна быть закрыта. Если восстановить нельзя, нажмите «{row}».")},
    "no_role": {
        "it": ("Messaggio senza ruolo", "Non si sa chi parla in questo messaggio: la persona o l'AI.",
               "Premi «{fix}» e in «{role}» scegli user (o human) per la persona, assistant (o gpt) per l'AI. Se il messaggio è di troppo, premi «{delete}»."),
        "en": ("Message without a role", "It is not clear who is speaking in this message: the person or the AI.",
               "Press “{fix}” and under “{role}” choose user (or human) for the person, assistant (or gpt) for the AI. If the message should not be there, press “{delete}”."),
        "es": ("Mensaje sin rol", "No se sabe quién habla en este mensaje: la persona o la IA.",
               "Pulsa «{fix}» y en «{role}» elige user (o human) para la persona, assistant (o gpt) para la IA. Si el mensaje sobra, pulsa «{delete}»."),
        "ru": ("Сообщение без роли", "Непонятно, кто говорит в этом сообщении: человек или ИИ.",
               "Нажмите «{fix}» и в поле «{role}» выберите user (или human) для человека, assistant (или gpt) для ИИ. Если сообщение лишнее, нажмите «{delete}».")},
    "unknown_role": {
        "it": ("Ruolo sconosciuto", "Il ruolo dice chi parla. Questo nome non è tra quelli riconosciuti dai programmi di addestramento.",
               "Premi «{fix}» e in «{role}» scegli user (o human) se parla la persona, assistant (o gpt) se parla l'AI."),
        "en": ("Unknown role", "The role says who is speaking. This name is not one that training programs recognize.",
               "Press “{fix}” and under “{role}” choose user (or human) if the person is speaking, assistant (or gpt) if the AI is."),
        "es": ("Rol desconocido", "El rol dice quién habla. Este nombre no es de los que reconocen los programas de entrenamiento.",
               "Pulsa «{fix}» y en «{role}» elige user (o human) si habla la persona, assistant (o gpt) si habla la IA."),
        "ru": ("Неизвестная роль", "Роль показывает, кто говорит. Программы обучения не знают такого названия.",
               "Нажмите «{fix}» и в поле «{role}» выберите user (или human), если говорит человек, assistant (или gpt), если говорит ИИ.")},
    "system_late": {
        "it": ("Istruzioni fuori posto", "Il messaggio system contiene le istruzioni per l'AI e deve venire prima di tutto il resto.",
               "Premi «{fix}», poi «{up}» finché il messaggio è il primo. Se non serve, premi «{delete}»."),
        "en": ("Instructions out of place", "The system message holds the instructions for the AI and must come before everything else.",
               "Press “{fix}”, then “{up}” until the message is first. If it is not needed, press “{delete}”."),
        "es": ("Instrucciones fuera de lugar", "El mensaje system contiene las instrucciones para la IA y debe ir antes que todo lo demás.",
               "Pulsa «{fix}» y luego «{up}» hasta que el mensaje sea el primero. Si no hace falta, pulsa «{delete}»."),
        "ru": ("Инструкции не на месте", "Сообщение system содержит инструкции для ИИ и должно стоять перед всеми остальными.",
               "Нажмите «{fix}», затем «{up}», пока сообщение не станет первым. Если оно не нужно, нажмите «{delete}».")},
    "two_in_row": {
        "it": ("Due messaggi di seguito", "Persona e AI devono alternarsi. Qui la stessa parte parla due volte: manca una risposta o c'è un messaggio di troppo.",
               "Premi «{fix}». Togli il messaggio di troppo con «{delete}», oppure seleziona il primo dei due e premi «{add}» per scrivere quello che manca."),
        "en": ("Two messages in a row", "The person and the AI must take turns. Here the same side speaks twice: a reply is missing or there is one message too many.",
               "Press “{fix}”. Remove the extra message with “{delete}”, or select the first of the two and press “{add}” to write the missing one."),
        "es": ("Dos mensajes seguidos", "La persona y la IA deben alternarse. Aquí la misma parte habla dos veces: falta una respuesta o sobra un mensaje.",
               "Pulsa «{fix}». Quita el mensaje que sobra con «{delete}», o selecciona el primero de los dos y pulsa «{add}» para escribir el que falta."),
        "ru": ("Два сообщения подряд", "Человек и ИИ должны говорить по очереди. Здесь одна сторона говорит дважды: не хватает ответа или есть лишнее сообщение.",
               "Нажмите «{fix}». Уберите лишнее сообщение кнопкой «{delete}» или выберите первое из двух и нажмите «{add}», чтобы написать недостающее.")},
    "starts_assistant": {
        "it": ("Comincia l'AI", "Una conversazione comincia con la domanda della persona. Qui manca, quindi la risposta non ha un contesto.",
               "Premi «{fix}» e togli il primo messaggio dell'AI con «{delete}». Se conosci la domanda, aggiungila con «{add}» e portala in alto con «{up}»."),
        "en": ("The AI speaks first", "A conversation starts with the person's question. Here it is missing, so the reply has no context.",
               "Press “{fix}” and remove the AI's first message with “{delete}”. If you know the question, add it with “{add}” and bring it to the top with “{up}”."),
        "es": ("Empieza la IA", "Una conversación empieza con la pregunta de la persona. Aquí falta, así que la respuesta no tiene contexto.",
               "Pulsa «{fix}» y quita el primer mensaje de la IA con «{delete}». Si conoces la pregunta, añádela con «{add}» y llévala arriba con «{up}»."),
        "ru": ("Первым говорит ИИ", "Диалог начинается с вопроса человека. Здесь его нет, поэтому у ответа нет контекста.",
               "Нажмите «{fix}» и уберите первое сообщение ИИ кнопкой «{delete}». Если вопрос известен, добавьте его кнопкой «{add}» и поднимите наверх кнопкой «{up}».")},
    "empty": {
        "it": ("Messaggio senza testo", "Un messaggio senza testo insegna all'AI a non rispondere o a rispondere a caso.",
               "Premi «{fix}» e scrivi il testo che manca. Se non lo conosci, premi «{row}»."),
        "en": ("Message without text", "A message without text teaches the AI not to reply, or to reply at random.",
               "Press “{fix}” and write the missing text. If you do not know it, press “{row}”."),
        "es": ("Mensaje sin texto", "Un mensaje sin texto enseña a la IA a no responder o a responder al azar.",
               "Pulsa «{fix}» y escribe el texto que falta. Si no lo conoces, pulsa «{row}»."),
        "ru": ("Сообщение без текста", "Сообщение без текста учит ИИ не отвечать или отвечать наугад.",
               "Нажмите «{fix}» и впишите недостающий текст. Если он неизвестен, нажмите «{row}».")},
    "no_answer": {
        "it": ("Manca la risposta finale", "L'ultimo messaggio non è dell'AI: manca proprio la risposta da imparare.",
               "Premi «{fix}», poi «{add}» sotto l'ultimo messaggio, e scrivi la risposta con ruolo assistant (o gpt). Se non la conosci, premi «{row}»."),
        "en": ("Missing final reply", "The last message is not from the AI: the very reply to learn is missing.",
               "Press “{fix}”, then “{add}” under the last message, and write the reply with the role assistant (or gpt). If you do not know it, press “{row}”."),
        "es": ("Falta la respuesta final", "El último mensaje no es de la IA: falta justo la respuesta que hay que aprender.",
               "Pulsa «{fix}», luego «{add}» bajo el último mensaje, y escribe la respuesta con el rol assistant (o gpt). Si no la conoces, pulsa «{row}»."),
        "ru": ("Нет последнего ответа", "Последнее сообщение не от ИИ: не хватает именно того ответа, которому нужно научиться.",
               "Нажмите «{fix}», затем «{add}» под последним сообщением и напишите ответ с ролью assistant (или gpt). Если он неизвестен, нажмите «{row}».")},
    "tool_orphan": {
        "it": ("Risultato senza chiamata", "Il messaggio riporta il risultato di uno strumento, ma prima l'AI non lo aveva chiamato.",
               "Premi «{fix}» e togli il messaggio con «{delete}». Se la chiamata c'è, in «{rest}» scrivi in tool_call_id lo stesso id della chiamata."),
        "en": ("Result without a call", "The message holds the result of a tool, but the AI had not called it before.",
               "Press “{fix}” and remove the message with “{delete}”. If the call is there, under “{rest}” set tool_call_id to the id of the call."),
        "es": ("Resultado sin llamada", "El mensaje contiene el resultado de una herramienta, pero antes la IA no la había llamado.",
               "Pulsa «{fix}» y quita el mensaje con «{delete}». Si la llamada existe, en «{rest}» escribe en tool_call_id el mismo id de la llamada."),
        "ru": ("Результат без вызова", "В сообщении результат работы инструмента, но до этого ИИ его не вызывал.",
               "Нажмите «{fix}» и уберите сообщение кнопкой «{delete}». Если вызов есть, в поле «{rest}» укажите в tool_call_id тот же id, что у вызова.")},
    "tool_unanswered": {
        "it": ("Chiamata senza risultato", "L'AI ha chiamato uno strumento, ma il risultato non c'è.",
               "Premi «{fix}», poi «{add}»: scegli il ruolo tool, scrivi il risultato e in «{rest}» metti in tool_call_id l'id della chiamata. Se non lo conosci, premi «{row}»."),
        "en": ("Call without a result", "The AI called a tool, but the result is missing.",
               "Press “{fix}”, then “{add}”: choose the role tool, write the result and under “{rest}” set tool_call_id to the id of the call. If you do not know it, press “{row}”."),
        "es": ("Llamada sin resultado", "La IA llamó a una herramienta, pero falta el resultado.",
               "Pulsa «{fix}» y luego «{add}»: elige el rol tool, escribe el resultado y en «{rest}» pon en tool_call_id el id de la llamada. Si no lo conoces, pulsa «{row}»."),
        "ru": ("Вызов без результата", "ИИ вызвал инструмент, но результата нет.",
               "Нажмите «{fix}», затем «{add}»: выберите роль tool, впишите результат и в поле «{rest}» укажите в tool_call_id идентификатор вызова. Если результат неизвестен, нажмите «{row}».")},
    "tool_no_name": {
        "it": ("Strumento senza nome", "L'AI chiama uno strumento, ma non si sa quale.",
               "Premi «{fix}» e in «{rest}» scrivi il nome dello strumento accanto a name."),
        "en": ("Tool without a name", "The AI calls a tool, but it is not clear which one.",
               "Press “{fix}” and under “{rest}” write the name of the tool next to name."),
        "es": ("Herramienta sin nombre", "La IA llama a una herramienta, pero no se sabe a cuál.",
               "Pulsa «{fix}» y en «{rest}» escribe el nombre de la herramienta junto a name."),
        "ru": ("Инструмент без названия", "ИИ вызывает инструмент, но непонятно какой.",
               "Нажмите «{fix}» и в поле «{rest}» впишите название инструмента рядом с name.")},
    "tool_bad_args": {
        "it": ("Dati per lo strumento non validi", "I dati passati allo strumento (arguments) sono incompleti o scritti male: lo strumento non potrebbe leggerli.",
               "Premi «{fix}» e correggi arguments in «{rest}»: di solito manca una parentesi o una virgoletta."),
        "en": ("Invalid data for the tool", "The data passed to the tool (arguments) is incomplete or badly written: the tool could not read it.",
               "Press “{fix}” and correct arguments under “{rest}”: usually a bracket or a quotation mark is missing."),
        "es": ("Datos no válidos para la herramienta", "Los datos que recibe la herramienta (arguments) están incompletos o mal escritos: no podría leerlos.",
               "Pulsa «{fix}» y corrige arguments en «{rest}»: suele faltar un paréntesis o una comilla."),
        "ru": ("Неверные данные для инструмента", "Данные для инструмента (arguments) неполны или записаны с ошибками: он не сможет их прочитать.",
               "Нажмите «{fix}» и исправьте arguments в поле «{rest}»: обычно не хватает скобки или кавычки.")},
    "tool_bad_json": {
        "it": ("Chiamata scritta male nel testo", "Il testo tra <tool_call> e </tool_call> non è JSON valido: l'AI imparerebbe a scrivere chiamate che nessun programma sa leggere.",
               "Premi «{fix}» e correggi il testo tra i due segni: servono virgolette doppie, parentesi chiuse e veri a capo al posto di \\n."),
        "en": ("Badly written call in the text", "The text between <tool_call> and </tool_call> is not valid JSON: the AI would learn to write calls that no program can read.",
               "Press “{fix}” and correct the text between the two tags: it needs double quotes, closed brackets and real line breaks instead of \\n."),
        "es": ("Llamada mal escrita en el texto", "El texto entre <tool_call> y </tool_call> no es JSON válido: la IA aprendería a escribir llamadas que ningún programa puede leer.",
               "Pulsa «{fix}» y corrige el texto entre las dos marcas: hacen falta comillas dobles, paréntesis cerrados y saltos de línea reales en lugar de \\n."),
        "ru": ("Ошибка в вызове внутри текста", "Текст между <tool_call> и </tool_call> — недопустимый JSON: ИИ научится писать вызовы, которые не прочитает ни одна программа.",
               "Нажмите «{fix}» и исправьте текст между метками: нужны двойные кавычки, закрытые скобки и настоящие переносы строк вместо \\n.")},
    "tool_dup_id": {
        "it": ("Due chiamate con lo stesso id", "Due chiamate hanno lo stesso id: non si capisce a quale si riferisce ogni risultato.",
               "Premi «{fix}» e in «{rest}» cambia l'id di questa chiamata. Poi scrivi lo stesso id nel tool_call_id del suo risultato."),
        "en": ("Two calls with the same id", "Two calls have the same id: it is not clear which one each result belongs to.",
               "Press “{fix}” and under “{rest}” change the id of this call. Then write the same id in the tool_call_id of its result."),
        "es": ("Dos llamadas con el mismo id", "Dos llamadas tienen el mismo id: no se entiende a cuál corresponde cada resultado.",
               "Pulsa «{fix}» y en «{rest}» cambia el id de esta llamada. Luego escribe el mismo id en el tool_call_id de su resultado."),
        "ru": ("Два вызова с одним id", "У двух вызовов одинаковый id: непонятно, к какому из них относится каждый результат.",
               "Нажмите «{fix}» и в поле «{rest}» измените id этого вызова. Затем впишите тот же id в tool_call_id его результата.")},
    "secret": {
        "it": ("Possibile chiave di accesso", "Sembra la chiave di un servizio. Chi riceve il file potrebbe usarla, e l'AI potrebbe ripeterla.",
               "Premi «{fix}» e sostituisci la chiave con «{removed}». Se è vera, disattivala anche nel servizio che l'ha creata. Se è inventata, premi «{ignore}»."),
        "en": ("Possible access key", "It looks like the key to a service. Anyone who gets the file could use it, and the AI could repeat it.",
               "Press “{fix}” and replace the key with “{removed}”. If it is real, also disable it in the service that created it. If it is made up, press “{ignore}”."),
        "es": ("Posible clave de acceso", "Parece la clave de un servicio. Quien reciba el archivo podría usarla, y la IA podría repetirla.",
               "Pulsa «{fix}» y sustituye la clave por «{removed}». Si es real, desactívala también en el servicio que la creó. Si es inventada, pulsa «{ignore}»."),
        "ru": ("Возможный ключ доступа", "Похоже на ключ к сервису. Им сможет воспользоваться любой, кто получит файл, а ИИ может его повторить.",
               "Нажмите «{fix}» и замените ключ на «{removed}». Если он настоящий, отключите его и в сервисе, где он создан. Если выдуманный, нажмите «{ignore}».")},
    "personal": {
        "it": ("Possibile dato personale", "Sembra un contatto, un codice o un numero di pagamento di una persona: l'AI potrebbe ripeterlo ad altri.",
               "Premi «{fix}» e sostituisci il dato con «{removed}». Se è inventato o pubblico, premi «{ignore}»."),
        "en": ("Possible personal data", "It looks like a person's contact, code or payment number: the AI could repeat it to others.",
               "Press “{fix}” and replace the data with “{removed}”. If it is made up or public, press “{ignore}”."),
        "es": ("Posible dato personal", "Parece un contacto, un código o un número de pago de una persona: la IA podría repetirlo a otros.",
               "Pulsa «{fix}» y sustituye el dato por «{removed}». Si es inventado o público, pulsa «{ignore}»."),
        "ru": ("Возможные личные данные", "Похоже на контакт, код или платёжный номер человека: ИИ может сообщить его другим.",
               "Нажмите «{fix}» и замените данные на «{removed}». Если они выдуманные или публичные, нажмите «{ignore}».")},
    "vector_size": {
        "it": ("Embedding di lunghezza diversa", "Un embedding è una lista di numeri che riassume un testo. Questa è più corta o più lunga delle altre, quindi non si può confrontare.",
               "Ricalcola l'embedding con lo stesso modello delle altre righe. Se non puoi, premi «{row}»: scriverlo a mano non serve."),
        "en": ("Embedding with a different length", "An embedding is a list of numbers that sums up a text. This one is shorter or longer than the others, so it cannot be compared.",
               "Recompute the embedding with the same model as the other rows. If you cannot, press “{row}”: writing it by hand does not help."),
        "es": ("Embedding de otra longitud", "Un embedding es una lista de números que resume un texto. Esta es más corta o más larga que las demás, así que no se puede comparar.",
               "Vuelve a calcular el embedding con el mismo modelo que las otras filas. Si no puedes, pulsa «{row}»: escribirlo a mano no sirve."),
        "ru": ("Эмбеддинг другой длины", "Эмбеддинг — это список чисел, который кратко описывает текст. Этот короче или длиннее остальных, поэтому сравнить его нельзя.",
               "Пересчитайте эмбеддинг той же моделью, что и в других строках. Если это невозможно, нажмите «{row}»: вписывать числа вручную бесполезно.")},
    "vector_bad": {
        "it": ("Embedding con numeri mancanti", "Un embedding è una lista di numeri che riassume un testo. Qui alcuni mancano o non sono validi, e ogni confronto darebbe un risultato sbagliato.",
               "Ricalcola l'embedding con lo stesso modello delle altre righe. Se non puoi, premi «{row}»: scriverlo a mano non serve."),
        "en": ("Embedding with missing numbers", "An embedding is a list of numbers that sums up a text. Here some are missing or invalid, and every comparison would give a wrong result.",
               "Recompute the embedding with the same model as the other rows. If you cannot, press “{row}”: writing it by hand does not help."),
        "es": ("Embedding con números que faltan", "Un embedding es una lista de números que resume un texto. Aquí algunos faltan o no son válidos, y cualquier comparación daría un resultado erróneo.",
               "Vuelve a calcular el embedding con el mismo modelo que las otras filas. Si no puedes, pulsa «{row}»: escribirlo a mano no sirve."),
        "ru": ("Эмбеддинг с пропусками", "Эмбеддинг — это список чисел, который кратко описывает текст. Здесь некоторых чисел нет или они недопустимы, и любое сравнение даст неверный результат.",
               "Пересчитайте эмбеддинг той же моделью, что и в других строках. Если это невозможно, нажмите «{row}»: вписывать числа вручную бесполезно.")},
    "vector_zero": {
        "it": ("Embedding tutto a zero", "Un embedding è una lista di numeri che riassume un testo. Qui sono tutti 0: non descrive niente, di solito perché il calcolo non è riuscito.",
               "Ricalcola l'embedding con lo stesso modello delle altre righe. Se non puoi, premi «{row}»: scriverlo a mano non serve."),
        "en": ("Embedding of all zeros", "An embedding is a list of numbers that sums up a text. Here they are all 0: it describes nothing, usually because the computation failed.",
               "Recompute the embedding with the same model as the other rows. If you cannot, press “{row}”: writing it by hand does not help."),
        "es": ("Embedding todo a cero", "Un embedding es una lista de números que resume un texto. Aquí todos son 0: no describe nada, normalmente porque el cálculo falló.",
               "Vuelve a calcular el embedding con el mismo modelo que las otras filas. Si no puedes, pulsa «{row}»: escribirlo a mano no sirve."),
        "ru": ("Эмбеддинг из одних нулей", "Эмбеддинг — это список чисел, который кратко описывает текст. Здесь все они равны 0: он ничего не описывает, обычно из-за сбоя при расчёте.",
               "Пересчитайте эмбеддинг той же моделью, что и в других строках. Если это невозможно, нажмите «{row}»: вписывать числа вручную бесполезно.")},
    "duplicate": {
        "it": ("Riga duplicata", "La stessa riga compare più di una volta: nell'addestramento peserebbe più delle altre, nelle statistiche verrebbe contata due volte.",
               "Premi «{row}»: la prima delle righe uguali resta. Se la ripetizione è voluta, premi «{ignore}»."),
        "en": ("Duplicate row", "The same row appears more than once: in training it would weigh more than the others, in statistics it would be counted twice.",
               "Press “{row}”: the first of the identical rows stays. If the repetition is intended, press “{ignore}”."),
        "es": ("Fila duplicada", "La misma fila aparece más de una vez: en el entrenamiento pesaría más que las demás y en las estadísticas se contaría dos veces.",
               "Pulsa «{row}»: la primera de las filas iguales se conserva. Si la repetición es intencionada, pulsa «{ignore}»."),
        "ru": ("Повторяющаяся строка", "Одна и та же строка встречается несколько раз: при обучении она будет весить больше других, в статистике её посчитают дважды.",
               "Нажмите «{row}»: первая из одинаковых строк останется. Если повтор нужен, нажмите «{ignore}».")},
    "overlap_chat": {
        "it": ("Conversazione presente anche in un altro file", "File di addestramento e file di test non devono avere conversazioni in comune: l'AI conoscerebbe già la risposta e il risultato sembrerebbe migliore di quello che è.",
               "Premi «{row}» per toglierla da questo file. L'altro file non viene modificato."),
        "en": ("Conversation also in another file", "Training and test files must not share conversations: the AI would already know the reply and the result would look better than it is.",
               "Press “{row}” to remove it from this file. The other file is not changed."),
        "es": ("Conversación presente también en otro archivo", "Los archivos de entrenamiento y de prueba no deben tener conversaciones en común: la IA ya conocería la respuesta y el resultado parecería mejor de lo que es.",
               "Pulsa «{row}» para quitarla de este archivo. El otro archivo no se modifica."),
        "ru": ("Диалог есть и в другом файле", "В обучающем и тестовом файлах не должно быть общих диалогов: ИИ уже знал бы ответ, и результат выглядел бы лучше, чем на самом деле.",
               "Нажмите «{row}», чтобы убрать его из этого файла. Другой файл не изменится.")},
    "overlap_question": {
        "it": ("Domanda presente anche in un altro file", "File di addestramento e file di test non devono avere domande in comune. Questa è in tutti e due, con una risposta diversa: il risultato può sembrare migliore di quello che è.",
               "Premi «{row}» per toglierla da questo file. L'altro file non viene modificato."),
        "en": ("Question also in another file", "Training and test files must not share questions. This one is in both, with a different reply: the result may look better than it is.",
               "Press “{row}” to remove it from this file. The other file is not changed."),
        "es": ("Pregunta presente también en otro archivo", "Los archivos de entrenamiento y de prueba no deben tener preguntas en común. Esta está en los dos, con otra respuesta: el resultado puede parecer mejor de lo que es.",
               "Pulsa «{row}» para quitarla de este archivo. El otro archivo no se modifica."),
        "ru": ("Вопрос есть и в другом файле", "В обучающем и тестовом файлах не должно быть общих вопросов. Этот есть в обоих, с другим ответом: результат может выглядеть лучше, чем на самом деле.",
               "Нажмите «{row}», чтобы убрать его из этого файла. Другой файл не изменится.")},
}


def _names() -> dict:
    """I nomi dei pulsanti come si leggono nell'interfaccia."""
    names = {"fix": tr("Correggi…"), "row": tr("Elimina la riga"), "ignore": tr("Ignora"), "role": tr("Ruolo:"),
             "delete": tr("Elimina messaggio"), "add": tr("Aggiungi sotto"), "up": tr("Sposta su"),
             "rest": tr("Altri campi del messaggio (JSON):"), "removed": tr("[rimosso]"), "cancel": CANCEL[i18n.language()]}
    return {k: v.rstrip("…:") for k, v in names.items()}


_THEN = re.compile(r"(Premi|Press|Pulsa|Нажмите) [«“]\{fix\}[»”](?:, poi|, then| y luego|, luego|, затем) ")
_FIX = re.compile(r"(?:Premi|Press|Pulsa|Нажмите) [«“]\{fix\}[»”](?:\.| e| and| y| и) ", re.IGNORECASE)


# «Elimina la riga» e «Ignora» stanno fuori dalla finestra di correzione: prima la si chiude con Annulla
_OUT = re.compile(r"(premi|press|pulsa|нажмите) ([«“]\{(?:row|ignore)\}[»”])", re.IGNORECASE)
_CLOSE_FIRST = {
    "it": r"\1 «{cancel}» e poi \2 sopra l'elenco dei problemi",
    "en": r"\1 “{cancel}”, then \2 above the list of issues",
    "es": r"\1 «{cancel}» y luego \2 encima de la lista de problemas",
    "ru": r"\1 «{cancel}», а затем \2 над списком проблем",
}
HERE = {"it": " qui", "en": " here", "es": " aquí", "ru": " сюда"}
CANCEL = {"it": "Annulla", "en": "Cancel", "es": "Cancelar", "ru": "Отмена"}      # come nei pulsanti di Qt


def _inside(how: str, lang: str) -> str:
    """Le istruzioni per chi ha gia' premuto «Correggi»: partono dal passo dopo."""
    how = _OUT.sub(_CLOSE_FIRST[lang], _FIX.sub("", _THEN.sub(r"\1 ", how)))
    return how[0].upper() + how[1:]


def explain(code: str, inside: bool = False) -> tuple:
    """(titolo, perche' e' un problema, come si corregge) nella lingua in uso. inside: nella finestra di correzione."""
    title, why, how = TEXTS[code][i18n.language()]
    if inside:
        how = _inside(how, i18n.language())
    names = _names()
    return title, why, how.format(here=HERE[i18n.language()] if inside else "", **names)


def example(code: str) -> str:
    return EXAMPLES[code].replace("{removed}", tr("[rimosso]"))


def short_html(code: str, inside: bool = False) -> str:
    """Le due righe mostrate nel pannello e nella finestra di correzione."""
    _, why, how = explain(code, inside)
    return (f"<b>{html.escape(tr('Perché è un problema:'))}</b> {html.escape(why)}<br>"
            f"<b>{html.escape(tr('Come si corregge:'))}</b> {html.escape(how)}")


def full_html(code: str) -> str:
    return (f"<h3>{html.escape(explain(code)[0])}</h3><p>{short_html(code).replace('<br>', '</p><p>')}</p>"
            f"<p><b>{html.escape(tr('Esempio:'))}</b></p>"
            f"<pre style='white-space: pre-wrap'>{html.escape(example(code))}</pre>"
            f"<hr><p style='color:gray'>{html.escape(INTRO[i18n.language()])}</p>")


# ------------------------------------------------------------------ correzioni proposte

@dataclass(frozen=True)
class Proposal:
    label: str          # testo del pulsante: dice che cosa fa
    value: list         # conversazione corretta
    index: int          # messaggio cambiato


_ALIASES = {"assistente": "assistant", "asistente": "assistant", "ассистент": "assistant", "utente": "user",
            "usuario": "user", "пользователь": "user", "sistema": "system", "система": "system"}
_FROM = {"system": "system", "user": "human", "assistant": "gpt", "tool": "observation"}


def known_role(raw: str, sharegpt: bool = False) -> Optional[str]:
    """Il ruolo noto a cui il nome somiglia, se e' uno solo."""
    name = raw.strip().lower()
    if name in ROLES:
        return name
    near = {_ALIASES[name]} if name in _ALIASES else \
        {ROLES[r] for r in difflib.get_close_matches(name, ROLES, n=5, cutoff=0.8)}
    if len(near) != 1:
        return None
    role = near.pop()
    return _FROM[role] if sharegpt else role


def _replace(value, old: str, new: str):
    if isinstance(value, str):
        return value.replace(old, new)
    if isinstance(value, dict):
        return {k: _replace(v, old, new) for k, v in value.items()}
    return [_replace(v, old, new) for v in value] if isinstance(value, list) else value


def propose_text(text: str, nested: bool, code: str, find: str) -> Optional[tuple]:
    """(etichetta, testo corretto) per una chiave o un dato personale fuori dalle conversazioni. nested: la cella e' JSON."""
    if code not in ("secret", "personal") or not find or find.startswith("-----BEGIN"):
        return None
    try:
        new = text.replace(find, tr("[rimosso]"))
        if nested:
            want = _replace(json.loads(text), find, tr("[rimosso]"))
            for ascii_ in (False, True):            # si cambia solo quel pezzo: numeri e spazi restano scritti com'erano
                new = text.replace(json.dumps(find, ensure_ascii=ascii_)[1:-1], json.dumps(tr("[rimosso]"), ensure_ascii=ascii_)[1:-1])
                if new != text and json.loads(new) == want:
                    break
            else:
                new = json.dumps(want, ensure_ascii=False)
    except (ValueError, RecursionError):
        return None
    return (tr("Sostituisci con {0}", tr("[rimosso]")), new) if new != text else None


def propose(value: list, column: str, code: str, detail: str, find: str = "",
            message: Optional[int] = None) -> Optional[Proposal]:
    """Correzione da mostrare all'utente, o None se le soluzioni sono piu' d'una.

    message: il messaggio scelto, se lo stesso problema si ripete.
    Si propone solo se, rifatto il controllo, il problema sparisce e non ne compare nessun altro."""
    before = inspect_chat(value, column)
    places = [i for _, i, d, f, c in before if (c, d, f) == (code, detail, find)]
    if not places:
        return None
    at = message if message in places else places[0]
    new, m = copy.deepcopy(value), value[at]
    rk = message_keys(m)[0]
    if code == "unknown_role":
        role = known_role(m[rk], rk == "from")
        if role is None:
            return None
        new[at][rk], label = role, tr("Cambia in {0}", role)
    elif code == "system_late":
        to = 0
        while ROLES.get(value[to].get(message_keys(value[to])[0])) == "system":
            to += 1
        new.insert(to, new.pop(at))
        at, label = to, tr("Sposta all'inizio")
    elif code in ("secret", "personal") and find and not re.match("-----BEGIN", find):
        # di una chiave privata si riconosce solo l'intestazione: sostituirla lascerebbe la chiave nel testo
        new[at] = {k: v if k == rk else _replace(v, find, tr("[rimosso]")) for k, v in new[at].items()}
        label = tr("Sostituisci con {0}", tr("[rimosso]"))
    else:
        return None
    old, now = (Counter((c, d, f) for _, _, d, f, c in x) for x in (before, inspect_chat(new, column)))
    key = code, detail, find
    return Proposal(label, new, at) if now[key] < old[key] and not now - old else None
