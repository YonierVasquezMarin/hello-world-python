import threading
import unittest
from collections.abc import Mapping
from typing import Any

from app.application.feature_flag_service import FeatureFlagService, FeaturesUnavailableError
from app.domain.models import AppFeatures


class FakeSource:
    def __init__(self, payload: Mapping[str, Any] | None = None, error: Exception | None = None) -> None:
        self.payload = (
            {"theme": {"baseColor": "#0057a8"}} if payload is None else payload
        )
        self.error = error
        self.calls = 0
        self.second_call = threading.Event()

    def fetch_features(self) -> Mapping[str, Any]:
        self.calls += 1
        if self.calls >= 2:
            self.second_call.set()
        if self.error is not None:
            raise self.error
        return self.payload


class FeatureFlagServiceTests(unittest.TestCase):
    def test_get_app_features_devuelve_el_snapshot_completo(self) -> None:
        source = FakeSource()
        service = FeatureFlagService(source, refresh_seconds=300)
        service.refresh()

        features = service.get_app_features()

        self.assertEqual(
            features,
            AppFeatures.model_validate({"theme": {"baseColor": "#0057a8"}}),
        )
        self.assertEqual(features.model_dump(by_alias=True), {"theme": {"baseColor": "#0057a8"}})

    def test_conserva_propiedades_adicionales_del_documento(self) -> None:
        payload = {
            "theme": {"baseColor": "#0057a8", "fontFamily": "Inter"},
            "locale": "es",
        }
        source = FakeSource(payload)
        service = FeatureFlagService(source, refresh_seconds=300)
        service.refresh()

        features = service.get_app_features()

        self.assertEqual(features.model_dump(by_alias=True), payload)
        self.assertEqual(features.theme.base_color, "#0057a8")

    def test_refresca_al_vencer_el_intervalo(self) -> None:
        source = FakeSource()
        service = FeatureFlagService(source, refresh_seconds=0.05)
        self.addCleanup(service.stop)

        service.start()

        self.assertTrue(source.second_call.wait(2))
        self.assertGreaterEqual(source.calls, 2)

    def test_conserva_el_ultimo_snapshot_si_la_fuente_falla(self) -> None:
        source = FakeSource()
        service = FeatureFlagService(source, refresh_seconds=300)
        service.refresh()
        source.error = RuntimeError("growthbook no responde")
        source.payload = {"baseColor": "#ffffff"}

        with self.assertLogs("app.application.feature_flag_service", level="ERROR") as logs:
            service.refresh()

        features = service.get_app_features()
        self.assertEqual(features.theme.base_color, "#0057a8")
        self.assertTrue(any("GrowthBook" in message for message in logs.output))

    def test_un_payload_invalido_no_reemplaza_el_snapshot(self) -> None:
        source = FakeSource()
        service = FeatureFlagService(source, refresh_seconds=300)
        service.refresh()
        source.payload = {"baseColor": "azul"}

        with self.assertLogs("app.application.feature_flag_service", level="ERROR"):
            service.refresh()

        self.assertEqual(service.get_app_features().theme.base_color, "#0057a8")

    def test_sin_snapshot_get_app_features_vuelve_a_pedir_y_falla(self) -> None:
        source = FakeSource(error=RuntimeError("sin red"))
        service = FeatureFlagService(source, refresh_seconds=300)

        with self.assertLogs("app.application.feature_flag_service", level="ERROR"):
            with self.assertRaises(FeaturesUnavailableError):
                service.get_app_features()

        self.assertEqual(source.calls, 1)
