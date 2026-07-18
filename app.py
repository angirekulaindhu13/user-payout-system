import os
from flask import Flask

from database import init_db
from models import seed_sample_data
from routes import register_routes


def create_app(testing=False):
    app = Flask(__name__, template_folder="templates", static_folder="static")

    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-key")
    app.config["DATABASE_PATH"] = os.environ.get(
        "DATABASE_PATH",
        os.path.join(os.path.dirname(__file__), "app.db")
    )
    app.config["TESTING"] = testing
    app.config["JSON_SORT_KEYS"] = False

    with app.app_context():
        init_db(app.config["DATABASE_PATH"])
        seed_sample_data()

    register_routes(app)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
