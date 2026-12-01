from Levenshtein import ratio


class Similarity:
    def score(self, query, text):
        """Similitud entre 0 y 1 de la consulta con la mejor parte del texto.

        Los dos textos deben venir ya normalizados.
        """
        if not query or not text:
            return 0.0

        # coincidencia exacta como palabras completas
        if f" {query} " in f" {text} ":
            return 1.0

        query_words = query.split()
        text_words = text.split()
        size = len(query_words)

        # texto más corto que la consulta: se compara completo
        if len(text_words) <= size:
            return ratio(query, text)

        # ventana deslizante de "size" palabras sobre el texto
        best = 0.0
        for start in range(len(text_words) - size + 1):
            window = " ".join(text_words[start:start + size])
            value = ratio(query, window)
            if value > best:
                best = value
                if best == 1.0:
                    break
        return best