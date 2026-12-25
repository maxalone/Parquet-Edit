# Ficha en español para Partner Center

## Descripción breve
Abre, edita y guarda archivos Parquet como en una hoja de cálculo, con importación de CSV.

## Descripción
Parquet Edit abre los archivos Apache Parquet en una cuadrícula y permite editarlos respetando sus tipos, esquema y metadatos.

- Edición directa de las celdas, con cada valor comprobado según el tipo de la columna
- Filas y columnas: insertar, duplicar, eliminar, cambiar nombre, mover, cambiar tipo
- Filtros, orden, buscar y reemplazar, deshacer y rehacer
- Copiar y pegar con Excel
- Importación de CSV con detección de codificación, separador y formato de números y fechas
- Importación y exportación de JSONL, exportación a CSV
- Panel de lectura para textos largos y conversaciones; embeddings resumidos
- Comprobación del dataset: filas duplicadas, valores vacíos, longitudes
- Comprobación de conversaciones y embeddings: lista de incidencias, con un clic para abrirlas y corregirlas
- Columna clave opcional, sin NULL ni duplicados
- Estructuras anidadas (struct, list, map) editables como JSON
- Guardado atómico con copia .bak, aviso si otro programa cambia el archivo, recuperación tras una interrupción

El archivo se carga entero en memoria: para archivos mayores que la RAM hace falta otra herramienta. Los archivos de tablas Delta, Iceberg y Hudi se abren en modo de solo lectura.

Interfaz en español, inglés, italiano y ruso, elegida según el idioma de Windows. Autor: Massimo Camplone - https://tangram.page

## Palabras clave
parquet, csv, jsonl, arrow, dataset, editor

## Novedades de la 1.4.1
Nueva comprobación para datasets de IA: encuentra roles desordenados, mensajes vacíos, respuestas que faltan, posibles claves y datos personales, embeddings anómalos, y abre cada incidencia en el punto que hay que corregir. Interfaz en español y en ruso. Los números y las fechas siguen las costumbres de tu país: coma o punto decimal según la configuración de Windows. Desde el menú Ayuda se abre la página de actualizaciones.

## Enlaces
- Sitio web (en inglés): https://parquetedit.tangram.page/en/
- Privacidad (en inglés): https://parquetedit.tangram.page/en/privacy.html
- Soporte: https://github.com/maxalone/Parquet-Edit/issues
