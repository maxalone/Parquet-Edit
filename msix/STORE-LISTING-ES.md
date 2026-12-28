# Ficha en español para Partner Center

## Descripción breve
Comprueba y corrige datasets para IA: encuentra problemas en conversaciones y embeddings de archivos Parquet y JSONL, y edítalos en una cuadrícula.

## Descripción
Parquet Edit comprueba y corrige los datasets que se usan para entrenar y evaluar modelos de IA. Abre archivos Parquet y JSONL en una cuadrícula, enumera las incidencias de conversaciones y embeddings y explica cada una. Todo ocurre en tu ordenador: los datos no se envían.

COMPROBACIÓN DE DATASETS
- Conversaciones en los formatos role/content, role/text y from/value: roles desconocidos o fuera de orden, mensajes vacíos, falta de la respuesta final
- Llamadas a herramientas incompletas: sin respuesta, sin nombre o con argumentos no válidos
- Posibles claves de acceso y datos personales: correos electrónicos, teléfonos, códigos fiscales italianos, IBAN, tarjetas
- Embeddings: vectores a cero, valores ausentes o no válidos, dimensiones distintas
- Duplicados entre dos archivos, por ejemplo entrenamiento y prueba
- Filas duplicadas, valores vacíos y longitud de los textos

CORRECCIÓN
- Un clic lleva a la conversación, en el punto de la incidencia
- Cada incidencia tiene una explicación; cuando solo hay una solución, la aplicación la propone y no cambia nada hasta que confirmas
- Las conversaciones se editan mensaje a mensaje
- Los archivos JSONL se guardan directamente: solo cambia lo que has modificado, el resto queda idéntico
- Las líneas JSONL no válidas no se omiten: las ves en rojo y las corriges

EDITOR DE PARQUET
- Edición directa de las celdas, con cada valor comprobado según el tipo de la columna
- Filas y columnas: insertar, duplicar, eliminar, cambiar nombre, mover, cambiar tipo
- Filtros, orden, buscar y reemplazar, deshacer y rehacer, copiar y pegar con Excel
- Importación de CSV con detección de codificación, separador y formato de números y fechas; exportación a CSV y JSONL
- Estructuras anidadas (struct, list, map) editables como JSON
- Tipos, esquema y metadatos respetados; columna clave opcional, sin NULL ni duplicados
- Guardado atómico con copia .bak, aviso si otro programa cambia el archivo, recuperación tras una interrupción

Las comprobaciones buscan patrones: puede haber falsas alarmas y casos no detectados, así que una lista vacía no demuestra que el archivo no contenga datos personales. El archivo se carga entero en memoria: para archivos mayores que la RAM hace falta otra herramienta. Los archivos de tablas Delta, Iceberg y Hudi se abren en modo de solo lectura.

Interfaz en español, inglés, italiano y ruso, elegida según el idioma de Windows. Autor: Massimo Camplone - https://tangram.page

## Palabras clave
parquet, jsonl, dataset, LLM, embedding, csv, editor

## Novedades de la 1.6.0
Los archivos JSONL ahora se abren y se guardan directamente: Guardar reescribe el mismo archivo y solo cambia lo que has modificado. Las líneas no válidas ya no se omiten: las ves en rojo, en la tabla y en la lista de problemas, y las corriges con un doble clic. Cuando hay una corrección propuesta, ya está puesta: revísala y pulsa Aceptar. Los errores de JSON se explican en tu idioma. La recuperación tras un cierre inesperado conserva también las líneas originales de los JSONL.

## Enlaces
- Sitio web (en inglés): https://parquetedit.tangram.page/en/
- Privacidad (en inglés): https://parquetedit.tangram.page/en/privacy.html
- Soporte: https://github.com/maxalone/Parquet-Edit/issues
