import logging
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask
from flask_cors import CORS

load_dotenv(Path(__file__).resolve().parent / ".env")

from app.application.chat_service import ChatService
from app.application.feature_flag_service import FeatureFlagService
from app.application.theme_service import ThemeService
from app.infrastructure.adk_chat_gateway import UnavailableChatGateway, build_adk_chat_gateway
from app.infrastructure.config import load_settings
from app.infrastructure.datadog import instrument_app, read_datadog_config
from app.infrastructure.growthbook_source import GrowthBookSource
from app.presentation.chat_controller import create_chat_controller
from app.presentation.theme_controller import create_theme_controller

_stdout_ready = False


def _configure_logging() -> None:
    global _stdout_ready
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    if not _stdout_ready:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(logging.Formatter("%(levelname)s %(name)s %(message)s"))
        root.addHandler(handler)
        _stdout_ready = True


def create_app() -> Flask:
    _configure_logging()
    datadog = read_datadog_config()
    log = logging.getLogger(__name__)

    app = Flask(__name__)
    CORS(app, origins="*", send_wildcard=True)

    settings = load_settings()
    source = GrowthBookSource(settings.growthbook_api_host, settings.growthbook_client_key)
    feature_flags = FeatureFlagService(source, settings.growthbook_refresh_seconds)
    feature_flags.start()
    theme_service = ThemeService(feature_flags)
    app.register_blueprint(create_theme_controller(theme_service))
    if settings.google_api_key:
        from agents.asistente.agent import langfuse_configured

        if langfuse_configured():
            log.info(
                "Chat activo con el modelo %s y el prompt de Langfuse",
                settings.gemini_model,
            )
        else:
            log.info(
                "Chat activo con el modelo %s y el prompt local",
                settings.gemini_model,
            )
        chat_gateway = build_adk_chat_gateway()
    else:
        log.warning("Falta GOOGLE_API_KEY. El chat queda apagado.")
        chat_gateway = UnavailableChatGateway()
    app.register_blueprint(create_chat_controller(ChatService(chat_gateway)))

    @app.route("/")
    def hello_world():
        """Example Hello World route."""
        return "Hello World from Python, for everybody!"

    instrument_app(app, datadog)
    if datadog.enabled:
        log.info(
            "Datadog envía las trazas de %s (%s) directo a %s",
            datadog.service,
            datadog.env,
            datadog.site,
        )
    else:
        log.warning("Falta DD_API_KEY. La telemetría de Datadog queda apagada.")

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))
