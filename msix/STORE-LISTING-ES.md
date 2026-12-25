# Ficha en español para Partner Center

## Descripción breve
Abre, edita y guarda archivos Parquet como en una hoja de cálculo, con importación de CSV.

## Descripción
Parquet Edit abre los archivos Apache Parquet en una cuadrícula y permite editarlos respetando sus tipos, esquema y metadatos.

- Edición directa de las celdas, con cada valor comprobado según el tipo de la columna
- Filas y columnas: insertar, duplicar, eliminar, cambiar nombre, mover, cambiar tipo
- Menú con pestañas: cada función tiene un botón con icono y nombre
- Filtros, orden, buscar y reemplazar, deshacer y rehacer
- Copiar y pegar con Excel
- Importación de CSV con detección de codificación, separador y formato de números y fechas
- Importación y exportación de JSONL, exportación a CSV
- Panel de lectura para textos largos y conversaciones; embeddings resumidos
- Comprobación del dataset: filas duplicadas, valores vacíos, longitudes
- Comprobación de conversaciones y embeddings: lista de incidencias, con la explicación de cada una y cómo corregirla
- Columna clave opcional, sin NULL ni duplicados
- Estructuras anidadas (struct, list, map) editables como JSON
- Guardado atómico con copia .bak, aviso si otro programa cambia el archivo, recuperación tras una interrupción

El archivo se carga entero en memoria: para archivos mayores que la RAM hace falta otra herramienta. Los archivos de tablas Delta, Iceberg y Hudi se abren en modo de solo lectura.

Interfaz en español, inglés, italiano y ruso, elegida según el idioma de Windows. Autor: Massimo Camplone - https://tangram.page

## Palabras clave
parquet, csv, jsonl, arrow, dataset, editor

## Novedades de la 1.5.0
Un solo menú con pestañas: cada función tiene un botón con icono y nombre. Para cada incidencia encontrada en conversaciones y embeddings, la aplicación explica por qué es un problema y cómo se corrige, con el botón «Corregir» al lado y, cuando solo hay una solución, la corrección ya propuesta. Al abrir un archivo con conversaciones o embeddings, un aviso propone la comprobación: puedes desactivarlo. En la pestaña Ayuda hay una guía de incidencias, con un ejemplo de cada una.

## Enlaces
- Sitio web (en inglés): https://parquetedit.tangram.page/en/
- Privacidad (en inglés): https://parquetedit.tangram.page/en/privacy.html
- Soporte: https://github.com/maxalone/Parquet-Edit/issues
