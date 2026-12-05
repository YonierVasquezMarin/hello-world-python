import os
import unittest
from unittest.mock import patch

from app.infrastructure.config import load_settings


class LoadSettingsTests(unittest.TestCase):
    def test_valores_por_defecto(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            settings = load_settings()

        self.assertEqual(settings.growthbook_api_host, "https://cdn.growthbook.io")
        self.assertEqual(settings.growthbook_client_key, "")
        self.assertEqual(settings.growthbook_refresh_seconds, 300)

    def test_lee_las_variables(self) -> None:
        env = {
            "GROWTHBOOK_API_HOST": "https://gb.example",
            "GROWTHBOOK_CLIENT_KEY": " sdk-123 ",
            "GROWTHBOOK_REFRESH_SECONDS": "120",
        }
        with patch.dict(os.environ, env, clear=True):
            settings = load_settings()

        self.assertEqual(settings.growthbook_api_host, "https://gb.example")
        self.assertEqual(settings.growthbook_client_key, "sdk-123")
        self.assertEqual(settings.growthbook_refresh_seconds, 120)

    def test_un_intervalo_invalido_vuelve_a_300(self) -> None:
        with patch.dict(os.environ, {"GROWTHBOOK_REFRESH_SECONDS": "cinco"}, clear=True):
            with self.assertLogs("app.infrastructure.config", level="WARNING"):
                settings = load_settings()

        self.assertEqual(settings.growthbook_refresh_seconds, 300)
