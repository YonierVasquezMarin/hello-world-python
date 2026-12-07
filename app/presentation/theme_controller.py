from flask import Blueprint, jsonify

from app.application.feature_flag_service import FeaturesUnavailableError
from app.application.theme_service import ThemeService


def create_theme_controller(theme_service: ThemeService) -> Blueprint:
    controller = Blueprint("theme_controller", __name__)

    @controller.get("/api/v1/theme")
    def get_theme():
        try:
            theme = theme_service.get_theme()
        except FeaturesUnavailableError:
            return jsonify(error="Los flags no están disponibles"), 503
        return jsonify(theme.model_dump(by_alias=True))

    return controller
