import unittest

from flask import Flask

from app.application.feature_flag_service import FeaturesUnavailableError
from app.domain.response import ThemeResponse
from app.presentation.theme_controller import create_theme_controller


class FakeThemeService:
    def __init__(self, theme: ThemeResponse | None = None, error: Exception | None = None) -> None:
        self.theme = theme
        self.error = error

    def get_theme(self) -> ThemeResponse:
        if self.error is not None:
            raise self.error
        assert self.theme is not None
        return self.theme


class ThemeControllerTests(unittest.TestCase):
    def test_get_devuelve_theme_en_json(self) -> None:
        app = Flask(__name__)
        app.register_blueprint(
            create_theme_controller(
                FakeThemeService(
                    ThemeResponse.model_validate(
                        {"baseColor": "#0057a8", "fontFamily": "Inter"}
                    )
                )
            )
        )

        response = app.test_client().get("/api/v1/theme")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.get_json(),
            {"baseColor": "#0057a8", "fontFamily": "Inter"},
        )

    def test_sin_snapshot_responde_503(self) -> None:
        app = Flask(__name__)
        app.register_blueprint(
            create_theme_controller(
                FakeThemeService(error=FeaturesUnavailableError("Los flags no están disponibles"))
            )
        )

        response = app.test_client().get("/api/v1/theme")

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.get_json(), {"error": "Los flags no están disponibles"})
