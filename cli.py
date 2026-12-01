import argparse
import sys

import config
from scraper.crawler import Crawler
from scraper.downloader import Downloader
from storage.database import init_schema
from storage.url_repository import UrlRepository


def cmd_agregar_url(args):
    url = args.url.strip()
    if not url.startswith(("http://", "https://")):
        print("La URL debe empezar con http:// o https://")
        return 1

    init_schema()
    if UrlRepository().add(url):
        print(f"URL agregada: {url}")
    else:
        print("Esa URL ya estaba registrada.")
    return 0


def cmd_listar_urls(args):
    init_schema()
    urls = UrlRepository().list_all()
    if not urls:
        print("No hay URLs registradas todavía.")
        return 0
    for url in urls:
        print(url)
    return 0


def cmd_scrapear(args):
    init_schema()
    repository = UrlRepository()

    if config.START_URL:
        repository.add(config.START_URL)

    urls = repository.list_all()
    if not urls:
        print("No hay URLs para escanear. Agrega una con: python cli.py agregar-url URL")
        return 1

    crawler = Crawler(Downloader())
    total = {"paginas": 0, "pdfs": 0, "descargados": 0, "omitidos": 0, "errores": 0}

    for url in urls:
        print(f"\n== Escaneando {url} ==")
        result = crawler.crawl(url)
        for key in total:
            total[key] += result[key]

    print("\nResumen:")
    print(f"  Páginas visitadas: {total['paginas']}")
    print(f"  PDFs encontrados:  {total['pdfs']}")
    print(f"  Descargados:       {total['descargados']}")
    print(f"  Ya existentes:     {total['omitidos']}")
    print(f"  Errores:           {total['errores']}")
    return 0


def cmd_indexar(args):
    try:
        from indexer.indexer import Indexer
    except ImportError as error:
        print(f"No se pudo cargar el indexador: {error}")
        return 1

    init_schema()
    Indexer().index_pending(reindex=args.reindexar)
    return 0


def main():
    parser = argparse.ArgumentParser(
        prog="cli.py",
        description="Document-Search: recopilación e indexación de actas en PDF",
    )
    subparsers = parser.add_subparsers(dest="comando", required=True)

    agregar = subparsers.add_parser("agregar-url", help="Registra una URL para escanear")
    agregar.add_argument("url", help="Dirección completa, con http:// o https://")
    agregar.set_defaults(func=cmd_agregar_url)

    listar = subparsers.add_parser("listar-urls", help="Muestra las URLs registradas")
    listar.set_defaults(func=cmd_listar_urls)

    scrapear = subparsers.add_parser("scrapear", help="Descarga los PDFs nuevos")
    scrapear.set_defaults(func=cmd_scrapear)

    indexar = subparsers.add_parser("indexar", help="Indexa los PDFs descargados")
    indexar.add_argument(
        "--reindexar",
        action="store_true",
        help="Vuelve a indexar todos los documentos (útil tras activar el OCR)",
    )
    indexar.set_defaults(func=cmd_indexar)

    args = parser.parse_args()
    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("\nProceso interrumpido.")
        return 130


if __name__ == "__main__":
    sys.exit(main())