import config
from indexer.normalizer import Normalizer
from search.similarity import Similarity
from storage.fragment_repository import FragmentRepository

DEFAULT_LIMIT = 50


class Searcher:
    def __init__(self, min_score=None):
        self.min_score = config.MIN_SCORE if min_score is None else min_score
        self.normalizer = Normalizer()
        self.similarity = Similarity()
        self.fragments = FragmentRepository()

    def search(self, query, limit=DEFAULT_LIMIT):
        """Busca la consulta en el índice.

        Devuelve una tupla (resultados, total): los primeros "limit" resultados
        ordenados de mayor a menor similitud y el total de coincidencias.
        Cada resultado es un diccionario con: nombre, fragmento, url, pagina
        y score (de 0 a 1). Si la consulta está vacía, devuelve ([], 0).
        """
        query = self.normalizer.normalize(query or "")
        if not query:
            return [], 0

        # por cada (PDF, página) solo se conserva el fragmento más parecido
        best = {}
        for fragment in self.fragments.list_all():
            score = self.similarity.score(query, fragment["normalized_text"])
            if score < self.min_score:
                continue

            key = (fragment["pdf_url"], fragment["page"])
            if key in best and best[key]["score"] >= score:
                continue

            best[key] = {
                "nombre": fragment["link_text"] or fragment["pdf_url"].rsplit("/", 1)[-1],
                "fragmento": fragment["original_text"],
                "url": fragment["pdf_url"],
                "pagina": fragment["page"],
                "score": round(score, 3),
            }

        results = sorted(best.values(), key=lambda r: r["score"], reverse=True)
        return results[:limit], len(results)