import logging
import os
import sys

from flask import Flask

from app.application.feature_flag_service import FeatureFlagService
from app.application.theme_service import ThemeService
from app.infrastructure.config import load_settings
from app.infrastructure.growthbook_source import GrowthBookSource
from app.presentation.theme_controller import create_theme_controller


def _configure_logging() -> None:
    root = logging.getLogger()
    if root.handlers:
        return
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(levelname)s %(name)s %(message)s"))
    root.addHandler(handler)
    root.setLevel(logging.INFO)


def create_app() -> Flask:
    _configure_logging()
    app = Flask(__name__)

    settings = load_settings()
    source = GrowthBookSource(settings.growthbook_api_host, settings.growthbook_client_key)
    feature_flags = FeatureFlagService(source, settings.growthbook_refresh_seconds)
    feature_flags.start()
    theme_service = ThemeService(feature_flags)
    app.register_blueprint(create_theme_controller(theme_service))

    @app.route("/")
    def hello_world():
        """Example Hello World route."""
        return f"Hello World from Python, for everybody!"

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))
