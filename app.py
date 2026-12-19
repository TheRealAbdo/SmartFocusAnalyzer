import os

from flask import Flask, render_template

from config import Config
from controllers import auth, dashboard, sessions
from database import DatabaseManager, close_db


def create_app(config_object=Config) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__)
    app.config.from_object(config_object)
    os.makedirs(os.path.dirname(app.config["DATABASE"]), exist_ok=True)

    db = DatabaseManager(app.config["DATABASE"])
    db.init_schema()
    db.close()

    app.register_blueprint(auth.bp)
    app.register_blueprint(sessions.bp)
    app.register_blueprint(dashboard.bp)
    app.teardown_appcontext(close_db)

    @app.errorhandler(403)
    def forbidden(_e):
        return render_template("error.html", code=403, message="You do not have access to this page."), 403

    @app.errorhandler(404)
    def not_found(_e):
        return render_template("error.html", code=404, message="Page not found."), 404

    @app.errorhandler(400)
    def bad_request(e):
        return render_template("error.html", code=400, message=e.description), 400

    return app


if __name__ == "__main__":
    create_app().run(debug=False)
