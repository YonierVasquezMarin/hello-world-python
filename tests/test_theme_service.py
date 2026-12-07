import unittest

from app.application.feature_flag_service import FeaturesUnavailableError
from app.application.theme_service import ThemeService
from app.domain.models import AppFeatures


class FakeFlags:
    def __init__(self, features: AppFeatures | None = None, error: Exception | None = None) -> None:
        self.features = features
        self.error = error
        self.calls = 0

    def get_app_features(self) -> AppFeatures:
        self.calls += 1
        if self.error is not None:
            raise self.error
        assert self.features is not None
        return self.features


class ThemeServiceTests(unittest.TestCase):
    def test_devuelve_la_seccion_theme_completa(self) -> None:
        flags = FakeFlags(
            AppFeatures.model_validate(
                {
                    "theme": {"baseColor": "#0057a8", "fontFamily": "Inter"},
                    "locale": "es",
                }
            )
        )
        service = ThemeService(flags)

        theme = service.get_theme()

        self.assertEqual(flags.calls, 1)
        self.assertEqual(
            theme.model_dump(by_alias=True),
            {"baseColor": "#0057a8", "fontFamily": "Inter"},
        )

    def test_propaga_la_ausencia_de_snapshot(self) -> None:
        flags = FakeFlags(error=FeaturesUnavailableError("Los flags no están disponibles"))
        service = ThemeService(flags)

        with self.assertRaises(FeaturesUnavailableError):
            service.get_theme()
