import unittest

from flask import Flask

from app.application.feature_flag_service import FeaturesUnavailableError
from app.application.theme_service import BaseColor
from app.presentation.theme_controller import create_theme_controller


class FakeThemeService:
    def __init__(self, color: BaseColor | None = None, error: Exception | None = None) -> None:
        self.color = color
        self.error = error

    def get_base_color(self) -> BaseColor:
        if self.error is not None:
            raise self.error
        assert self.color is not None
        return self.color


class ThemeControllerTests(unittest.TestCase):
    def test_get_devuelve_el_color_en_json(self) -> None:
        app = Flask(__name__)
        app.register_blueprint(
            create_theme_controller(FakeThemeService(BaseColor(base_color="#0057a8")))
        )

        response = app.test_client().get("/api/v1/theme/base-color")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(), {"baseColor": "#0057a8"})

    def test_sin_snapshot_responde_503(self) -> None:
        app = Flask(__name__)
        app.register_blueprint(
            create_theme_controller(
                FakeThemeService(error=FeaturesUnavailableError("Los flags no están disponibles"))
            )
        )

        response = app.test_client().get("/api/v1/theme/base-color")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json(), {"error": "Los flags no están disponibles"})
