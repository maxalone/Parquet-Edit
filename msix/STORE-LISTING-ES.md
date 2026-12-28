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
- Al volver a exportar un JSONL, las filas y los campos que no has modificado quedan como estaban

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

## Novedades de la 1.5.1
Muchas menos falsas alarmas en la comprobación de conversaciones. También reconoce el formato role/text y otros formatos de llamada a herramientas. Una incidencia común a más de la mitad del archivo aparece una sola vez, con el número de filas. Al volver a exportar un JSONL solo cambia lo que has modificado y, si sustituyes el archivo, queda una copia .bak. Para una conversación vacía encuentras dos mensajes listos para escribir.

## Enlaces
- Sitio web (en inglés): https://parquetedit.tangram.page/en/
- Privacidad (en inglés): https://parquetedit.tangram.page/en/privacy.html
- Soporte: https://github.com/maxalone/Parquet-Edit/issues
