import hashlib
import re
import sqlite3
from pathlib import Path
from urllib.parse import unquote, urlparse

import requests

import config
from storage.document_repository import DocumentRepository

USER_AGENT = "Document-Search (proyecto escolar)"


class Downloader:
    def __init__(self, repository=None):
        self.repository = repository or DocumentRepository()
        self.session = requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT

    def download(self, pdf_url, link_text=""):
        """Descarga un PDF si todavía no está disponible localmente.

        Devuelve (estado, detalle) con estado "descargado", "omitido" o "error".
        """
        if self.repository.exists(pdf_url):
            return "omitido", "ya descargado"

        config.PDF_DIR.mkdir(parents=True, exist_ok=True)
        temp_path = config.PDF_DIR / "descarga.tmp"

        try:
            sha256 = self._fetch_to_file(pdf_url, temp_path)

            if self.repository.exists_hash(sha256):
                return "omitido", "mismo contenido que otro documento"

            final_path = self._unique_path(pdf_url)
            temp_path.replace(final_path)
            local_path = final_path.relative_to(config.BASE_DIR).as_posix()

            try:
                self.repository.add(pdf_url, link_text, local_path, sha256)
            except sqlite3.Error:
                final_path.unlink(missing_ok=True)
                raise

            return "descargado", f"-> {local_path}"
        except (requests.RequestException, ValueError, OSError, sqlite3.Error) as error:
            return "error", f"({error})"
        finally:
            temp_path.unlink(missing_ok=True)

    def _fetch_to_file(self, url, path):
        """Descarga a un archivo temporal y devuelve su hash SHA-256."""
        digest = hashlib.sha256()
        first_chunk = True

        with self.session.get(url, stream=True, timeout=config.REQUEST_TIMEOUT) as response:
            response.raise_for_status()
            with open(path, "wb") as file:
                for chunk in response.iter_content(chunk_size=8192):
                    if not chunk:
                        continue
                    if first_chunk:
                        if b"%PDF" not in chunk[:1024]:
                            raise ValueError("el archivo descargado no es un PDF")
                        first_chunk = False
                    file.write(chunk)
                    digest.update(chunk)

        if first_chunk:
            raise ValueError("el archivo descargado está vacío")

        return digest.hexdigest()

    def _unique_path(self, pdf_url):
        """Elige un nombre de archivo que no exista, sin sobrescribir otro PDF."""
        name = Path(unquote(urlparse(pdf_url).path)).name or "documento.pdf"
        name = re.sub(r"[^\w.\-]", "_", name)
        stem = Path(name).stem
        suffix = Path(name).suffix or ".pdf"

        path = config.PDF_DIR / f"{stem}{suffix}"
        counter = 2
        while path.exists():
            path = config.PDF_DIR / f"{stem}_{counter}{suffix}"
            counter += 1
        return path