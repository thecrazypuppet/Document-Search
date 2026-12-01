from flask import Blueprint, render_template, request

from search.searcher import DEFAULT_LIMIT, Searcher

LIMIT_OPTIONS = (10, 25, 50, 100)

bp = Blueprint("web", __name__, template_folder="templates")
searcher = Searcher()


def read_limit():
    """Lee la cantidad de resultados pedida; si no es válida, usa la predeterminada."""
    try:
        limit = int(request.args.get("limit", DEFAULT_LIMIT))
    except ValueError:
        return DEFAULT_LIMIT
    return limit if limit in LIMIT_OPTIONS else DEFAULT_LIMIT


@bp.route("/")
def index():
    query = request.args.get("q")
    limit = read_limit()
    results = []
    total = 0
    message = None

    if query is not None:
        if not query.strip():
            message = "Escribe algo para buscar."
        else:
            results, total = searcher.search(query, limit)
            if not results:
                message = "No se encontraron coincidencias para tu búsqueda."

    return render_template(
        "index.html",
        query=query or "",
        results=results,
        total=total,
        limit=limit,
        limit_options=LIMIT_OPTIONS,
        message=message,
    )