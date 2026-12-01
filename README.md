# # Document-Search

Sistema en Python para recopilar actas en PDF publicadas en el sitio de la Facultad Interdisciplinaria de Ingeniería (Universidad de Sonora), indexar su contenido y consultarlo desde un buscador web hecho con Flask, incluso cuando la consulta tiene pequeños errores de escritura.

## Integrantes

- Astorga Gaona Jesus Francisco
- Luján Villavicencio Mia Karolina

## Descripción del sistema

Flujo: **registro de URLs → descarga de PDFs → indexación → búsqueda**.

1. **Recopilación.** Un rastreador parte de la página de actas (`https://fi-ing.unison.mx/actas/`), sigue los enlaces de las páginas intermedias (historial, páginas por año) y descarga los PDFs que encuentra.
2. **Indexación.** Se extrae el texto de cada PDF página por página (con OCR opcional para páginas escaneadas), se divide en fragmentos y se guarda en SQLite junto con el nombre del acta y su URL de origen.
3. **Búsqueda.** Una página web con Flask compara la consulta contra los fragmentos indexados usando la librería Levenshtein y muestra los resultados ordenados por similitud.

Estructura del proyecto:

```
app.py               # inicia la aplicación web
cli.py               # comandos: agregar-url, listar-urls, scrapear, indexar
config.py            # rutas, límites, pausas y umbral de similitud
requirements.txt     # dependencias de Python
scraper/             # crawler, link_parser, downloader
indexer/             # pdf_extractor, chunker, normalizer, indexer
search/              # similarity, searcher
storage/             # base de datos y repositorios
web/                 # rutas de Flask, plantilla y logo (static/logo.jpg)
data/                # PDFs descargados y base de datos (se crea al ejecutar; no se sube al repo)
```

## Instalación

Requiere Python 3.10 o superior (desarrollado con Python 3.12).

Linux o macOS:

```
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Windows:

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

En PowerShell, si el sistema bloquea la activación por la política de ejecución de scripts, ejecutar antes `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` o usar el Símbolo del sistema (CMD).

### OCR (opcional)

Para leer los PDFs escaneados (solo imagen), el sistema usa Tesseract OCR a través de `pytesseract`. Tesseract no se instala con `pip`: hay que instalarlo en el sistema, junto con los datos del idioma español (`spa`).

- Windows: `winget install -e --id UB-Mannheim.TesseractOCR` y copiar el archivo `spa.traineddata` a la carpeta `tessdata` de la instalación (normalmente `C:\Program Files\Tesseract-OCR\tessdata`).
- Linux (Debian/Ubuntu): `sudo apt install tesseract-ocr tesseract-ocr-spa`

Para comprobar la instalación: `tesseract --list-langs` debe incluir `spa`. Si Tesseract no está instalado, el sistema funciona igual, pero los PDFs escaneados no se pueden indexar y quedan reportados.

## Uso

Todos los comandos se ejecutan desde la raíz del proyecto, con el entorno activado.

### Agregar nuevas URLs

La URL inicial (`START_URL` en `config.py`) se registra sola. Para escanear otras páginas sin modificar el código:

```
python cli.py agregar-url https://ejemplo.com/pagina-de-actas/
python cli.py listar-urls
```

Las URLs se guardan en la base de datos y se conservan entre ejecuciones.

### Descargar y actualizar documentos

```
python cli.py scrapear
```

Recorre todas las URLs registradas y descarga solo los PDFs que todavía no están disponibles localmente. Se puede ejecutar de nuevo en cualquier momento: no genera duplicados y, al terminar, muestra un resumen (páginas visitadas, PDFs encontrados, descargados, ya existentes y errores). Para incorporar actas nuevas, basta con volver a ejecutar este comando. La primera ejecución puede tardar varios minutos por la pausa entre solicitudes.

### Indexar

```
python cli.py indexar
```

Indexa únicamente los documentos descargados que aún no se han indexado. Si Tesseract está instalado, las páginas sin texto se leen con OCR. Al terminar reporta los PDFs que no se pudieron indexar, los que quedaron indexados parcialmente y aquellos donde se usó OCR.

Para volver a procesar todos los documentos (por ejemplo, después de instalar Tesseract):

```
python cli.py indexar --reindexar
```

### Buscar

```
python app.py
```

Abrir `http://127.0.0.1:5000` en el navegador. La búsqueda se hace sobre el índice almacenado, sin volver a ejecutar el scraping, y la información sigue disponible después de reiniciar la aplicación.

Flujo habitual para incorporar documentos nuevos: `scrapear`, luego `indexar` y, por último, buscar.

## Almacenamiento y control de archivos

Todo se guarda en `data/`:

- `data/pdfs/`: los PDFs descargados.
- `data/actas.db` (SQLite) con tres tablas:
  - `urls`: direcciones registradas para escanear.
  - `documents`: un registro por PDF con su URL original, el texto del enlace (nombre del acta), la ruta local, su hash SHA-256 y su estado (`descargado`, `indexado` o `fallido`, con el motivo del error).
  - `fragments`: fragmentos de texto por página, con la versión original y la normalizada.

Control de descargas:

