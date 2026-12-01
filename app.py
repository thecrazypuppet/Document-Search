from flask import Flask

from storage.database import init_schema
from web.routes import bp


def create_app():
    init_schema()
    app = Flask(__name__, static_folder="web/static")
    app.register_blueprint(bp)
    return app


if __name__ == "__main__":
    create_app().run(debug=True)