import config
from indexer.chunker import Chunker
from indexer.normalizer import Normalizer
from indexer.pdf_extractor import PdfExtractionError, PdfExtractor
from storage.document_repository import DocumentRepository
from storage.fragment_repository import FragmentRepository


class Indexer:
    def __init__(self):
        self.documents = DocumentRepository()
        self.fragments = FragmentRepository()
        self.extractor = PdfExtractor()
        self.chunker = Chunker()
        self.normalizer = Normalizer()
        self.failed = []
        self.partial = []
        self.ocr_used = []

    def index_pending(self, reindex=False):
        """Indexa los documentos descargados que todavía no se han indexado.

        Con reindex=True, todos los documentos vuelven a la cola y se procesan de nuevo.
        """
        self.failed = []
        self.partial = []
        self.ocr_used = []

        if reindex:
            total = self.documents.requeue_all()
            print(f"Reindexando: {total} documentos vuelven a la cola.")

        pending = self.documents.list_pending()
        if not pending:
            print("No hay documentos nuevos por indexar.")
            return {"indexados": 0, "fallidos": 0, "parciales": 0, "con_ocr": 0}

        print(self.extractor.ocr_status)
        print(f"Documentos por indexar: {len(pending)}")
        indexed = 0

        for doc in pending:
            name = doc["link_text"] or doc["pdf_url"]
            try:
                ok = self._index_document(doc, name)
            except Exception as error:
                ok = self._fail(doc, name, f"error al indexar: {error}")
            if ok:
                indexed += 1

        print(
            f"\nIndexados: {indexed} | Sin indexar: {len(self.failed)} | "
            f"Parciales: {len(self.partial)} | Con OCR: {len(self.ocr_used)}"
        )
        self.report_failures()
        return {
            "indexados": indexed,
            "fallidos": len(self.failed),
            "parciales": len(self.partial),
            "con_ocr": len(self.ocr_used),
        }

    def report_failures(self):
        """Muestra los PDFs que no se pudieron indexar, los incompletos y los leídos con OCR."""
        if self.failed:
            print("\nPDFs sin indexar:")
            for name, reason in self.failed:
                print(f"  - {name}: {reason}")

        if self.partial:
            print("\nPDFs indexados parcialmente (páginas sin texto):")
            for name, pages in self.partial:
                shown = ", ".join(str(page) for page in pages[:10])
                more = ", ..." if len(pages) > 10 else ""
                print(f"  - {name}: páginas {shown}{more}")

        if self.ocr_used:
            print("\nPDFs donde se usó OCR (conviene revisar la calidad de lectura):")
            for name, pages in self.ocr_used:
                print(f"  - {name}: {len(pages)} página(s)")

    def _index_document(self, doc, name):
        path = config.BASE_DIR / doc["local_path"]

        try:
            result = self.extractor.extract(path)
        except PdfExtractionError as error:
            return self._fail(doc, name, str(error))

        rows = []
        for page, text in result["pages"]:
            for chunk in self.chunker.split(text):
                normalized = self.normalizer.normalize(chunk)
                if normalized:
                    rows.append((page, chunk, normalized))

        if not rows:
            if self.extractor.ocr_enabled:
                reason = "sin texto extraíble (ni con OCR)"
            else:
                reason = "sin texto extraíble (posible PDF escaneado; OCR no disponible)"
            return self._fail(doc, name, reason)

        self.fragments.add_many(doc["id"], rows)
        self.documents.mark_indexed(doc["id"])

        ocr_pages = result["ocr_pages"]
        if ocr_pages:
            self.ocr_used.append((name, ocr_pages))
        extra = f", OCR en {len(ocr_pages)} página(s)" if ocr_pages else ""

        problem_pages = sorted(result["empty_pages"] + result["failed_pages"])
        if problem_pages:
            self.partial.append((name, problem_pages))
            print(f"  [parcial] {name}: {len(rows)} fragmentos{extra}")
        else:
            print(f"  [indexado] {name}: {len(rows)} fragmentos{extra}")
        return True

    def _fail(self, doc, name, reason):
        self.documents.mark_failed(doc["id"], reason)
        self.failed.append((name, reason))
        print(f"  [fallido] {name}: {reason}")
        return False