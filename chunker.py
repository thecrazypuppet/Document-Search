import re


class Chunker:
    def __init__(self, max_chars=500, overlap_chars=100):
        self.max_chars = max_chars
        self.overlap_chars = overlap_chars

    def split(self, text):
        """Divide el texto de una página en fragmentos de unos max_chars caracteres.

        Cada fragmento repite las últimas palabras del anterior (overlap_chars)
        para que una frase cortada en el límite no se pierda al buscar.
        """
        if not text:
            return []

        # une palabras cortadas con guion al final de línea: "reso-\nlución"
        text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)

        # los saltos de línea del PDF son cortes de renglón, no de párrafo
        words = text.split()

        chunks = []
        start = 0

        while start < len(words):
            end = start
            length = 0
            while end < len(words):
                added = len(words[end]) + (1 if end > start else 0)
                if end > start and length + added > self.max_chars:
                    break
                length += added
                end += 1

            chunks.append(" ".join(words[start:end]))

            if end >= len(words):
                break

            # retrocede unas palabras para repetirlas en el siguiente fragmento
            back = end
            overlap = 0
            while back > start + 1 and overlap + len(words[back - 1]) + 1 <= self.overlap_chars:
                back -= 1
                overlap += len(words[back]) + 1
            start = back

        return chunks