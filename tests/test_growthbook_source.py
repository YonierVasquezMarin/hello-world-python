import unittest

from app.infrastructure.growthbook_source import GrowthBookSource


class FakeGrowthBook:
    def __init__(self) -> None:
        self.force_refresh: bool | None = None
        self.feature_key: str | None = None
        self.value: object = {"baseColor": "#0057a8"}

    def load_features(self, force_refresh: bool = False) -> None:
        self.force_refresh = force_refresh

    def get_feature_value(self, key: str, fallback: object) -> object:
        self.feature_key = key
        return self.value


class GrowthBookSourceTests(unittest.TestCase):
    def test_pide_el_feature_theme_forzando_la_recarga(self) -> None:
        client = FakeGrowthBook()
        source = GrowthBookSource(
            "https://cdn.growthbook.io",
            "sdk-test",
            client_factory=lambda api_host, client_key: client,
        )

        theme = source.fetch_theme()

        self.assertEqual(theme, {"baseColor": "#0057a8"})
        self.assertTrue(client.force_refresh)
        self.assertEqual(client.feature_key, "theme")

    def test_sin_client_key_no_crea_el_cliente(self) -> None:
        created = False

        def factory(api_host: str, client_key: str) -> FakeGrowthBook:
            nonlocal created
            created = True
            return FakeGrowthBook()

        source = GrowthBookSource("https://cdn.growthbook.io", "  ", client_factory=factory)

        with self.assertRaises(RuntimeError):
            source.fetch_theme()

        self.assertFalse(created)

    def test_un_valor_que_no_es_objeto_falla(self) -> None:
        client = FakeGrowthBook()
        client.value = "#0057a8"
        source = GrowthBookSource(
            "https://cdn.growthbook.io",
            "sdk-test",
            client_factory=lambda api_host, client_key: client,
        )

        with self.assertRaises(ValueError):
            source.fetch_theme()
