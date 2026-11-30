import re
import unicodedata


class Normalizer:
    def normalize(self, text):
        """Devuelve una versión del texto pensada para comparar, no para mostrar.

        Pasa a minúsculas, quita acentos y signos de puntuación, une las
        palabras cortadas con guion al final de línea y deja un solo espacio
        entre palabras.
        """
        if not text:
            return ""

        # une palabras cortadas al final de línea: "reso-\nlución" -> "resolución"
        text = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", text)

        # quita acentos: "ingeniería" -> "ingenieria"
        text = unicodedata.normalize("NFKD", text)
        text = "".join(char for char in text if not unicodedata.combining(char))

        text = text.lower()
        text = text.replace("_", " ")
        text = re.sub(r"[^\w\s]", " ", text)
        text = re.sub(r"\s+", " ", text)
        return text.strip()