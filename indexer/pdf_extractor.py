import io
import os
import shutil

import pymupdf  # librería PyMuPDF

try:
    import pytesseract
    from PIL import Image
except ImportError:  # el OCR es opcional: sin estas librerías todo lo demás funciona
    pytesseract = None
    Image = None

MIN_CHARS = 20          # una página con menos texto se considera vacía (probable imagen)
MIN_OCR_CHARS = 40      # mínimo de caracteres (sin espacios) para aceptar texto leído con OCR
MIN_LETTER_RATIO = 0.7  # proporción mínima de letras, para descartar ruido de firmas y sellos
OCR_LANG = "spa"
OCR_DPI = 200
WINDOWS_TESSERACT = r"C:\Program Files\Tesseract-OCR\tesseract.exe"


class PdfExtractionError(Exception):
    """El PDF no se pudo abrir o leer."""


def _find_tesseract():
    """Devuelve la ruta del programa Tesseract si se encuentra, o None."""
    path = shutil.which("tesseract")
    if path:
        return path
    if os.path.exists(WINDOWS_TESSERACT):
        return WINDOWS_TESSERACT
    return None


def _is_useful(text):
    """Descarta lo que el OCR devuelve cuando la página es una firma, un sello o ruido."""
    compact = "".join(text.split())
    if len(compact) < MIN_OCR_CHARS:
        return False
    letters = sum(char.isalpha() for char in compact)
    return letters / len(compact) >= MIN_LETTER_RATIO


class PdfExtractor:
    def __init__(self, use_ocr=True):
        self.ocr_enabled = False
        self.ocr_status = "OCR desactivado"
        if use_ocr:
            self._setup_ocr()

    def _setup_ocr(self):
        if pytesseract is None:
            self.ocr_status = "OCR no disponible: faltan las librerías pytesseract y Pillow"
            return

        tesseract = _find_tesseract()
        if tesseract is None:
            self.ocr_status = "OCR no disponible: no se encontró Tesseract en el sistema"
            return

        pytesseract.pytesseract.tesseract_cmd = tesseract
        try:
            languages = pytesseract.get_languages(config="")
        except Exception as error:
            self.ocr_status = f"OCR no disponible: Tesseract no respondió ({error})"
            return

        if OCR_LANG not in languages:
            self.ocr_status = f"OCR no disponible: falta el idioma '{OCR_LANG}' de Tesseract"
            return

        self.ocr_enabled = True
        self.ocr_status = "OCR activado"

    def _try_ocr(self, page):
        """Lee una página con OCR. Devuelve "" si no hay OCR o el resultado no sirve."""
        if not self.ocr_enabled:
            return ""
        try:
            pixmap = page.get_pixmap(dpi=OCR_DPI)
            image = Image.open(io.BytesIO(pixmap.tobytes("png")))
            text = pytesseract.image_to_string(image, lang=OCR_LANG).strip()
        except Exception:
            return ""
        return text if _is_useful(text) else ""

    def extract(self, path):
        """Extrae el texto de un PDF página por página.

        Devuelve un diccionario con:
          pages:        lista de (numero_de_pagina, texto) de las páginas con texto
          total_pages:  total de páginas del PDF
          empty_pages:  páginas sin texto útil (posibles imágenes o escaneos)
          failed_pages: páginas que dieron error al leerse
          ocr_pages:    páginas cuyo texto se recuperó con OCR
        """
        try:
            doc = pymupdf.open(path)
        except Exception as error:
            raise PdfExtractionError(f"no se pudo abrir el PDF: {error}")

        with doc:
            if doc.needs_pass:
                raise PdfExtractionError("el PDF está protegido con contraseña")

            pages = []
            empty_pages = []
            failed_pages = []
            ocr_pages = []
            total_pages = doc.page_count

            for index in range(total_pages):
                number = index + 1
                try:
                    text = doc[index].get_text("text", sort=True).strip()
                except Exception:
                    failed_pages.append(number)
                    continue

                if len(text) >= MIN_CHARS:
                    pages.append((number, text))
                    continue

                ocr_text = self._try_ocr(doc[index])
                if ocr_text:
                    pages.append((number, ocr_text))
                    ocr_pages.append(number)
                else:
                    empty_pages.append(number)

        return {
            "pages": pages,
            "total_pages": total_pages,
            "empty_pages": empty_pages,
            "failed_pages": failed_pages,
            "ocr_pages": ocr_pages,
        }