- **Sin duplicados:** un PDF se omite si su URL ya está registrada y el archivo sigue existiendo en `data/pdfs/`. Si el archivo se borra, se vuelve a descargar.
- **Sin sobrescribir:** si dos PDFs distintos tienen el mismo nombre de archivo, el segundo se guarda con un sufijo (`ACTA_369_2.pdf`).
- **Contenido repetido:** si dos URLs distintas entregan el mismo contenido (mismo hash), solo se conserva uno.
- **Archivos válidos:** cada descarga se escribe primero en un archivo temporal y solo se guarda si es un PDF válido y completo.
- **Recorrido acotado:** el rastreador solo visita páginas del mismo sitio, no repite páginas, se limita a una profundidad máxima (`MAX_DEPTH = 3`), lee solo los enlaces del contenido principal de la página (`.entry-content`) y espera un segundo entre solicitudes (`DELAY_SECONDS`).
- **Errores:** fallas de conexión, enlaces inaccesibles o descargas fallidas se reportan y no interrumpen el proceso.

## Indexación

- **Extracción:** con PyMuPDF, página por página. Si una página falla, no se pierde el resto del documento.
- **Fragmentos:** el texto de cada página se divide en fragmentos de unos 500 caracteres, cortando entre palabras y con un solape de 100 caracteres. Cada fragmento conserva su número de página.
- **OCR:** si una página tiene menos de 20 caracteres de texto, se convierte en imagen (200 ppp) y se lee con Tesseract en español. Se descarta el resultado si tiene menos de 40 caracteres o menos del 70 % de letras, para no indexar ruido de firmas y sellos.
- **Dos versiones del texto:** se conserva el texto original (el que se muestra en los resultados) y una versión normalizada para comparar: minúsculas, sin acentos ni signos de puntuación y con espacios simples.
- **Reportes:** los PDFs sin texto extraíble quedan marcados como fallidos con su motivo; los que se indexan con páginas sin texto se reportan como parciales, y se informa en cuáles se usó OCR.

## Criterio de similitud y ordenamiento

1. **Normalización.** Tanto la consulta como los fragmentos se comparan en su versión normalizada. Los resultados muestran el texto original.
2. **Coincidencia exacta.** Si la consulta aparece completa, como palabras enteras, dentro de un fragmento, su similitud es 1.0 (100 %).
3. **Coincidencia aproximada.** Si no, se recorre el fragmento con una ventana deslizante del mismo número de palabras que la consulta y cada ventana se compara con `Levenshtein.ratio`, que devuelve un valor entre 0 y 1. Se toma la mejor ventana. Así, "linamientos" encuentra "lineamientos".
4. **Descarte.** Se descartan los fragmentos con similitud menor a `MIN_SCORE` (0.6, configurable en `config.py`).
5. **Ordenamiento.** Los resultados se ordenan de mayor a menor similitud. Por cada página de cada PDF se muestra solo el fragmento más parecido, y la cantidad de resultados a mostrar se elige en el buscador (10, 25, 50 o 100; 50 por defecto). La página indica cuántos se muestran del total de coincidencias.
6. **Consultas especiales.** Una consulta vacía muestra un aviso y no realiza búsqueda; si no hay coincidencias, se informa claramente.

Cada resultado muestra el nombre del acta (texto del enlace de origen), la página, el fragmento de texto, el porcentaje de similitud y un enlace al PDF original.

## Extras

- Interfaz con Bootstrap, adaptable a dispositivos móviles y con diseño inspirado en los portales de la Universidad de Sonora (barra superior, franja naranja y botones en los colores institucionales).
- Selector de la cantidad de resultados a mostrar y total de coincidencias.
- OCR opcional (Tesseract) para las páginas escaneadas, con descarte del texto sin sentido que resulta de firmas y sellos, y reindexado con `--reindexar`.
- Comando `listar-urls` y resumen al final de cada scraping.
- Reporte de PDFs sin texto extraíble y de PDFs indexados parcialmente, con las páginas afectadas.

## Limitaciones conocidas

- **OCR opcional y no perfecto:** requiere instalar Tesseract en el sistema; sin él, los PDFs escaneados quedan reportados como fallidos. Aun con OCR puede haber errores de lectura, es lento (varios segundos por página) y se descartan las páginas cuyo resultado es casi solo ruido (firmas, sellos).
- **Los fallidos no se reintentan automáticamente;** se reprocesan con `python cli.py indexar --reindexar`.
- **Ventana de palabras fija:** si un error de escritura junta o separa palabras, la similitud baja.
- **Búsqueda secuencial:** se compara la consulta con todos los fragmentos, por lo que podría hacerse lenta con un índice mucho más grande.
- **Empates:** con consultas muy comunes hay muchas coincidencias exactas al 100 % y el orden entre ellas no refleja relevancia.
- **Documentos que no son actas:** el rastreador descarga todos los PDFs que encuentra en las páginas recorridas, incluidos algunos documentos sueltos que no son actas.
- **Estructura del sitio:** el rastreador asume el formato del sitio de la Facultad (WordPress); en otros sitios lee la página completa y reconoce como PDF solo los enlaces que terminan en `.pdf`.
- **Contenido repetido:** si dos direcciones distintas apuntan al mismo archivo, la segunda se omite y se vuelve a comprobar en cada ejecución.
- **Bootstrap se carga desde internet:** sin conexión, la página funciona pero sin estilos.
- **Servidor de desarrollo:** `app.py` usa el servidor integrado de Flask, pensado para demostración y no para producción.
